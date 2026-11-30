# -*- coding: utf-8 -*-
# patent_auto_engine.py — DZ-RetroFit v25.16 — محرك فحص الأسبقية الأولي للملكية الصناعية
# ① بحث أولي في **صفحات ويب عامة** (INAPI العامة + WIPO + Google Patents + تصنيف نيس)
#    ⚠️ B1: لا توجد أي واجهة رسمية أو اتفاق مع INAPI — النتائج مؤشرات لا فحص رسمي.
# ② مؤشر الجدارة (Patent Merit Meter) — خوارزمية محلية 100% (تعمل بدون إنترنت)
# ③ مسودة صياغة آلية (Autonomous Patent Drafter) — مستند استرشادي، ليس طلباً نظامياً
# Created for: Karami — Djelfa Business Incubator (Decision 1275)
# يعمل حتى بدون beautifulsoup4 (تحليل regex مدمج) — bs4 يحسّن الدقة فقط

import os
import re
import json
import difflib
import urllib.parse
import requests
from typing import Dict, List
from datetime import datetime

_HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) "
                   "Chrome/126.0.0.0 Safari/537.36"),
    "Accept-Language": "fr-FR,fr;q=0.9,ar;q=0.8,en;q=0.7",
}
_TIMEOUT = 15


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


def _get(url: str, timeout: int = _TIMEOUT) -> str:
    try:
        r = requests.get(url, headers=_HEADERS, timeout=timeout)
        if r.status_code == 200:
            return r.text
    except Exception:
        pass
    return ""


def _strip_tags(html: str) -> str:
    txt = re.sub(r"<[^>]+>", " ", html)
    txt = re.sub(r"\s+", " ", txt)
    return txt.strip()


def _has_arabic(text: str) -> bool:
    return bool(re.search(r"[\u0600-\u06FF]", text or ""))


# ═══════════════════════════════════════════════════════════════
# ترجمة الاستعلام للإنجليزية (Google Patents و WIPO لا يفهمان العربية جيداً)
# ═══════════════════════════════════════════════════════════════

_DICT = {
    "كرسي": "chair", "طاولة": "table", "مكتب": "desk", "سرير": "bed",
    "خزانة": "cabinet", "رف": "shelf", "باب": "door", "نافذة": "window",
    "سلم": "ladder", "قالب": "mold", "هيكل": "frame", "عتاد": "gear",
    "محرك": "engine", "آلة": "machine", "مضخة": "pump", "محرك كهربائي": "electric motor",
    "حديد": "steel", "معدني": "metal", "ألمنيوم": "aluminum", "خشبي": "wooden",
    "بلاستيك": "plastic", "قابل للطي": "foldable", "مسند ظهر": "backrest",
    "دوار": "rotating", "أوتوماتيكي": "automatic", "تلقائي": "automatic",
    "جهاز": "device", "نظام": "system", "أداة": "tool", "معدات": "equipment",
}


def translate_for_search(text: str) -> str:
    """يترجم للإنجليزية: OpenRouter أولاً، ثم قاموس مدمج، ثم النص كما هو."""
    if not _has_arabic(text):
        return (text or "").strip()
    api_key = _load_env_key("OPENROUTER_API_KEY")
    if api_key:
        try:
            r = requests.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={"model": "openai/gpt-4o-mini",
                      "messages": [{"role": "system", "content": "Translate to English. Output ONLY the translation, max 12 words."},
                                   {"role": "user", "content": text}],
                      "max_tokens": 60, "temperature": 0},
                timeout=25)
            if r.status_code == 200:
                out = r.json()["choices"][0]["message"]["content"].strip()
                if out and not _has_arabic(out):
                    return out
        except Exception:
            pass
    out = text
    for ar in sorted(_DICT.keys(), key=len, reverse=True):
        out = re.sub(r"(?<![\w])" + re.escape(ar) + r"(?![\w])", _DICT[ar], out, flags=re.IGNORECASE)
    return out.strip()


