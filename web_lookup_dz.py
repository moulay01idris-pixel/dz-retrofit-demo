# -*- coding: utf-8 -*-
# web_lookup_dz.py — DZ-RetroFit v25.7 — البحث في الويب عن مقاسات المنتجات
# يبحث (DuckDuckGo مجاناً بلا مفتاح) → يفتح أفضل الصفحات → يستخرج «طول × عرض × ارتفاع» → يحوّلها إلى مم.
# لا يعتمد المقاس تلقائياً: يعرض المرشّحين ليختار المستخدم ويؤكد (التخمين الخاطئ أسوأ من لا شيء).
import re
import html as _html
from collections import OrderedDict
from typing import Dict, List, Optional
from urllib.parse import unquote, urlparse, parse_qs

import requests

_UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                     "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"}

_NUM = r"(\d{1,4}(?:[.,]\d{1,2})?)"
_SEP = r"\s*[x×X✕*]\s*"
_UNIT = r"(mm|cm|m|in|inch|inches|\"|″|”|ft|مم|سم|ملم)"
_TRIPLE = re.compile(_NUM + r"\s*" + _UNIT + r"?" + _SEP + _NUM + r"\s*" + _UNIT + r"?" + _SEP + _NUM +
                     r"\s*" + _UNIT + r"?", re.IGNORECASE)
_LABELED = re.compile(r"(?i)\b(width|depth|length|height|عرض|عمق|طول|ارتفاع)\b\s*[:=]?\s*" + _NUM +
                      r"\s*" + _UNIT)
_TO_MM = {"mm": 1.0, "مم": 1.0, "ملم": 1.0, "cm": 10.0, "سم": 10.0, "m": 1000.0,
          "in": 25.4, "inch": 25.4, "inches": 25.4, '"': 25.4, "″": 25.4, "”": 25.4, "ft": 304.8}


def _num(s: str) -> float:
    return float(s.replace(",", "."))


def _ok(v: float) -> bool:
    return 5 <= v <= 6000


# ═══════════════════════════════════════════════════════════════
# 1) البحث
# ═══════════════════════════════════════════════════════════════
def _clean_html(s: str) -> str:
    return _html.unescape(re.sub(r"<[^>]+>", "", s or "")).strip()


def _real_url(href: str) -> str:
    """روابط DuckDuckGo تُغلَّف بـ //duckduckgo.com/l/?uddg=<الرابط الحقيقي>."""
    href = _html.unescape(href or "")
    if "uddg=" in href:
        q = parse_qs(urlparse(href if href.startswith("http") else "https:" + href).query)
        if q.get("uddg"):
            return unquote(q["uddg"][0])
    if href.startswith("//"):
        return "https:" + href
    return href


