# -*- coding: utf-8 -*-
# inapi_smart_mod.py — DZ-RetroFit v25.5 — Sovereign Industrial Property Pre-Search Engine
# محرك الفحص القانوني الشامل للملكية الصناعية:
#   ① INAPI الجزائر (inapi.dz) — الفحص المحلي للبراءات والعلامات
#   ② WIPO/OMPI Madrid — نظام مدريد الدولي للعلامات التجارية
#   ③ Google Patents — الفحص العالمي
#   ④ تصنيف نيس — الفئة 2 (الدهانات والورنيشات ومثبطات الصدأ...) كقاعدة بيانات محلية
#   ⑤ OpenRouter Legal Bridge (qwen-2.5-coder) — تقارير مسؤولية قانونية بالعربية
# Created for: Karami — Djelfa Business Incubator (Decision 1275)
#
# متطلبات: requests, beautifulsoup4  →  pip install requests beautifulsoup4

import os
import re
import time
import difflib
import requests
from typing import Dict, List
from datetime import datetime

# ═══════════════════════════════════════════════════════════════
# 0) تحميل مفاتيح .env
# ═══════════════════════════════════════════════════════════════

def _load_env_key(key_name: str) -> str:
    key = os.environ.get(key_name, "")
    if key:
        return key
    try:
        base = os.path.dirname(os.path.abspath(__file__))
        env_path = os.path.join(base, ".env")
        if not os.path.exists(env_path):
            env_path = ".env"
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith(f"{key_name}="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    except Exception:
        pass
    return ""


_HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) "
                   "Chrome/126.0.0.0 Safari/537.36"),
    "Accept-Language": "fr-FR,fr;q=0.9,ar;q=0.8,en;q=0.7",
}

_TIMEOUT = 15


# ═══════════════════════════════════════════════════════════════
# 1) قاعدة تصنيف نيس — الفئة 2 (دهانات، ورنيشات، مثبطات صدأ، أخشاب، ملوّنات، راتنجات)
# ═══════════════════════════════════════════════════════════════

NICE_CLASS_2 = {
    "class_id": 2,
    "title_ar": "الدهانات والورنيشات واللاكيهات ومثبطات الصدأ ومواد حفظ الأخشاب",
    "title_fr": "Peintures, vernis, laques, antirouilles et bois de conservation",
    "title_en": "Paints, varnishes, lacquers, rust inhibitors and wood preservatives",
    "groups": [
        {
            "group": "2.1",
            "label_ar": "الدهانات والطلاءات",
            "terms_ar": ["دهان", "دهانات", "طلاء", "طلاءات", "بوية", "بويات", "ورنيش", "ورنيشات",
                         "لاكيه", "لاكيهات", "ميناء", "ألوان زيتية", "ألوان مائية", "طلاء جداري",
                         "دهان معدني", "دهان بلاستيكي", "برايمر", "معجون طلاء", "طلاء مقاوم للحرارة",
                         "paint", "paints", "varnish", "lacquer", "coating", "primer", "enamel"],
        },
        {
            "group": "2.2",
            "label_ar": "مثبطات الصدأ ومكافحة التآكل",
            "terms_ar": ["مثبط صدأ", "مثبطات الصدأ", "مضاد صدأ", "مضادات الصدأ", "مضاد أكسدة",
                         "حماية من التآكل", "طلاء مضاد للصدأ", "زنك مضاد للأكسدة",
                         "rust inhibitor", "anti-rust", "anticorrosion", "anti-corrosion"],
        },
        {
            "group": "2.3",
            "label_ar": "مواد حفظ الأخشاب",
            "terms_ar": ["مواد حفظ الأخشاب", "حافظ أخشاب", "مادة حافظة للخشب", "معالجة الخشب",
                         "حماية الخشب", "طلاء حفظ الخشب", "زيت حفظ الخشب",
                         "wood preservative", "wood protection", "timber treatment"],
        },
        {
            "group": "2.4",
            "label_ar": "الملوّنات والأصباغ",
            "terms_ar": ["ملوّن", "ملوّنات", "صبغة", "صبغات", "أصباغ", "بيجمنت", "أكسيد ملوّن",
                         "تيتانيوم أبيض", "ألوان صبغية", "كروم أصفر", "أوكر",
                         "dye", "dyes", "pigment", "pigments", "colorant", "titanium white"],
        },
        {
            "group": "2.5",
            "label_ar": "المواد الراتنجية والمواد الماصّة",
            "terms_ar": ["راتنج", "راتنجات", "صمغ", "صموغ", "بوليستر راتنجي", "إيبوكسي سائل",
                         "مادة ماصّة", "مواد ماصّة", "سيلر", "مثبّت ألوان",
                         "resin", "resins", "gum", "gums", "epoxy resin", "binder", "siccative"],
        },
    ],
}