# ═══════════════════════════════════════════════════════════════
# قنوات الفحص المباشرة (regex — تعمل بدون bs4)
# ═══════════════════════════════════════════════════════════════

_JUNK = ("accueil", "contact", "mentions", "connexion", "inapi", "home", "login",
         "الرئيسية", "اتصل بنا", "تسجيل الدخول", "menu", "search", "privacy")


def search_inapi_dz(query: str) -> List[Dict]:
    """
    بحث حقيقي في قاعدة INAPI الوطنية (v25.25).

    قبل v25.25 كانت هذه الدالة تقرأ صفحة `www.inapi.org/?s=...` الوصفية وتُعيد
    عناوين مثل «Dessins & Modèles» — أي أنها لم تكن تبحث في البراءات أصلاً.
    الآن تستدعي `inapi_dz.search_patents` الذي ينفّذ نفس نداء زر «Chercher».
    عند فشل الشبكة تُعاد قائمة فارغة بصراحة (لا نتائج ملفَّقة).
    """
    results: List[Dict] = []
    try:
        import inapi_dz as _INAPI
    except Exception:  # noqa: BLE001
        return results

    try:
        res = _INAPI.search_patents(query, field="TXT", limit=6)
    except Exception:  # noqa: BLE001
        return results
    if not res.ok:
        return results

    for rec in res.records[:6]:
        title = (rec.title or "").strip()
        if len(title) < 5:
            continue
        results.append({
            "source": "INAPI",
            "title": title,
            "url": _INAPI.PORTAL_URL,
            "app_id": rec.app_id,
            "app_number": rec.app_number,
            "filing_date": rec.filing_date,
            "ipc": rec.ipc,
            "applicants": rec.applicants,
            "inventors": rec.inventors,
            "official": True,
        })
    return results


def search_google_patents(query_en: str) -> List[Dict]:
    """فحص Google Patents العالمي."""
    results = []
    url = f"https://patents.google.com/?q={urllib.parse.quote(query_en)}"
    html = _get(url)
    if not html:
        return results
    pats = [
        r'<span[^>]*class="[^"]*search-result-title[^"]*"[^>]*>(.*?)</span>',
        r"<h3[^>]*>(.*?)</h3>",
    ]
    for pat in pats:
        for m in re.findall(pat, html, re.DOTALL)[:10]:
            t = _strip_tags(m)
            if 8 <= len(t) <= 220 and not any(j in t.lower() for j in _JUNK):
                if not any(r["title"] == t for r in results):
                    results.append({"source": "Google-Patents", "title": t, "url": url})
        if results:
            break
    return results[:6]


def search_wipo(query_en: str) -> List[Dict]:
    """قناة WIPO/OMPI — مدريد للعلامات التجارية."""
    url = f"https://branddb.wipo.int/en/quicksearch?by=brandName&v={urllib.parse.quote(query_en)}"
    return [{"source": "WIPO-Madrid", "title": "قناة مدريد الدولية للعلامات — افتح للفحص اليدوي المباشر",
             "url": url, "manual": True}]


def ddg_snippets(query_en: str) -> List[Dict]:
    """بحث ويب سريع (DuckDuckGo) كقناة داعمة."""
    results = []
    try:
        r = requests.post("https://html.duckduckgo.com/html/",
                          data={"q": query_en + " patent invention"},
                          headers=_HEADERS, timeout=12)
        if r.status_code == 200:
            for t in re.findall(r'class="result__a"[^>]*>(.*?)</a>', r.text)[:5]:
                txt = _strip_tags(t)
                if 8 <= len(txt) <= 200:
                    results.append({"source": "Web", "title": txt, "url": "https://duckduckgo.com/?q=" + urllib.parse.quote(query_en)})
    except Exception:
        pass
    return results


# ═══════════════════════════════════════════════════════════════
# تصنيف نيس — يستورد من inapi_smart_mod إن توفر، وإلا قاموس مدمج
# ═══════════════════════════════════════════════════════════════

