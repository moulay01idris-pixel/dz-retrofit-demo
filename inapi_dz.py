# -*- coding: utf-8 -*-
# ═══════════════════════════════════════════════════════════════════════════════
# inapi_dz.py — DZ-RetroFit v25.25 — جسر حقيقي إلى قاعدة البيانات الوطنية للبراءات
# ═══════════════════════════════════════════════════════════════════════════════
# ما يفعله: يتكلم مع منصة INAPI الفعلية (WIPO Publish) ويُعيد نتائج حقيقية.
#   • البحث:   POST إلى IBehaviorListener — نفس نداء زر «Chercher» في المتصفح
#   • الترقيم: GET إلى navigation-N-pageLink داخل نفس الجلسة
#   • التفاصيل: /public/detail/patents?id=... (بيانات ببليوغرافية + ملخّص + عناصر حماية)
#
# لماذا لا نستعمل «API» وهمياً: INAPI لا تُعلن API عاماً، والمنصة مبنية على Apache Wicket.
# الحل الصادق هو إعادة إنتاج نداء المتصفح بدقة — وقد تحقّقنا منه حياً (87 نتيجة لـciment).
#
# القواعد: بلا مفتاح، بلا تسجيل، بلا رفع أي شيء إلى سحابة. قراءة فقط.
# ═══════════════════════════════════════════════════════════════════════════════

from __future__ import annotations

import json
import os
import re
import time
import unicodedata
import warnings
from dataclasses import dataclass
from dataclasses import field as dc_field
from re import Pattern
from typing import Dict, Iterable, List, Optional, Tuple

import requests

warnings.filterwarnings("ignore", message=".*XMLParsedAsHTMLWarning.*")
try:  # تحذير BeautifulSoup عند قراءة XML كـHTML — لا يغيّر النتيجة، نُسكته بصراحة
    from bs4 import XMLParsedAsHTMLWarning as _XMLWarn

    warnings.filterwarnings("ignore", category=_XMLWarn)
except Exception:  # noqa: BLE001
    pass

# ── العناوين (نفس المسارات على النطاقين) ────────────────────────────────────────
BASE_CANDIDATES = (
    "http://inapi.dz:2023/wopublish-search",
    "http://41.111.128.254:2023/wopublish-search",
)
PUBLIC_PATENTS = "/public/patents"
DETAIL_PATH = "/public/detail/patents?id="
PORTAL_URL = "https://inapi.dz/bdd"

USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/156.0.0.0 Safari/537.36")

# رموز الحقول الرسمية المأخوذة من المنصة نفسها (prepareInitialJson)
QUERY_FIELDS: Dict[str, str] = {
    "TXT": "كل الحقول",
    "TITL": "العنوان",
    "APNA": "المُودِع (المالك)",
    "INNA": "المُخترع",
    "RPNA": "الوكيل / الممثل",
    "IPC": "تصنيف CIB/IPC",
    "AFNB": "رقم الإيداع",
    "PBNB": "رقم النشر",
    "RENB": "رقم التسجيل",
    "AFDT": "تاريخ الإيداع",
    "PBDT": "تاريخ النشر",
    "REDT": "تاريخ التسجيل",
}

CACHE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "inapi_cache")
CACHE_TTL = 60 * 60 * 24  # يوم واحد: قاعدة البراءات تتغيّر ببطء

_SEARCH_FORM_ID = "id3"
_AJAX_SEARCH_SUFFIX = ("?0-1.IBehaviorListener.0-body-basicSearchTab-searchInputPanel-"
                       "searchForm-searchSubmitLink")
_AJAX_BLOCK_HEADER = "public/patents?0"
_NAV_SUFFIX = ("?0-1.IBehaviorListener.0-body-searchResultPanel-resultWrapper-dataTable-"
               "bottomToolbars-toolbars-2-span-navigator-navigation-%d-pageLink")

DEFAULT_FORM_STATE: Dict[str, str] = {
    "id3_hf_0": "",
    "intelligentSearchInput": "",
    "countryDisplayName": "Pays",
    "techSectorDisplayName": "Secteur de la technologie",
    "autoCompleteModuleId": "patents",
    "query-combination-join-criteria": "AND",
    "resultSortId": "DESC",
    "sortFieldId": "AFNB_ORI",
    "defaultSelectedSortingFieldId": "AFNB_ORI",
    "defaultSelectedSortingTypeId": "DESC",
    "searchSubmitLink": "1",
}