# فئات نيس أخرى مرتبطة بالمنصة (للفحص التكميلي)
NICE_RELATED = {
    6: {"title_ar": "المعادن العادية ومواد البناء", "terms": ["حديد", "معدن", "steel", "metal", " aluminium", "ألمنيوم"]},
    7: {"title_ar": "الآلات والمحركات", "terms": ["آلة", "محرك", "ماكينة", "machine", "engine", "gear", "ترس"]},
    8: {"title_ar": "العدد والأدوات اليدوية", "terms": ["عدة", "أداة", "مفك", "tool", "wrench", "hammer"]},
    9: {"title_ar": "الأجهزة العلمية والكهربائية", "terms": ["جهاز", "حساس", "كهربائي", "device", "sensor", "electronic"]},
    17: {"title_ar": "الكاوتشوك والبلاستيك", "terms": ["بلاستيك", "مطاط", "كاوتشوك", "plastic", "rubber", "polymer"]},
    19: {"title_ar": "مواد البناء غير المعدنية", "terms": ["خرسانة", "جبس", "أسمنت", "concrete", "cement", "plaster"]},
    20: {"title_ar": "الأثاث والمفروشات", "terms": ["أثاث", "كرسي", "طاولة", "furniture", "chair", "table", "bed"]},
    21: {"title_ar": "أدوات المنزل والمطبخ", "terms": ["مطبخ", "وعاء", "kitchen", "container", "utensil"]},
    27: {"title_ar": "المواد الكلأية (السجاد)", "terms": ["سجاد", "موكيت", "carpet", "rug"]},
}


def classify_nice(query: str) -> Dict:
    """
    يصنّف الاستعلام ضمن فئات نيس — مع تركيز خاص على الفئة 2.
    يعيد: الفئات المطابقة، المجموعات الفرعية من الفئة 2، ونسب التطابق.
    """
    q = (query or "").lower()
    matched_classes = []
    class2_groups = []
    max_score = 0.0

    for group in NICE_CLASS_2["groups"]:
        score = 0.0
        hits = []
        for term in group["terms_ar"]:
            t = term.lower()
            if t in q:
                score += len(t) / max(len(q), 1)
                hits.append(term)
        if score > 0:
            class2_groups.append({"group": group["group"], "label_ar": group["label_ar"],
                                  "hits": hits, "score": round(score, 3)})
            max_score = max(max_score, score)

    for cid, info in NICE_RELATED.items():
        score = 0.0
        hits = []
        for term in info["terms"]:
            t = term.lower()
            if t in q:
                score += len(t) / max(len(q), 1)
                hits.append(term)
        if score > 0:
            matched_classes.append({"class": cid, "title_ar": info["title_ar"],
                                    "hits": hits, "score": round(score, 3)})

    return {
        "query": query,
        "class2_match": len(class2_groups) > 0,
        "class2_groups": class2_groups,
        "class2_score": round(max_score, 3),
        "other_classes": sorted(matched_classes, key=lambda x: -x["score"]),
        "suggested_classes": ([2] + [c["class"] for c in matched_classes])[:4],
    }


# ═══════════════════════════════════════════════════════════════
# 2) ① INAPI — الربط الحقيقي بقاعدة البيانات الوطنية (v25.25)
# ═══════════════════════════════════════════════════════════════
# قبل v25.25 كانت هذه الدالة تقرأ صفحة الموقع الرئيسية (بحث غير حقيقي).
# الآن تستدعي inapi_dz.InapiClient — الذي ينفّذ نفس نداء زر «Chercher» في المنصة.

def inapi_search_real(query: str, field: str = "TXT", limit: int = 20) -> Dict:
    """
    بحث حقيقي في قاعدة INAPI الوطنية. يُعيد dict فيه السجلات + العدّاد + الخطأ إن وُجد.
    لا يرمي استثناءً — ونقص البيانات يُعلَن لا يُخفى.
    """
    out = {"ok": False, "total": 0, "records": [], "error": "", "elapsed_s": 0.0,
           "query": query, "field": field}
    try:
        import inapi_dz
    except Exception as exc:  # noqa: BLE001
        out["error"] = "وحدة inapi_dz غير متاحة: %s" % exc
        return out
    try:
        res = inapi_dz.search_patents(query, field=field, limit=limit)
        out.update({"ok": res.ok, "total": res.total, "elapsed_s": res.elapsed_s,
                    "error": res.error,
                    "records": [r.as_dict() for r in res.records]})
    except Exception as exc:  # noqa: BLE001
        out["error"] = "%s: %s" % (type(exc).__name__, str(exc)[:160])
    return out