try:
    from inapi_smart_mod import classify_nice as _classify_nice
except Exception:
    def _classify_nice(query: str) -> Dict:
        q = (query or "").lower()
        classes = []
        table = {2: ("دهانات وورنيشات ومثبطات صدأ", ["دهان", "طلاء", "ورنيش", "صدأ", "paint", "varnish", "rust"]),
                 6: ("معادن ومواد بناء", ["حديد", "معدن", "steel", "metal"]),
                 7: ("آلات ومحركات", ["آلة", "محرك", "ترس", "engine", "machine", "gear"]),
                 8: ("عدد وأدوات يدوية", ["عدة", "أداة", "tool", "wrench"]),
                 19: ("مواد بناء غير معدنية", ["خرسانة", "جبس", "concrete"]),
                 20: ("أثاث ومفروشات", ["كرسي", "طاولة", "أثاث", "chair", "table", "furniture"])}
        for cid, (label, terms) in table.items():
            hits = [t for t in terms if t in q]
            if hits:
                classes.append({"class": cid, "title_ar": label, "hits": hits})
        return {"query": query, "class2_match": any(c["class"] == 2 for c in classes),
                "suggested_classes": [c["class"] for c in classes][:4], "other_classes": classes}


# ═══════════════════════════════════════════════════════════════
# ① الفحص التلقائي الشامل — AI Pre-Search Engine
# ═══════════════════════════════════════════════════════════════

def _similarity(a: str, b: str) -> float:
    try:
        return difflib.SequenceMatcher(None, (a or "").lower(), (b or "").lower()).ratio()
    except Exception:
        return 0.0


def compute_risk(query: str, results: List[Dict]) -> Dict:
    critical, medium, low = [], [], []
    best = 0.0
    for r in results:
        if r.get("manual"):
            medium.append(r)
            continue
        sim = _similarity(query, r.get("title", ""))
        r["similarity"] = round(sim, 2)
        best = max(best, sim)
        (critical if sim >= 0.60 else medium if sim >= 0.35 else low).append(r)
    if len(critical) >= 1 and best >= 0.75:
        level = "عالي جداً"
    elif len(critical) >= 1 or len(medium) >= 4:
        level = "عالي"
    elif len(results) >= 3 or len(medium) >= 1:
        level = "متوسط"
    else:
        level = "منخفض"
    return {"level": level, "best_similarity": round(best, 2),
            "critical": critical, "medium": medium, "low": low}


def _local_legal_report(query: str, check: Dict) -> str:
    risk = check.get("risk", {})
    nice = check.get("nice", {})
    lines = [
        f"📋 تقرير المسؤولية القانونية — {query}",
        f"⚖️ مستوى الخطر: {risk.get('level', 'غير معروف')} | التشابه الأقصى: {risk.get('best_similarity', 0):.0%} | النتائج: {len(check.get('results', []))}",
    ]
    if nice.get("class2_match"):
        lines.append("🧪 المنتج يدخل في الفئة 2 (دهانات/مثبطات صدأ...) — يُنصح بفحص التركيبة الكيميائية قبل التسجيل.")
    if risk.get("critical"):
        lines.append("🔴 تعارضات حرجة: " + " | ".join(c.get("title", "")[:60] for c in risk["critical"][:2]))
    lvl = risk.get("level", "")
    if lvl in ("عالي جداً", "عالي"):
        lines.append("⚠️ التوصية: لا تتقدم للتسجيل قبل تعديل هندسي ≥ 30% وفق محرك التعديل الذكي.")
    elif lvl == "متوسط":
        lines.append("🟡 التوصية: المسار ممكن مع تعديلات طفيفة وتوثيق الفرق الهندسي.")
    else:
        lines.append("🟢 التوصية: لا تشابهات ظاهرة في المصادر العامة — مؤشر أولي يحتاج تأكيداً بالفحص الرسمي لدى INAPI.")
    lines.append("📌 هذا التقرير استرشادي ولا يغني عن استشارة محامي ملكية صناعية.")
    return "\n".join(lines)