# ── تسميات الصفوف كما تُصيغها المنصة بالفرنسية ─────────────────────────────────
LBL_TITLE = "intituler:"
LBL_APPNO = ("Numéro dépot original:", "Numéro de dépot original:")
LBL_FILING = "Date de dépot"
LBL_PUB = "Date de publication"
LBL_REGNO = "Numéro d'enregistrement:"
LBL_REGDATE = "Date d'enregistrement:"
LBL_IPC = "CIB:"
LBL_APPL = "Déposant:"
LBL_INV = "Inventeur:"
LBL_PRIO = "Détails de priorité:"
LBL_STATUS = "Satut"


class InapiError(Exception):
    """خطأ INAPI برسالة عربية واضحة، مع رابط بديل للمستخدم."""

    def __init__(self, message_ar: str, url: str = ""):
        super().__init__(message_ar)
        self.message_ar = message_ar
        self.url = url


# ═══════════════════════════════════════════════════════════════════════════════
# 0) أدوات نصية
# ═══════════════════════════════════════════════════════════════════════════════

_DIACRITICS = re.compile(r"[\u0300-\u036f]")


def normalize(text: str) -> str:
    """توحيد النص للمقارنة: بلا حركات، بلا حالة، بلا علامات ترقيم زائدة."""
    if not text:
        return ""
    t = unicodedata.normalize("NFD", text)
    t = _DIACRITICS.sub("", t)
    t = t.casefold()
    t = re.sub(r"[^\w\u0600-\u06FF]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def build_query(text: str, field: str = "TXT") -> str:
    """
    يبني استعلام INAPI. الصيغة التي تفهمها المنصة:  ( TXT:كلمات )
    • حقل مجهول يُحوَّل إلى TXT بصراحة بدل الفشل الصامت.
    """
    code = (field or "TXT").upper().strip()
    if code not in QUERY_FIELDS:
        code = "TXT"
    clean = (text or "").strip().replace("(", " ").replace(")", " ")
    clean = re.sub(r"\s+", " ", clean)
    if not clean:
        raise InapiError("لم تُكتب أي كلمة للبحث.")
    return "( %s:%s )" % (code, clean)


def _strip_lang_prefix(line: str) -> str:
    return re.sub(r"^\((?:AR|FR|EN)\)\s*", "", line).strip()


def _dates_in(lines: Iterable[str]) -> List[str]:
    out: List[str] = []
    for ln in lines:
        for m in re.findall(r"\b(\d{4}[.\-/]\d{2}[.\-/]\d{2})\b", ln):
            out.append(m.replace("-", ".").replace("/", "."))
    return out


# ═══════════════════════════════════════════════════════════════════════════════
# 1) نماذج البيانات
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class PatentRecord:
    """سجل براءة واحدة كما تُظهره قائمة النتائج."""

    app_id: str = ""               # المعرف الداخلي (DZP2025000931)
    title: str = ""
    app_number: str = ""           # DZ/P/2025/000931
    filing_date: str = ""
    pub_date: str = ""
    reg_number: str = ""
    reg_date: str = ""
    ipc: str = ""
    applicants: List[str] = dc_field(default_factory=list)
    inventors: List[str] = dc_field(default_factory=list)
    priority: List[str] = dc_field(default_factory=list)
    status: str = ""
    detail_url: str = ""
    thumbnail_url: str = ""
    extra: Dict[str, str] = dc_field(default_factory=dict)

    def as_dict(self) -> Dict:
        return {
            "app_id": self.app_id, "title": self.title, "app_number": self.app_number,
            "filing_date": self.filing_date, "pub_date": self.pub_date,
            "reg_number": self.reg_number, "reg_date": self.reg_date, "ipc": self.ipc,
            "applicants": self.applicants, "inventors": self.inventors,
            "priority": self.priority, "status": self.status,
            "detail_url": self.detail_url, "thumbnail_url": self.thumbnail_url,
        }


@dataclass
class SearchResult:
    """نتيجة بحث كاملة (عدّاد + سجلات + حالة الحقيقة)."""

    query: str = ""
    field_code: str = "TXT"
    total: int = 0
    records: List[PatentRecord] = dc_field(default_factory=list)
    pages_fetched: int = 0
    elapsed_s: float = 0.0
    source: str = "INAPI"
    error: str = ""

    @property
    def ok(self) -> bool:
        return not self.error

    @property
    def field(self) -> str:
        return self.field_code

    def as_dict(self) -> Dict:
        return {"query": self.query, "field": self.field_code, "total": self.total,
                "pages_fetched": self.pages_fetched, "elapsed_s": round(self.elapsed_s, 2),
                "source": self.source, "error": self.error,
                "records": [r.as_dict() for r in self.records]}


# ═══════════════════════════════════════════════════════════════════════════════
# 2) العميل
# ═══════════════════════════════════════════════════════════════════════════════

class InapiClient:
    """
    عميل واحد = جلسة واحدة (jsessionid ثابت). المنصة تربط نتيجة البحث بالجلسة،
    لذا لا تُنشئ عميلاً جديداً لكل صفحة.
    """

    def __init__(self, base_url: Optional[str] = None, timeout: float = 90.0,
                 use_cache: bool = True, verbose: bool = False):
        self.timeout = float(timeout)
        self.use_cache = bool(use_cache)
        self.verbose = bool(verbose)
        self._base = (base_url or "").rstrip("/")
        self._session: Optional[requests.Session] = None
        self._jsessionid = ""
        self._form_defaults: Dict[str, str] = dict(DEFAULT_FORM_STATE)
        self._ready = False
        self.last_error = ""

    # ── تهيئة الجلسة ────────────────────────────────────────────────────────
    def _log(self, msg: str) -> None:
        if self.verbose:
            print("[INAPI] " + str(msg), flush=True)

    def _candidate_bases(self) -> List[str]:
        return [self._base] if self._base else list(BASE_CANDIDATES)

    def _ensure_ready(self) -> None:
        if self._ready:
            return
        last = ""
        for base in self._candidate_bases():
            try:
                s = requests.Session()
                s.headers.update({"User-Agent": USER_AGENT,
                                  "Accept-Language": "fr,en;q=0.8,ar;q=0.7"})
                r = s.get(base + PUBLIC_PATENTS, timeout=self.timeout)
                if r.status_code != 200:
                    last = "استجابة %s من %s" % (r.status_code, base)
                    continue
                m = re.search(r"jsessionid=([0-9A-Fa-f]+)", r.url) or \
                    re.search(r";jsessionid=([0-9A-Fa-f]+)", r.text)
                if not m:
                    last = "لم تُعطَ الجلسة jsessionid من %s" % base
                    continue
                from bs4 import BeautifulSoup

                soup = BeautifulSoup(r.text, "lxml")
                form = soup.find("form", id=_SEARCH_FORM_ID)
                if form is None:
                    last = "لم أجد نموذج البحث في %s" % base
                    continue
                defaults = dict(DEFAULT_FORM_STATE)
                for inp in form.find_all("input"):
                    name = inp.get("name")
                    itype = (inp.get("type") or "").lower()
                    if not name or itype in ("submit", "button", "image", "file", "checkbox"):
                        continue
                    defaults[name] = inp.get("value") or ""
                defaults["searchSubmitLink"] = "1"
                self._session = s
                self._base = base
                self._jsessionid = m.group(1)
                self._form_defaults = defaults
                self._ready = True
                self._log("جلسة جاهزة على %s" % base)
                return
            except Exception as exc:  # noqa: BLE001
                last = "%s: %s" % (type(exc).__name__, str(exc)[:120])
        raise InapiError(
            "تعذّر الوصول إلى قاعدة بيانات INAPI. تحقّق من الاتصال ثم أعد المحاولة. السبب: "
            + (last or "غير معروف"), url=PORTAL_URL)

    def _session_referer(self) -> str:
        return self._base + PUBLIC_PATENTS + ";jsessionid=" + self._jsessionid + "?0"

    # ── البحث ───────────────────────────────────────────────────────────────
    def _post_search(self, query_text: str, field_code: str) -> str:
        self._ensure_ready()
        assert self._session is not None
        data = dict(self._form_defaults)
        data["id3_hf_0"] = ""
        data["intelligentSearchInput"] = ""
        data["autoCompleteFieldValue"] = build_query(query_text, field_code)
        data["autoCompleteDisplayValue"] = query_text
        data["searchSubmitLink"] = "1"
        url = (self._base + PUBLIC_PATENTS + ";jsessionid=" + self._jsessionid
               + _AJAX_SEARCH_SUFFIX)
        headers = {
            "Wicket-Ajax-BaseURL": _AJAX_BLOCK_HEADER,
            "X-Requested-With": "XMLHttpRequest",
            "Wicket-Ajax": "true",
            "Accept": "application/xml, text/xml, */*; q=0.01",
            "Referer": self._session_referer(),
        }
        resp = self._session.post(url, data=data, headers=headers, timeout=self.timeout)
        if resp.status_code != 200:
            raise InapiError("رفض خادم INAPI الطلب (%s)." % resp.status_code,
                             url=PORTAL_URL)
        return resp.text

    def _get_page(self, page_index: int) -> str:
        """page_index = 1 تعني الصفحة الثانية (navigation-N مع N = رقم الصفحة − 1)."""
        self._ensure_ready()
        assert self._session is not None
        url = (self._base + PUBLIC_PATENTS + ";jsessionid=" + self._jsessionid
               + (_NAV_SUFFIX % page_index) + "&_=%d" % int(time.time() * 1000))
        headers = {
            "Wicket-Ajax": "true",
            "X-Requested-With": "XMLHttpRequest",
            "Wicket-Ajax-BaseURL": _AJAX_BLOCK_HEADER,
            "Accept": "application/xml, text/xml, */*; q=0.01",
            "Referer": self._session_referer(),
        }
        resp = self._session.get(url, headers=headers, timeout=self.timeout)
        if resp.status_code != 200:
            raise InapiError("تعذّر جلب الصفحة %d من النتائج." % (page_index + 1))
        return resp.text

    def search(self, query_text: str, field: str = "TXT", max_pages: int = 1,
               sort: str = "DESC") -> SearchResult:
        """
        يبحث ويُعيد SearchResult. لا يرمي استثناءً: يضع السبب في .error.
        max_pages = عدد الصفحات (20 نتيجة لكل صفحة).
        """
        t0 = time.time()
        res = SearchResult(query=query_text, field_code=(field or "TXT").upper())
        try:
            self._form_defaults["resultSortId"] = "ASC" if str(sort).upper() == "ASC" else "DESC"
            html = self._post_search(query_text, res.field_code)
            res.pages_fetched = 1
            total, rows = self._parse_list(html)
            res.total = total
            res.records.extend(rows)
            page_idx = 1
            while len(res.records) < res.total and res.pages_fetched < max(1, int(max_pages)):
                try:
                    html_n = self._get_page(page_idx)
                except InapiError:
                    break
                total_n, rows_n = self._parse_list(html_n)
                if not rows_n:
                    break
                res.total = total_n or res.total
                res.records.extend(rows_n)
                res.pages_fetched += 1
                page_idx += 1
                time.sleep(0.35)  # أدب مع خادم عام
        except InapiError as exc:
            res.error = exc.message_ar
            self.last_error = exc.message_ar
        except Exception as exc:  # noqa: BLE001
            res.error = "خطأ غير متوقّع أثناء البحث: %s" % str(exc)[:160]
            self.last_error = res.error
        res.elapsed_s = time.time() - t0
        return res

    # ── قارئ قائمة النتائج ─────────────────────────────────────────────────
    @classmethod
    def _parse_list(cls, html: str) -> Tuple[int, List[PatentRecord]]:
        """
        يُعيد (المجموع الكلي، سجلات هذه الصفحة).

        ملاحظة مهمة (v25.25): صفحات الترقيم في Wicket لا تُعيد
        `<table id="dataTable">` بل مكوّناً جزئياً باسم `component`.
        لذا نعتمد على «الصفوف نفسها» (tr[id^=DZP] أو tr يحوي .product-content)
        بدل الاعتماد على معرّف الجدول — وهذا يعمل في الحالتين.
        """
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(html, "lxml")
        total = 0
        m = re.search(r"Affichage\s+\d+\s*-\s*\d+\s+de\s+(\d+)", soup.get_text(" ", strip=True))
        if m:
            total = int(m.group(1))

        records: List[PatentRecord] = []
        rows = soup.select("tr[id^='DZP']")
        if not rows:
            rows = [tr for tr in soup.select("tr")
                    if tr.find("div", class_="product-content") is not None]
        if not rows:
            table = soup.find("table", id="dataTable")
            if table is not None:
                rows = (table.find("tbody") or table).find_all("tr")

        for tr in rows:
            app_id = (tr.get("id") or "").strip()
            prod = tr.find("div", class_="product-content") or tr
            lines = [ln.strip() for ln in prod.get_text("\n", strip=True).split("\n") if ln.strip()]
            if not lines:
                continue
            rec = PatentRecord(app_id=app_id)
            rec.detail_url = PORTAL_URL
            cls._fill_from_lines(rec, lines)
            if rec.title or rec.app_number:
                records.append(rec)
        return total, records

    @classmethod
    def _fill_from_lines(cls, rec: PatentRecord, lines: List[str]) -> None:
        """يقرأ الحقول من أزواج (تسمية ← قيمة) داخل صف النتيجة."""

        def value_after(labels: Iterable[str]) -> List[str]:
            for i, ln in enumerate(lines):
                for lab in labels:
                    if ln.startswith(lab):
                        out: List[str] = []
                        for nxt in lines[i + 1:]:
                            if cls._is_label(nxt):
                                break
                            out.append(nxt)
                        return out
            return []

        rec.title = " ".join(value_after([LBL_TITLE])).strip()
        appno = value_after(LBL_APPNO)
        rec.app_number = appno[0] if appno else ""
        filing = value_after([LBL_FILING])
        rec.filing_date = (_dates_in(filing) or filing or [""])[0]
        rec.pub_date = (_dates_in(value_after([LBL_PUB])) or [""])[0]
        regno = value_after([LBL_REGNO])
        rec.reg_number = regno[0] if regno else ""
        rec.reg_date = (_dates_in(value_after([LBL_REGDATE])) or [""])[0]
        ipc = value_after([LBL_IPC])
        rec.ipc = ", ".join(x for x in ipc if re.search(r"[A-H]\d{2}[A-Z]", x)) or " ".join(ipc)
        rec.priority = [p for p in value_after([LBL_PRIO]) if len(p) > 3]
        rec.applicants = cls._split_people(value_after([LBL_APPL]))
        rec.inventors = cls._split_people(value_after([LBL_INV]))
        rec.status = " ".join(value_after([LBL_STATUS])).strip()

    @staticmethod
    def _is_label(line: str) -> bool:
        """هل هذا السطر تسمية حقل جديدة؟ (يوقف جمع القيمة)"""
        if not line:
            return True
        if re.match(r"^\(\d{2}", line):
            return True
        if line.endswith(":"):
            return True
        known_prefixes = ("intituler", "Déposant", "Inventeur", "Satut", "CIB:",
                          "Cours CPC", "Date de dépot", "Date de publication",
                          "Détails de priorité", "Numéro d'enregistrement",
                          "Numéro dépot", "Date d'enregistrement")
        return line.startswith(known_prefixes)

    @staticmethod
    def _split_people(lines: List[str]) -> List[str]:
        joined = " ".join(lines)
        parts = re.split(r";\s*|\s{2,}", joined)
        out = [re.sub(r"\s+", " ", p).strip(" ;,") for p in parts if p.strip(" ;,")]
        return [p for p in out if len(p) > 2][:15]

    # ── التفاصيل ────────────────────────────────────────────────────────────
    def detail(self, app_id: str) -> Dict:
        """بيانات براءة واحدة كاملة. يرفع InapiError برسالة عربية عند الفشل."""
        if not re.match(r"^[A-Za-z0-9_\-]{4,40}$", app_id or ""):
            raise InapiError("معرّف براءة غير صالح: %r" % (app_id,))
        cache_path = os.path.join(CACHE_DIR, "detail_%s.json" % app_id)
        cached = _cache_read(cache_path) if self.use_cache else None
        if cached:
            return cached

        self._ensure_ready()
        assert self._session is not None
        url = self._base + DETAIL_PATH + app_id
        try:
            resp = self._session.get(url, timeout=self.timeout)
            if resp.status_code != 200:
                raise InapiError("تعذّر جلب تفاصيل %s (%s)." % (app_id, resp.status_code), url=url)
            data = parse_detail_html(resp.text, app_id, self._base)
        except InapiError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise InapiError("خطأ أثناء قراءة تفاصيل %s: %s" % (app_id, str(exc)[:140]), url=url)

        if self.use_cache:
            _cache_write(cache_path, data)
        return data

    def thumbnail(self, app_id: str) -> Optional[bytes]:
        """الرسم التوضيحي إن وُجد (JPEG)، وإلا None."""
        try:
            self._ensure_ready()
            assert self._session is not None
            url = "%s/service/patents/application/%s/thumbnail" % (self._base, app_id)
            r = self._session.get(url, timeout=self.timeout)
            if r.status_code == 200 and r.content[:2] == b"\xff\xd8":
                return r.content
        except Exception:  # noqa: BLE001
            return None
        return None

    def close(self) -> None:
        if self._session is not None:
            try:
                self._session.close()
            except Exception:  # noqa: BLE001
                pass
        self._session = None
        self._ready = False

    def __enter__(self) -> "InapiClient":
        return self

    def __exit__(self, *exc) -> None:
        self.close()


# ═══════════════════════════════════════════════════════════════════════════════
# 3) قارئ صفحة التفاصيل
# ═══════════════════════════════════════════════════════════════════════════════

_SECTION_MARKERS: List[Tuple[str, Pattern]] = [
    ("type", re.compile(r"^Type de la demande", re.I)),
    ("registration", re.compile(r"^\(10\)")),
    ("expiry", re.compile(r"^\(180\)")),
    ("application", re.compile(r"^\(20\)")),
    ("publication", re.compile(r"^\(40\)")),
    ("pct", re.compile(r"^\(86\)")),
    ("national_phase", re.compile(r"^\(85\)")),
    ("priority", re.compile(r"^\(30\)")),
    ("ipc", re.compile(r"^\(51\)")),
    ("cpc", re.compile(r"^Cours CPC", re.I)),
    ("applicant", re.compile(r"^\(71/73\)")),
    ("inventor", re.compile(r"^\(72\)")),
    ("representative", re.compile(r"^\(74\)")),
    ("address", re.compile(r"^\(73\)")),
    ("title", re.compile(r"^\(54\)")),
    ("abstract", re.compile(r"^\(57\)")),
    ("documents", re.compile(r"^Document$", re.I)),
    ("claims", re.compile(r"^Revendications", re.I)),
]


def parse_detail_html(html: str, app_id: str, base: str = "") -> Dict:
    """يفكّ صفحة التفاصيل إلى حقول مسمّاة، مع حفظ النص كما هو."""
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    raw_lines = [ln.strip() for ln in soup.get_text("\n", strip=True).split("\n") if ln.strip()]

    marks: List[Tuple[int, str]] = []
    for idx, line in enumerate(raw_lines):
        for key, pattern in _SECTION_MARKERS:
            if pattern.search(line):
                marks.append((idx, key))
                break

    sections: Dict[str, List[str]] = {}
    for n, (idx, key) in enumerate(marks):
        end = marks[n + 1][0] if n + 1 < len(marks) else len(raw_lines)
        if key not in sections:
            sections[key] = raw_lines[idx + 1:end]

    def clean(key: str) -> List[str]:
        return [_strip_lang_prefix(x) for x in sections.get(key, []) if _strip_lang_prefix(x)]

    def first_date(key: str) -> str:
        d = _dates_in(sections.get(key, []))
        return d[0] if d else ""

    out: Dict = {
        "app_id": app_id,
        "detail_url": (base + DETAIL_PATH + app_id) if base else "",
        "raw_sections": {k: v[:40] for k, v in sections.items()},
    }
    out["type"] = " ".join(clean("type")[:2])
    out["reg_number"] = (clean("registration") or [""])[0]
    out["reg_date"] = first_date("registration")
    out["expiry_date"] = first_date("expiry")
    out["app_number"] = (clean("application") or [""])[0]
    out["filing_date"] = first_date("application")
    out["pub_number"] = (clean("publication") or [""])[0]
    out["pub_date"] = first_date("publication")
    out["pct_number"] = (clean("pct") or [""])[0]
    out["pct_date"] = first_date("pct")
    out["national_phase_date"] = first_date("national_phase")
    out["ipc"] = ", ".join(x for x in clean("ipc") if re.search(r"[A-H]\d{2}[A-Z]", x))
    out["priority"] = [x for x in clean("priority") if not re.fullmatch(r"\(?(AR|FR|EN)\)?", x)][:12]

    def people(key: str) -> List[str]:
        joined = " ; ".join(clean(key))
        parts = re.split(r";\s", joined)
        res = []
        for p in parts:
            p = re.sub(r"\s+", " ", p).strip(" ;,")
            if len(p) > 2:
                res.append(p)
        return res[:15]

    out["applicants"] = people("applicant")
    out["inventors"] = people("inventor")
    out["representative"] = people("representative")
    out["title"] = " ".join(clean("title")).strip()
    out["abstract"] = " ".join(clean("abstract")).strip()
    out["claims"] = " ".join(clean("claims")).strip()

    head = re.search(r"Application\s*:\s*([A-Z]{2}\s*\w+/\d{4}/\d+)", soup.get_text(" ", strip=True))
    out["application_label"] = head.group(1).strip() if head else out["app_number"]
    out["fetched_at"] = time.strftime("%Y-%m-%d %H:%M")
    return out


# ═══════════════════════════════════════════════════════════════════════════════
# 4) كاش بسيط (ملفات JSON، كتابة ذرّية)
# ═══════════════════════════════════════════════════════════════════════════════

def _cache_read(path: str) -> Optional[Dict]:
    try:
        if not os.path.exists(path):
            return None
        if time.time() - os.path.getmtime(path) > CACHE_TTL:
            return None
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:  # noqa: BLE001
        return None


def _cache_write(path: str, data: Dict) -> None:
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, path)
    except Exception:  # noqa: BLE001
        pass