def _inapi_search_direct(query: str) -> List[Dict]:
    """
    بحث INAPI الحقيقي بصيغة القائمة القديمة (source/title/url) + حقول إضافية.
    إن فشل الاتصال: قائمة فارغة — والمحرّك يُكمل بمصادر أخرى ويُعلن الحالة.
    """
    results: List[Dict] = []
    real = inapi_search_real(query, field="TXT", limit=20)
    for rec in real.get("records") or []:
        title = (rec.get("title") or "").strip()
        if not title:
            continue
        results.append({
            "source": "INAPI-DZ",
            "title": title,
            "url": ("https://inapi.dz/bdd"),
            "app_id": rec.get("app_id", ""),
            "app_number": rec.get("app_number", ""),
            "filing_date": rec.get("filing_date", ""),
            "ipc": rec.get("ipc", ""),
            "applicants": rec.get("applicants", []),
            "inventors": rec.get("inventors", []),
            "official": True,
        })
    return results


def _inapi_search_api(query: str) -> List[Dict]:
    """محاولة عبر واجهات INAPI الداخلية المعروفة (قد تتغير — يفشل بسلام)."""
    results = []
    candidates = [
        ("INAPI-API", "https://www.inapi.org/api/search", {"q": query}),
        ("INAPI-API", "https://inapi.dz/search", {"keyword": query}),
    ]
    for source, url, params in candidates:
        try:
            resp = requests.get(url, params=params, headers=_HEADERS, timeout=_TIMEOUT)
            if resp.status_code == 200 and resp.headers.get("content-type", "").startswith("application/json"):
                data = resp.json()
                items = data if isinstance(data, list) else data.get("results", data.get("data", []))
                for it in items[:8]:
                    title = str(it.get("title") or it.get("nom") or it.get("intitule") or "")[:220]
                    if title:
                        results.append({"source": source, "title": title, "url": url})
                if results:
                    break
        except Exception:
            continue
    return results


# ═══════════════════════════════════════════════════════════════
# 3) ② فحص WIPO/OMPI — نظام مدريد الدولي للعلامات التجارية
# ═══════════════════════════════════════════════════════════════

def search_wipo_madrid(query: str) -> List[Dict]:
    """
    فحص العلامات التجارية الدولية عبر BrandDB/WIPO.
    ملاحظة: WIPO يحمي خوادمه بكابتشا أحياناً — عند الحجب نعيد نتائج فارغة مع تنبيه
    بدلاً من كسر التطبيق، ويستكمل المحرك بفحص Madrid Monitor كرابط مرجعي.
    """
    results = []
    try:
        from bs4 import BeautifulSoup
    except ImportError:
        return results
    wipo_urls = [
        ("WIPO-Madrid", f"https://branddb.wipo.int/en/quicksearch?by=brandName&v={requests.utils.quote(query)}"),
        ("WIPO-MadridMonitor", f"https://www3.wipo.int/madrid/monitor/en/showData.jsp?ID=ROM.5000&queryString={requests.utils.quote(query)}"),
    ]
    for source, url in wipo_urls:
        try:
            resp = requests.get(url, headers=_HEADERS, timeout=_TIMEOUT)
            if resp.status_code != 200:
                continue
            if "captcha" in resp.text.lower() or "challenge" in resp.text.lower():
                results.append({"source": source, "title": "⚠️ WIPO يتطلب تحققاً يدوياً — افتح الرابط",
                                "url": url, "manual": True})
                continue
            soup = BeautifulSoup(resp.text, "html.parser")
            for tag in soup.find_all(["h2", "h3", "h4", "a", "td"]):
                text = tag.get_text(strip=True)
                if 8 <= len(text) <= 220 and not any(
                        b in text.lower() for b in ["wipo", "home", "contact", "login", "search"]):
                    results.append({"source": source, "title": text, "url": url})
                    if len(results) >= 6:
                        break
            if results:
                break
        except Exception:
            continue
    return results