def generate_legal_report(query: str, check: Dict) -> str:
    api_key = _load_env_key("OPENROUTER_API_KEY")
    if not api_key:
        return _local_legal_report(query, check)
    risk = check.get("risk", {})
    payload = {"query": query, "risk": risk.get("level"),
               "best_similarity": risk.get("best_similarity"),
               "critical": [c.get("title") for c in risk.get("critical", [])[:2]],
               "total_results": len(check.get("results", []))}
    try:
        r = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json",
                     "HTTP-Referer": "https://dz-retrofit.local", "X-Title": "DZ-RetroFit Legal Bridge"},
            json={"model": "qwen/qwen-2.5-coder-7b-instruct",
                  "messages": [
                      {"role": "system", "content": "أنت مساعد تحليل معلوماتي في مجال الملكية الصناعية الجزائرية. لست محامياً ولا موظفاً في INAPI ولا تمثلها. اكتب تقريراً استرشادياً موجزاً بالعربية الفصحى (6-9 أسطر): مستوى الخطر، أخطر تعارض، توصية عملية واضحة (متابعة/تعديل/إيقاف) مع تذكير بأن الفحص الرسمي لدى INAPI ومحامٍ معتمد هو المرجع. لا تخترع نتائج غير موجودة في البيانات ولا مواد قانونية."},
                      {"role": "user", "content": "البيانات: " + json.dumps(payload, ensure_ascii=False)}],
                  "temperature": 0.1, "max_tokens": 800},
            timeout=90)
        if r.status_code == 200:
            return r.json()["choices"][0]["message"]["content"].strip()
    except Exception:
        pass
    return _local_legal_report(query, check)


def auto_pre_search(title: str, description: str = "") -> Dict:
    """① الواجهة الرئيسية: فتح قنوات بث حي مع INAPI + WIPO + Google Patents + ويب."""
    desc_words = " ".join((description or "").split()[:12])
    q_ar = (title + " " + desc_words).strip()[:200]
    q_en = translate_for_search(title + " " + desc_words)

    results = []
    results += search_inapi_dz(q_ar)
    if q_en != q_ar:
        results += search_inapi_dz(q_en)
    results += search_google_patents(q_en)
    results += ddg_snippets(q_en)
    results += search_wipo(q_en)

    dedup, seen = [], set()
    for r in results:
        k = r["title"].lower()[:60]
        if k not in seen:
            seen.add(k)
            dedup.append(r)
    results = dedup[:15]

    risk = compute_risk(title, results)
    nice = _classify_nice(q_ar)
    check = {"results": results, "risk": risk, "nice": nice}
    report = generate_legal_report(q_ar, check)

    return {"success": True, "query": q_ar, "query_en": q_en,
            "results": results, "risk": risk, "nice": nice,
            "legal_report": report,
            "sources": sorted({r.get("source", "") for r in results}),
            "search_date": datetime.now().isoformat()[:19]}


# ═══════════════════════════════════════════════════════════════
# ② مؤشر الجدارة — Patent Merit Meter (محلي 100% — يعمل بدون إنترنت)
# ═══════════════════════════════════════════════════════════════