def web_search(query: str, max_results: int = 6) -> List[Dict]:
    """يعيد [{title, snippet, url}] — قائمة فارغة عند أي فشل (لا يرفع استثناء)."""
    out: List[Dict] = []
    try:
        resp = requests.post("https://html.duckduckgo.com/html/", data={"q": query}, headers=_UA, timeout=20)
        if resp.status_code != 200:
            return out
        body = resp.text
        links = re.findall(r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', body, re.DOTALL)
        if not links:   # ترتيب الخصائص قد يختلف (href قبل class)
            links = re.findall(r'<a[^>]*href="([^"]+)"[^>]*class="result__a"[^>]*>(.*?)</a>', body, re.DOTALL)
        snippets = re.findall(r'class="result__snippet"[^>]*>(.*?)</a>', body, re.DOTALL)
        for i, (href, title) in enumerate(links[:max_results]):
            out.append({"title": _clean_html(title),
                        "snippet": _clean_html(snippets[i]) if i < len(snippets) else "",
                        "url": _real_url(href)})
    except Exception:
        pass
    return out


def fetch_page_text(url: str, max_chars: int = 80000) -> str:
    """يجلب نص صفحة (بدون سكربتات/أنماط). نص فارغ عند الفشل."""
    if not url.startswith("http"):
        return ""
    try:
        resp = requests.get(url, headers=_UA, timeout=15)
        ctype = resp.headers.get("Content-Type", "") if hasattr(resp, "headers") else ""
        if resp.status_code != 200 or ("html" not in ctype.lower() and "text" not in ctype.lower() and ctype):
            return ""
        t = re.sub(r"(?is)<(script|style|noscript|svg).*?</\1>", " ", resp.text[:600000])
        t = re.sub(r"<[^>]+>", " ", t)
        t = _html.unescape(re.sub(r"\s+", " ", t))
        return t[:max_chars]
    except Exception:
        return ""


# ═══════════════════════════════════════════════════════════════
# 2) استخراج الأبعاد
# ═══════════════════════════════════════════════════════════════
def extract_dimensions_from_text(text: str) -> List[Dict]:
    """
    يستخرج كل «أ × ب × ج» مع وحدتها ويحوّلها إلى مم.
    الترتيب يُحفظ كما ورد (غالباً العرض×العمق×الارتفاع) — والمستخدم يؤكد/يبدّل في الواجهة.
    """
    found: List[Dict] = []
    for m in _TRIPLE.finditer(text or ""):
        a, ua, b, ub, c, uc = m.group(1), m.group(2), m.group(3), m.group(4), m.group(5), m.group(6)
        unit = (uc or ub or ua or "").lower()
        if not unit:
            continue                       # بدون وحدة = غامض، نتجاهله
        k = _TO_MM.get(unit, None)
        if k is None:
            continue
        vals = [_num(a) * k, _num(b) * k, _num(c) * k]
        if not all(_ok(v) for v in vals):
            continue
        ctx = (text[max(0, m.start() - 60): m.start()]).lower()
        found.append({"w": round(vals[0], 1), "d": round(vals[1], 1), "h": round(vals[2], 1),
                      "raw": m.group(0).strip(), "unit": unit,
                      "order_hint": "L×W×H" if re.search(r"l\s*[x×]\s*w", ctx) else
                                    ("W×D×H" if re.search(r"w\s*[x×]\s*d", ctx) else "")})
    # صيغة المسمّيات: Width: 360 mm ... Depth: 160 mm ... Height: 140 mm
    lab: Dict[str, float] = {}
    for m in _LABELED.finditer(text or ""):
        name = m.group(1).lower()
        key = {"width": "w", "عرض": "w", "length": "w", "طول": "w",
               "depth": "d", "عمق": "d", "height": "h", "ارتفاع": "h"}[name]
        v = _num(m.group(2)) * _TO_MM.get(m.group(3).lower(), 1.0)
        if _ok(v) and key not in lab:
            lab[key] = round(v, 1)
    if len(lab) == 3:
        found.append({"w": lab["w"], "d": lab["d"], "h": lab["h"], "raw": "(مسمّيات: عرض/عمق/ارتفاع)",
                      "unit": "mm", "order_hint": "labeled"})
    return found


def _group(cands: List[Dict]) -> List[Dict]:
    """يجمع المرشّحين المتقاربين (±3%) ويعدّ تكرارهم عبر المصادر — التكرار = ثقة أعلى."""
    groups: "OrderedDict[tuple, Dict]" = OrderedDict()
    for c in cands:
        key = tuple(sorted(round(v / 5) for v in (c["w"], c["d"], c["h"])))
        g = groups.get(key)
        if g is None:
            g = dict(c, count=0, sources=[])
            groups[key] = g
        g["count"] += 1
        if c.get("source") and c["source"] not in g["sources"]:
            g["sources"].append(c["source"])
    return sorted(groups.values(), key=lambda g: (-g["count"], -len(g["sources"])))


def find_product_dimensions(product_name: str, extra_terms: str = "", max_pages: int = 3) -> Dict:
    """
    يبحث عن مقاسات منتج حقيقي.
    يعيد {"ok": bool, "candidates": [{w,d,h,count,sources,raw}], "snippets": [...], "error": str}
    """
    name = (product_name or "").strip()
    if len(name) < 3:
        return {"ok": False, "candidates": [], "snippets": [], "error": "اكتب اسم المنتج أو موديله أولاً"}
    queries = [f"{name} {extra_terms} dimensions mm".strip(),
               f"{name} specifications size width depth height".strip()]
    results: List[Dict] = []
    seen_urls = set()
    for q in queries:
        for r in web_search(q, 6):
            if r["url"] and r["url"] not in seen_urls:
                seen_urls.add(r["url"])
                results.append(r)
    if not results:
        return {"ok": False, "candidates": [], "snippets": [],
                "error": "لم تُرجع محركات البحث نتائج (تحقق من الإنترنت أو جرّب اسماً آخر)"}
    cands: List[Dict] = []
    for r in results:   # مقتطفات البحث نفسها
        for c in extract_dimensions_from_text(r["title"] + " . " + r["snippet"]):
            c["source"] = r["url"] or r["title"]
            cands.append(c)
    for r in results[:max_pages]:   # ثم نص أهم الصفحات
        txt = fetch_page_text(r["url"])
        for c in extract_dimensions_from_text(txt):
            c["source"] = r["url"]
            cands.append(c)
    grouped = _group(cands)
    return {"ok": bool(grouped), "candidates": grouped[:6],
            "snippets": [f"{r['title']} — {r['snippet']}" for r in results[:6]],
            "error": "" if grouped else "وُجدت صفحات لكن دون مقاسات صريحة — أدخل المقاسات يدوياً أو من ورقة المنتج"}


def ask_llm_for_dimensions(product_name: str, evidence: List[str]) -> Optional[Dict]:
    """اختياري: يطلب من النموذج اختيار المقاس الأرجح من الأدلة (يحتاج llm_hub_dz). يعيد None عند الفشل."""
    try:
        import llm_hub_dz as hub
    except Exception:
        return None
    if not evidence or not hub.available():
        return None
    system = ("You extract the real physical dimensions of a product from web evidence. "
              "Reply ONLY with JSON: {\"width_mm\":num,\"depth_mm\":num,\"height_mm\":num,"
              "\"confidence\":\"high|medium|low\",\"notes\":\"short\"}. "
              "Width = left-right, depth = front-back, height = vertical. If evidence is unclear, use null values.")
    user = f"Product: {product_name}\nEvidence:\n" + "\n".join(f"- {e[:400]}" for e in evidence[:8])
    try:
        text, source, _ = hub.chat_auto([{"role": "system", "content": system},
                                         {"role": "user", "content": user}], temperature=0.0)
    except Exception:
        return None
    data = hub.extract_json(text)
    if not data:
        return None
    try:
        vals = [data.get("width_mm"), data.get("depth_mm"), data.get("height_mm")]
        if any(v is None for v in vals):
            return None
        w, d, h = (float(v) for v in vals)
        if not all(_ok(v) for v in (w, d, h)):
            return None
        return {"w": w, "d": d, "h": h, "confidence": data.get("confidence", "low"),
                "notes": str(data.get("notes", ""))[:200], "source": source}
    except Exception:
        return None