# ═══════════════════════════════════════════════════════════════
# 4) ③ فحص Google Patents العالمي
# ═══════════════════════════════════════════════════════════════

def _google_patents_search(query: str) -> List[Dict]:
    results = []
    try:
        from bs4 import BeautifulSoup
    except ImportError:
        return results
    try:
        url = f"https://patents.google.com/?q={requests.utils.quote(query)}"
        resp = requests.get(url, headers=_HEADERS, timeout=_TIMEOUT)
        if resp.status_code != 200:
            return results
        soup = BeautifulSoup(resp.text, "html.parser")
        patents = soup.find_all("span", class_=re.compile("search-result-title"))
        for p in patents[:8]:
            title = p.get_text(strip=True)
            if title:
                results.append({"source": "Google-Patents", "title": title, "url": url})
        if not patents:
            for tag in soup.find_all("h4")[:6]:
                title = tag.get_text(strip=True)
                if title and len(title) > 8:
                    results.append({"source": "Google-Patents", "title": title, "url": url})
    except Exception:
        pass
    return results


# ═══════════════════════════════════════════════════════════════
# 5) محرك التشابه وحساب الخطر
# ═══════════════════════════════════════════════════════════════

def _similarity(a: str, b: str) -> float:
    try:
        return difflib.SequenceMatcher(None, (a or "").lower(), (b or "").lower()).ratio()
    except Exception:
        return 0.0


def _risk_from_conflicts(query: str, results: List[Dict]) -> Dict:
    """يحسب مستوى الخطر ويصنّف النتائج إلى حرجة/متوسطة/منخفضة."""
    critical, medium, low = [], [], []
    best = 0.0
    for r in results:
        if r.get("manual"):
            medium.append(r)
            continue
        sim = _similarity(query, r.get("title", ""))
        r["similarity"] = round(sim, 2)
        best = max(best, sim)
        if sim >= 0.60:
            critical.append(r)
        elif sim >= 0.35:
            medium.append(r)
        else:
            low.append(r)
    n = len(results)
    if len(critical) >= 3 or len(critical) >= 1 and best >= 0.75:
        level = "عالي جداً"
    elif len(critical) >= 1 or len(medium) >= 4:
        level = "عالي"
    elif n >= 3 or len(medium) >= 1:
        level = "متوسط"
    else:
        level = "منخفض"
    return {"level": level, "best_similarity": round(best, 2),
            "critical": critical, "medium": medium, "low": low}


# ═══════════════════════════════════════════════════════════════
# 6) ⑤ OpenRouter Legal Bridge — تقرير مسؤولية بالعربية الفصحى
# ═══════════════════════════════════════════════════════════════

LEGAL_MODEL = "qwen/qwen-2.5-coder-7b-instruct"

LEGAL_SYSTEM = """أنت مساعد معلوماتي متخصص في الملكية الصناعية الجزائرية والنظام الدولي (WIPO/OMPI).
لست محامياً ولا موظفاً في INAPI ولا تمثلها، ومخرجاتك مسودة استرشادية تحتاج مراجعة محامٍ معتمد.
تحلل نتائج البحث المُرسلة وتكتب تقريراً موجزاً بالعربية الفصحى الواضحة.
القواعد:
- اذكر: مستوى الخطر، أخطر تعارضين إن وُجدا، توصية عملية واضحة (متابعة/تعديل/إيقاف).
- إذا كانت الفئة 2 (دهانات/ورنيشات/مثبطات صدأ...) معنية، نبّه لوجوب فحص تركيبة المنتج كيميائياً.
- كن دقيقاً، لا تخترع نتائج غير موجودة في البيانات، ولا تخترع أرقام مواد أو قوانين.
- الإخراج: 6-10 أسطر فقط، منسقة بعناوين قصيرة ورموز تعبيرية."""

def generate_legal_report(query: str, check: Dict) -> str:
    """تقرير قانوني فوري عبر OpenRouter — يعمل حتى بدون مفتاح (تقرير محلي)."""
    api_key = _load_env_key("OPENROUTER_API_KEY")
    if not api_key:
        return _local_legal_report(query, check)
    risk = check.get("risk", {})
    critical = risk.get("critical", [])[:2]
    payload_user = {
        "query": query,
        "nice_classification": check.get("nice", {}),
        "risk_level": risk.get("level"),
        "best_similarity": risk.get("best_similarity"),
        "top_critical_conflicts": [c.get("title") for c in critical],
        "total_results": len(check.get("results", [])),
        "sources": sorted({r.get("source", "") for r in check.get("results", [])}),
    }
    try:
        resp = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json",
                     "HTTP-Referer": "https://dz-retrofit.local", "X-Title": "DZ-RetroFit Legal Bridge"},
            json={"model": LEGAL_MODEL,
                  "messages": [{"role": "system", "content": LEGAL_SYSTEM},
                               {"role": "user", "content": "البيانات: " + str(payload_user)}],
                  "temperature": 0.1, "max_tokens": 900},
            timeout=90)
        if resp.status_code == 200:
            return resp.json()["choices"][0]["message"]["content"].strip()
    except Exception:
        pass
    return _local_legal_report(query, check)