def merit_meter(title: str, description: str, check: Dict = None) -> Dict:
    desc = (description or "").strip()
    t = desc.lower()

    # 1) الجدة — 40 نقطة (مبنية على نتائج الفحص الفعلية)
    if check and check.get("results"):
        best_sim = check.get("risk", {}).get("best_similarity", 0.0)
        novelty = max(5, int(100 - best_sim * 100))
        if check.get("risk", {}).get("level") in ("عالي جداً", "عالي"):
            novelty = min(novelty, 40)
    else:
        novelty = 70  # لا فحص متاح — درجة محايدة
    novelty_pts = round(novelty * 0.40)

    # 2) الوضوح التقني — 25 نقطة
    s = 0
    if len(desc) >= 50: s += 8
    if len(desc) >= 200: s += 6
    if len(desc) >= 400: s += 3
    if re.search(r"\d", desc): s += 4
    if any(k in t for k in ["مادة", "خشب", "حديد", "معدن", "بلاستيك", "ألمنيوم"]): s += 2
    if any(k in t for k in ["مشكلة", "حل", "آلية", "يتم", "يعمل", "تعمل"]): s += 2
    clarity_pts = min(25, s)

    # 3) القابلية الصناعية — 20 نقطة
    s = 0
    if any(k in t for k in ["تصنيع", "صناعة", "إنتاج", "انتاج", "مصنع", "قابل للتطبيق"]): s += 8
    if any(k in t for k in ["آلة", "جهاز", "أداة", "قالب", "هيكل", "نظام", "محرك", "مضخة"]): s += 6
    if re.search(r"\d", desc): s += 3
    if any(k in t for k in ["اقتصادي", "رخيص", "فعال", "كفاءة", "موفر"]): s += 3
    industrial_pts = min(20, s)

    # 4) اكتمال الملف — 15 نقطة
    s = 0
    if (title or "").strip(): s += 5
    if len(desc) >= 100: s += 5
    if len(desc) >= 300: s += 5
    doc_pts = min(15, s)

    total = novelty_pts + clarity_pts + industrial_pts + doc_pts
    grade = ("ممتاز 🌟" if total >= 80 else "جيد جداً ✅" if total >= 65
             else "جيد 👍" if total >= 50 else "مقبول ⚠️" if total >= 35 else "ضعيف — يحتاج تطويراً ❌")

    reco = []
    if novelty_pts < 25: reco.append("رفع نسبة الجدة بتعديل هندسي ≥ 30% (استعمل محرك التعديل الذكي)")
    if clarity_pts < 15: reco.append("إضافة مقاسات، مواد، وشرح آلية العمل بالأرقام")
    if industrial_pts < 10: reco.append("توضيح كيفية التصنيع والإنتاج الكمي")
    if not reco: reco.append("الملف مكتمل شكلاً — الخطوة التالية: فحص رسمي لدى INAPI ثم مراجعة محامي ملكية صناعية")

    return {"total": total, "grade": grade,
            "breakdown": {"الجدة (40%)": novelty_pts, "الوضوح التقني (25%)": clarity_pts,
                          "القابلية الصناعية (20%)": industrial_pts, "اكتمال الملف (15%)": doc_pts},
            "recommendations": reco}


# ═══════════════════════════════════════════════════════════════
# ③ مستشار الصياغة القانونية — Autonomous Patent Drafter
# ═══════════════════════════════════════════════════════════════

_DRAFTER_SYSTEM = """أنت مساعد صياغة تقنية متخصص في صياغة وثائق براءات الاختراع، تعمل داخل منصة DZ-RetroFit.
لست موظفاً في INAPI ولا تمثلها ولا تملك أي صفة رسمية، ومخرجاتك **مسودة استرشادية** تُراجع من محامٍ معتمد.
حوّل وصف المخترع العامي إلى مسودة بلغة عربية فصحى إدارية صارمة.
أخرج JSON خام فقط (بدون markdown) بالمفاتيح التالية:
{"title": "...", "field": "...", "background": "...", "summary": "...", "details": "...",
 "advantages": "...", "claims": ["...", "...", "..."], "drawings": "..."}
الادعاءات: 3-5 ادعاءات دقيقة ومستقلة. لا تخترع أرقاماً غير موجودة في الوصف ولا مواد قانونية."""