# ═══════════════════════════════════════════════════════════════════════════════
# 5) واجهة مبسّطة
# ═══════════════════════════════════════════════════════════════════════════════

def search_patents(query_text: str, field: str = "TXT", limit: int = 20,
                   base_url: Optional[str] = None) -> SearchResult:
    """بحث واحد (20 نتيجة/صفحة). يُعيد SearchResult دائماً — لا يرمي."""
    pages = max(1, min(10, (int(limit) + 19) // 20))
    client = InapiClient(base_url=base_url)
    try:
        res = client.search(query_text, field=field, max_pages=pages)
        res.records = res.records[: max(1, int(limit))]
        return res
    finally:
        client.close()


def prior_art_probe(title: str, keywords: Optional[List[str]] = None,
                    limit_per_term: int = 10) -> Dict:
    """
    فحص أولي للسابقة: يبحث بالعنوان ثم بالكلمات المفتاحية ويجمع النتائج.
    المؤشّر أولي لا حكم قانوني — والوسم صريح في المخرَج.
    """
    terms: List[str] = []
    if title and title.strip():
        terms.append(title.strip())
    seen_low = {t.lower() for t in terms}
    for kw in (keywords or []):
        kw = (kw or "").strip()
        if kw and kw.lower() not in seen_low:
            terms.append(kw)
            seen_low.add(kw.lower())
    terms = terms[:6]

    hits: Dict[str, PatentRecord] = {}
    errors: List[str] = []
    totals: Dict[str, int] = {}
    client = InapiClient()
    try:
        for term in terms:
            res = client.search(term, field="TXT",
                                max_pages=max(1, (limit_per_term + 19) // 20))
            if res.error:
                errors.append("%s: %s" % (term, res.error))
                continue
            totals[term] = res.total
            for rec in res.records:
                if rec.app_id and rec.app_id not in hits:
                    hits[rec.app_id] = rec
    finally:
        client.close()

    ranked = sorted(hits.values(), key=lambda r: -_relevance(title, r))
    for rec in ranked:
        rec.extra["relevance"] = "%.0f%%" % (100 * _relevance(title, rec))
    return {
        "terms": terms,
        "totals": totals,
        "records": ranked[: max(limit_per_term, 20)],
        "errors": errors,
        "disclaimer": ("نتائج هذا الفحص من قاعدة INAPI الوطنية فقط، وهي مؤشّر أولي وليست فحصاً "
                       "رسمياً للسابقة. الفحص الرسمي يبقى من اختصاص INAPI ومحامي ملكية صناعية معتمد."),
    }


def _relevance(title: str, rec: PatentRecord) -> float:
    """تشابه بسيط (Jaccard على الكلمات > 3 حروف) — بلا نماذج وبلا إنترنت."""
    a = {w for w in normalize(title).split() if len(w) > 3}
    b = {w for w in normalize(rec.title).split() if len(w) > 3}
    if not a or not b:
        return 0.0
    return len(a & b) / float(len(a | b))


def format_result_markdown(res: SearchResult, max_rows: int = 20) -> str:
    """تقرير ماركداون/عربي جاهز للعرض أو التصدير."""
    if not res.ok:
        return ("### ⚠️ تعذّر الفحص في INAPI\n\n"
                "**السبب:** %s\n\n"
                "**بديل مباشر:** [قاعدة البيانات الجزائرية للبراءات](%s)\n"
                % (res.error, PORTAL_URL))
    lines = ["### 🇩🇿 نتائج قاعدة INAPI الوطنية",
             "- **الاستعلام:** `%s` — الحقل: %s" % (res.query, QUERY_FIELDS.get(res.field, res.field)),
             "- **المجموع في القاعدة:** %d" % res.total,
             "- **المعروض:** %d — عدد الصفحات: %d" % (len(res.records), res.pages_fetched),
             "- **الزمن:** %.1f ثانية" % res.elapsed_s, ""]
    if not res.records:
        lines.append("_لا نتائج مطابقة. جرّب مرادفاً أو كلمة أعمّ._")
        return "\n".join(lines)
    lines.append("| # | العنوان | رقم الإيداع | تاريخ الإيداع | CIB | المُودِع |")
    lines.append("|---|---|---|---|---|---|")
    for i, rec in enumerate(res.records[:max_rows], 1):
        title = (rec.title or "—").replace("|", "/")
        lines.append("| %d | %s | %s | %s | %s | %s |" % (
            i, title[:110], rec.app_number or "—", rec.filing_date or "—",
            (rec.ipc or "—")[:34], ", ".join(rec.applicants)[:48] or "—"))
    return "\n".join(lines)


def format_detail_markdown(detail: Dict) -> str:
    """تقرير تفاصيل براءة واحدة بالعربية."""
    if not detail:
        return "_لا تفاصيل._"
    rows = [
        ("عنوان الاختراع", detail.get("title")),
        ("رقم الإيداع", detail.get("app_number")),
        ("تاريخ الإيداع", detail.get("filing_date")),
        ("رقم التسجيل", detail.get("reg_number")),
        ("تاريخ التسجيل", detail.get("reg_date")),
        ("تاريخ الانتهاء", detail.get("expiry_date")),
        ("نوع الطلب", detail.get("type")),
        ("تصنيف CIB", detail.get("ipc")),
        ("المُودِع", " · ".join(detail.get("applicants") or [])),
        ("المُخترع", " · ".join(detail.get("inventors") or [])),
        ("الوكيل", " · ".join(detail.get("representative") or [])),
        ("PCT", detail.get("pct_number")),
    ]
    out = ["#### 📄 %s" % (detail.get("title") or detail.get("app_id", "—")), "",
           "| البند | القيمة |", "|---|---|"]
    for label, value in rows:
        if value:
            out.append("| %s | %s |" % (label, str(value).replace("|", "/")[:220]))
    if detail.get("abstract"):
        out += ["", "**الملخّص:**", "", detail["abstract"]]
    if detail.get("claims"):
        claims = detail["claims"]
        out += ["", "**عناصر الحماية (مقتطف):**", "",
                claims[:1200] + ("…" if len(claims) > 1200 else "")]
    out += ["", "_المصدر: قاعدة INAPI الوطنية — قراءة مباشرة · %s_" %
            detail.get("fetched_at", "—")]
    return "\n".join(out)


def engine_status() -> Dict:
    """هل المنصة تستجيب الآن؟ (لا يستهلك بحثاً)"""
    ok, detail = False, ""
    for base in BASE_CANDIDATES:
        try:
            r = requests.get(base + PUBLIC_PATENTS, timeout=20,
                             headers={"User-Agent": USER_AGENT})
            if r.status_code == 200:
                ok, detail = True, "%s — متاحة" % base
                break
            detail = "%s — %s" % (base, r.status_code)
        except Exception as exc:  # noqa: BLE001
            detail = "%s — %s" % (base, type(exc).__name__)
    return {"ok": ok, "detail": detail, "portal": PORTAL_URL}


if __name__ == "__main__":
    import sys

    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print("=== فحص الحالة ===")
    print(engine_status())
    print("\n=== بحث: ciment ===")
    r = search_patents("ciment", limit=20)
    print(format_result_markdown(r))
    if r.records:
        print("\n=== تفاصيل أول نتيجة ===")
        with InapiClient() as c:
            try:
                print(format_detail_markdown(c.detail(r.records[0].app_id))[:2200])
            except InapiError as exc:
                print("فشل التفاصيل:", exc.message_ar)