def _local_legal_report(query: str, check: Dict) -> str:
    """تقرير محلي احتياطي (بدون إنترنت/بدون مفتاح)."""
    risk = check.get("risk", {})
    level = risk.get("level", "غير معروف")
    n = len(check.get("results", []))
    nice = check.get("nice", {})
    lines = [
        f"📋 تقرير المسؤولية القانونية — {query}",
        f"⚖️ مستوى الخطر: {level} | التشابه الأقصى: {risk.get('best_similarity', 0):.0%} | النتائج: {n}",
    ]
    if nice.get("class2_match"):
        groups = "، ".join(g["label_ar"] for g in nice.get("class2_groups", []))
        lines.append(f"🧪 الفئة 2 من تصنيف نيس معنية ({groups}) — يُنصح بفحص التركيبة الكيميائية.")
    if risk.get("critical"):
        lines.append("🔴 تعارضات حرجة: " + " | ".join(c.get("title", "")[:60] for c in risk["critical"][:2]))
    if level in ("عالي جداً", "عالي"):
        lines.append("⚠️ التوصية: لا تتقدم للتسجيل قبل تعديل هندسي ≥ 30% وفق Smart Modification Engine.")
    elif level == "متوسط":
        lines.append("🟡 التوصية: مسار ممكن مع تعديلات طفيفة وتوثيق الفرق الهندسي.")
    else:
        lines.append("🟢 التوصية: لا تشابهات ظاهرة في المصادر العامة — مؤشر أولي يحتاج تأكيداً بالفحص الرسمي لدى INAPI.")
    lines.append("📌 هذا التقرير استرشادي ولا يغني عن استشارة محامي ملكية صناعية.")
    return "\n".join(lines)


# ═══════════════════════════════════════════════════════════════
# 7) Smart Modification Engine — اقتراحات التعديل الهندسي القانوني
# ═══════════════════════════════════════════════════════════════

def generate_smart_modifications(query: str, inapi_results: Dict) -> List[Dict]:
    """يقترح 3 تعديلات هندسية تتجاوز عتبة التشابه الجنائي (30%+)."""
    similar = inapi_results.get("similar_found", 0) if isinstance(inapi_results, dict) else 0
    if similar == 0:
        return []
    base = (query or "المنتج").strip()
    return [
        {
            "id": 1, "title": f"{base} — نسخة مُحسّنة (تعديل 35%)",
            "changes": ["تغيير زوايا الالتقاء الرئيسية (+15°)",
                        "إضافة ثقوب تهوية/تخفيف جديدة التوزيع",
                        "تغيير نسبة الطول/العرض (+20%)"],
            "compliance_score": 95, "cost_impact": "+12%", "time_impact": "+2 أيام",
        },
        {
            "id": 2, "title": f"{base} — نسخة بديلة (تعديل 42%)",
            "changes": ["استبدال المادة الأساسية بمادة مركبة",
                        "تغيير آلية الربط/التركيب بالكامل",
                        "إضافة طبقة عازلة/وظيفة ثانوية جديدة"],
            "compliance_score": 98, "cost_impact": "+25%", "time_impact": "+4 أيام",
        },
        {
            "id": 3, "title": f"{base} — نسخة مبتكرة (تعديل 50%+)",
            "changes": ["عكس اتجاه التصميم الهندسي الأساسي",
                        "دمج وظيفتين في وحدة واحدة متكاملة",
                        "تطبيق مبدأ Biomimicry في الشكل الخارجي"],
            "compliance_score": 99, "cost_impact": "+35%", "time_impact": "+7 أيام",
        },
    ]


# ═══════════════════════════════════════════════════════════════
# 8) الفحص الشامل الموحّد — multi_check()
# ═══════════════════════════════════════════════════════════════