_DRAFTER_FALLBACK = {
    "field": "حسب طبيعة الابتكار المقدم (يُستكمل عند المراجعة القانونية)",
    "background": "يعاني المستخدمون من المشكلة الموصوفة في طلب الابتكار، ولم تتوفر حلول فعالة من حيث الكلفة والأداء في السوق المحلي والدولي.",
    "advantages": "ابتكار عملي قابل للتصنيع الصناعي، منخفض الكلفة، سهل التسويق، ويحقق كفاءة أعلى من الحلول الموجودة.",
    "drawings": "الشكل 1: منظور عام للابتكار. الشكل 2: مقطع جانبي يوضح التركيب الداخلي. الشكل 3: تفاصيل عناصر الربط الأساسية.",
}


def draft_patent_document(inventor_name: str, title: str, description: str,
                          merit: Dict = None, check: Dict = None) -> Dict:
    """يُنتج أقسام المستند الرسمي — AI إن توفر المفتاح، وقالب صياغة رسمي وإلا."""
    desc = (description or "").strip()
    api_key = _load_env_key("OPENROUTER_API_KEY")
    sections = None
    if api_key and len(desc) >= 20:
        try:
            r = requests.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json",
                         "HTTP-Referer": "https://dz-retrofit.local", "X-Title": "DZ-RetroFit Drafter"},
                json={"model": "openai/gpt-4o-mini",
                      "messages": [{"role": "system", "content": _DRAFTER_SYSTEM},
                                   {"role": "user", "content": f"اسم المخترع: {inventor_name}\nالعنوان المقترح: {title}\nالوصف: {desc}"}],
                      "temperature": 0.2, "max_tokens": 2000},
                timeout=120)
            if r.status_code == 200:
                raw = r.json()["choices"][0]["message"]["content"]
                m = re.search(r"\{.*\}", raw, re.DOTALL)
                if m:
                    sections = json.loads(m.group(0))
        except Exception:
            sections = None

    if not sections:
        fb = dict(_DRAFTER_FALLBACK)
        fb["title"] = title or "ابتكار صناعي جديد"
        fb["summary"] = (desc[:350] + "...") if len(desc) > 350 else desc
        fb["details"] = desc if desc else "يُستكمل الوصف المفصل عند المراجعة الهندسية."
        fb["claims"] = [
            f"جهاز/منتج يتضمن التكوين الموصوف في الوصف المقدم من المخترع بعنوان: {title}.",
            "التكوين حسب الادعاء 1، حيث تُبنى العناصر الأساسية من مواد مناسبة للاستعمال الصناعي.",
            "طريقة تصنيع وتشغيل التكوين حسب الادعاء 1 وفق الخطوات الموصوفة في الوصف التفصيلي.",
            "المنتج الناتج عن التكوين حسب أي من الادعايات السابقة.",
        ]
        sections = fb
        sections["_fallback"] = True

    sections.setdefault("title", title or "ابتكار صناعي جديد")
    sections.setdefault("claims", [])
    return {"success": True, "sections": sections, "ai_used": not sections.get("_fallback", False)}