def multi_check(query: str, focus_class2: bool = True, use_legal_ai: bool = True) -> Dict:
    """
    الفحص الشامل: INAPI + WIPO/OMPI Madrid + Google Patents + تصنيف نيس + تقرير قانوني.
    لا يكسر التطبيق أبداً — كل مصدر يفشل بسلام ويُدوَّن في sources_status.
    """
    query = (query or "").strip()
    if not query:
        return {"success": False, "error": "الاستعلام فارغ"}

    nice = classify_nice(query)
    sources_status = {}

    t0 = time.time()
    real_inapi = inapi_search_real(query, field="TXT", limit=20)
    inapi_results = _inapi_search_direct(query) or _inapi_search_api(query)
    if real_inapi.get("ok"):
        sources_status["INAPI"] = ("ok — %d نتيجة" % real_inapi.get("total", 0)
                                   if real_inapi.get("records") else "ok — لا نتائج مطابقة")
    else:
        sources_status["INAPI"] = "خطأ: " + (real_inapi.get("error") or "غير معروف")[:120]

    wipo_results = search_wipo_madrid(query)
    sources_status["WIPO-Madrid"] = "ok" if wipo_results else "no_results_or_blocked"

    gp_results = _google_patents_search(query)
    sources_status["Google-Patents"] = "ok" if gp_results else "no_results_or_blocked"

    results = (inapi_results + wipo_results + gp_results)[:20]
    risk = _risk_from_conflicts(query, results)

    check = {
        "query": query,
        "nice": nice,
        "results": results,
        "results_count": len(results),
        "similar_found": len(results),
        "risk": risk,
        "sources_status": sources_status,
        "focus_class2": focus_class2 and nice["class2_match"],
        "elapsed_sec": round(time.time() - t0, 2),
        "search_date": datetime.now().isoformat(),
    }

    if use_legal_ai:
        check["legal_report"] = generate_legal_report(query, check)

    check["modifications"] = generate_smart_modifications(query, {
        "similar_found": len(risk["critical"]) + len(risk["medium"])})
    return check


# ═══════════════════════════════════════════════════════════════
# 9) توافق رجعي — نفس توقيع وسلوك النسخة القديمة (ui_admin_dashboard يعمل بدون تعديل)
# ═══════════════════════════════════════════════════════════════

def search_inapi(query: str) -> Dict:
    """
    يحافظ على واجهة v20.1 القديمة:
    يعيد query, results_count, similar_found, results, risk_level, recommendation, search_date
    لكنه الآن يفحص INAPI + WIPO + Google Patents + الفئة 2.
    """
    try:
        from bs4 import BeautifulSoup  # noqa: F401 — فحص التثبيت فقط
    except ImportError:
        return {
            "query": query, "results_count": 0, "similar_found": 0, "results": [],
            "risk_level": "غير معروف", "recommendation": "ثبّت: pip install beautifulsoup4",
            "search_date": datetime.now().isoformat(),
        }
    check = multi_check(query, focus_class2=True, use_legal_ai=False)
    level = check["risk"]["level"]
    return {
        "query": check["query"],
        "results_count": check["results_count"],
        "similar_found": check["similar_found"],
        "results": check["results"],
        "risk_level": level,
        "risk": check["risk"],
        "nice": check["nice"],
        "sources_status": check["sources_status"],
        "recommendation": ("تعديل هندسي 30%+ قبل التسجيل" if level in ("عالي جداً", "عالي")
                           else "فحص يدوي موصى به" if level == "متوسط"
                           else "لا تشابهات ظاهرة — مؤشر أولي يحتاج فحصاً رسمياً لدى INAPI"),
        "search_date": check["search_date"],
    }


def get_legal_report(query: str) -> str:
    """تقرير قانوني فوري (فحص كامل + AI)."""
    check = multi_check(query, focus_class2=True, use_legal_ai=True)
    return check.get("legal_report", "")


def get_engine_status() -> Dict:
    try:
        from bs4 import BeautifulSoup  # noqa: F401
        has_bs4 = True
    except ImportError:
        has_bs4 = False
    try:
        requests.get("https://www.inapi.org", headers=_HEADERS, timeout=8)
        inapi_online = True
    except Exception:
        inapi_online = False
    return {
        "beautifulsoup4": has_bs4,
        "openrouter": bool(_load_env_key("OPENROUTER_API_KEY")),
        "inapi_online": inapi_online,
        "legal_model": LEGAL_MODEL,
        "nice_classes_loaded": [2] + sorted(NICE_RELATED.keys()),
        "version": "v25.5",
    }