def build_patent_html(inventor_name: str, contact: str, sections: Dict,
                      merit: Dict = None, check: Dict = None) -> str:
    """يحوّل الأقسام إلى مستند HTML رسمي (RTL) جاهز للطباعة / الحفظ PDF."""
    def esc(x):
        return str(x or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    claims_html = "".join(f"<li>{esc(c)}</li>" for c in (sections.get("claims") or []))
    merit_box = ""
    if merit:
        rows = "".join(f"<tr><td>{esc(k)}</td><td>{v} / {k.split('(')[1].replace(')','')}</td></tr>"
                       for k, v in merit.get("breakdown", {}).items())
        merit_box = f"""<div class="box"><h3>📊 مؤشر الجدارة: {merit.get('total')}/100 — {esc(merit.get('grade',''))}</h3>
        <table>{rows}</table></div>"""
    risk_box = ""
    if check:
        lvl = check.get("risk", {}).get("level", "غير معروف")
        risk_box = f"""<div class="box"><h3>🔍 نتيجة الفحص التلقائي للأسبقية</h3>
        <p><b>مستوى الخطر:</b> {esc(lvl)} | <b>أقصى تشابه:</b> {check.get('risk',{}).get('best_similarity',0):.0%}
        | <b>المصادر:</b> {esc('، '.join(check.get('sources', [])))}</p></div>"""

    return f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head><meta charset="utf-8"><title>طلب براءة اختراع — {esc(sections.get('title'))}</title>
<style>
body{{font-family:'Traditional Arabic','Simplified Arabic',Arial,sans-serif;max-width:850px;margin:24px auto;
padding:0 20px;color:#111;line-height:1.9;background:#fff}}
h1{{text-align:center;color:#7a5c00;border-bottom:3px double #7a5c00;padding-bottom:10px}}
h2{{color:#7a5c00;border-right:4px solid #7a5c00;padding-right:10px;margin-top:26px}}
.box{{background:#fbf7ea;border:1px solid #d9c26b;border-radius:8px;padding:12px 16px;margin:14px 0}}
table{{border-collapse:collapse;width:100%}}td{{border:1px solid #ccc;padding:6px 10px}}
.meta{{text-align:center;color:#555;font-size:0.95em}}
.print-btn{{position:fixed;top:14px;left:14px;background:#7a5c00;color:#fff;border:none;
padding:10px 18px;border-radius:8px;cursor:pointer;font-size:1em}}
@media print{{.print-btn{{display:none}}}}
</style></head>
<body>
<button class="print-btn" onclick="window.print()">🖨️ طباعة / حفظ PDF</button>
<h1>مسودة براءة اختراع<br>وفق أحكام الملكية الصناعية الجزائرية</h1>
<p class="meta">مسودة استرشادية أُعدّت آلياً عبر منصة DZ-RetroFit — <b>غير صادرة عن INAPI ولا معتمدة منه</b></p>
<div class="box"><b>اسم المخترع:</b> {esc(inventor_name)}<br><b>وسيلة الاتصال:</b> {esc(contact)}<br>
<b>تاريخ الإعداد:</b> {datetime.now().strftime('%Y-%m-%d')}</div>
{merit_box}{risk_box}
<h2>1) عنوان الاختراع</h2><p>{esc(sections.get('title'))}</p>
<h2>2) مجال الاختراع التقني</h2><p>{esc(sections.get('field'))}</p>
<h2>3) خلفية التقنية والمشكلة</h2><p>{esc(sections.get('background'))}</p>
<h2>4) ملخص الاختراع</h2><p>{esc(sections.get('summary'))}</p>
<h2>5) الوصف التفصيلي للتنفيذ</h2><p>{esc(sections.get('details'))}</p>
<h2>6) المزايا التقنية</h2><p>{esc(sections.get('advantages'))}</p>
<h2>7) الادعاءات</h2><ol>{claims_html}</ol>
<h2>8) وصف الرسومات</h2><p>{esc(sections.get('drawings'))}</p>
<div class="box"><b>إقرار:</b> أقرّ المخترع بأن المعلومات الواردة صحيحة، وأنه لم يسبق التقدم بطلب
مماثل لدى أي هيئة أخرى، وأنه يتحمل المسؤولية الكاملة عن صحة البيانات.</div>
<p style="margin-top:40px">توقيع المخترع: ______________________ التاريخ: ____/____/______</p>
<hr><p class="meta">وثيقة استرشادية مُعدّة آلياً — غير صادرة عن المعهد الوطني الجزائري للملكية الصناعية (INAPI) ولا معتمدة منه، وتخضع للمراجعة القانونية النهائية قبل أي إيداع رسمي.<br>
DZ-RetroFit — حاضنة أعمال جامعة الجلفة (القرار 1275)</p>
</body></html>"""


def get_engine_report() -> Dict:
    try:
        from bs4 import BeautifulSoup  # noqa
        has_bs4 = True
    except ImportError:
        has_bs4 = False
    return {"openrouter": bool(_load_env_key("OPENROUTER_API_KEY")),
            "beautifulsoup4": has_bs4, "version": "v25.6"}
