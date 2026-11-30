# -*- coding: utf-8 -*-
# prompt_library_dz.py — DZ-RetroFit v25.20 — مكتبة البرومتات الجاهزة (داخل DZ-Image Studio)
# ══════════════════════════════════════════════════════════════════════
# ★ المشكلة كانت: برومتات احترافية كثيرة (JSON بصيغ مختلفة) لكنها ملفات خارجية غير مربوطة بالمنصة،
#   وطولها وتعليماتها لا تناسب محركات FLUX التي تعمل أفضل بوصف قصير (30–80 كلمة).
# ★ الحل: هذه الوحدة تقرأ كل ما في مجلد Pro_Prompts_Library (json / txt / md) بأي صيغة مفاتيح،
#   تصنّف كل برومت ضمن أقسام المنصة الموجودة أصلاً (عمارة، تصميم داخلي، تسويق، هوية، صناعة…)،
#   وتحتفظ بنسختين: «كاملة» (للصقها في Gemini/ChatGPT) و«مختصرة للمحرك» (تُملأ تلقائياً في الاستوديو).
# ★ لا تستورد Streamlit (قابلة للاختبار خارج التطبيق) ولا تحتاج شبكة ولا مفاتيح.
# ★ لإضافة برومت جديد: ضع ملف .json أو .txt أو .md في المجلد فقط — يظهر تلقائياً.
# Created for: Karami — Djelfa Business Incubator (Decision 1275)
# ══════════════════════════════════════════════════════════════════════

import os
import re
import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple

try:  # نفس أسماء الأقسام المستعملة في قوالب الاستوديو
    import image_templates_dz as _tpl
    CAT_ARCH, CAT_INTERIOR = _tpl.CAT_ARCH, _tpl.CAT_INTERIOR
    CAT_MARKETING, CAT_BRAND = _tpl.CAT_MARKETING, _tpl.CAT_BRAND
    CAT_EDU, CAT_INDUSTRY = _tpl.CAT_EDU, _tpl.CAT_INDUSTRY
except Exception:  # pragma: no cover
    _tpl = None
    CAT_ARCH, CAT_INTERIOR = "🏗️ عمارة وبناء", "🏠 تصميم داخلي"
    CAT_MARKETING, CAT_BRAND = "📣 تسويق وإعلان", "🏷️ هوية وشعار"
    CAT_EDU, CAT_INDUSTRY = "🎓 أكاديمي وعروض", "🏭 صناعة ومنتجات"

LIB_DIR = Path(__file__).resolve().parent / "Pro_Prompts_Library"
EXTS = (".json", ".txt", ".md")
SHORT_WORDS = 70                      # الحد المناسب لمحركات FLUX
_ASPECTS = ["1:1", "4:5", "9:16", "16:9", "4:3", "3:2", "2:3", "3:1"]

_CACHE: Dict = {"sig": None, "items": [], "skipped": []}


# ══════════════════════════════════════════════════════════════════════
# 1) قراءة الملفات (متساهلة: JSON سليم / مكسور / نص حر)
# ══════════════════════════════════════════════════════════════════════
def _read(path: Path) -> str:
    for enc in ("utf-8-sig", "utf-8", "cp1256"):
        try:
            return path.read_text(encoding=enc)
        except Exception:
            continue
    return path.read_text(encoding="utf-8", errors="replace")


def _parse_json_lenient(raw: str):
    """يعيد dict/list أو None. يصلح الشرطة المائلة غير الصالحة وينجو من JSON المقتطع."""
    s = raw.strip()
    if not s or s[0] not in "{[":
        return None
    for attempt in (s, re.sub(r'\\(?!["\\/bfnrtu])', r"\\\\", s)):
        try:
            return json.loads(attempt, strict=False)
        except Exception:
            continue
    return None


def _first_str(d: dict, names: Tuple[str, ...]) -> str:
    low = {str(k).lower(): v for k, v in d.items()}
    for n in names:
        v = low.get(n.lower())
        if isinstance(v, str) and v.strip():
            return v.strip()
    return ""


def _flat_strings(o, out: List[str]) -> None:
    if isinstance(o, dict):
        for v in o.values():
            _flat_strings(v, out)
    elif isinstance(o, list):
        for v in o:
            _flat_strings(v, out)
    elif isinstance(o, str) and len(o.strip()) > 3:
        out.append(o.strip())


def _humanize(stem: str) -> str:
    s = re.sub(r"^\d+[_\-\s]*", "", stem)
    return re.sub(r"[_\-]+", " ", s).strip().title() or stem


# ══════════════════════════════════════════════════════════════════════
# 2) التصنيف داخل أقسام المنصة الموجودة (بلا أقسام جديدة)
# ══════════════════════════════════════════════════════════════════════
_CAT_RULES: List[Tuple[str, Tuple[str, ...]]] = [
    (CAT_MARKETING, ("poster", "greeting", "ramadan", "macro", "photography & macro", "ملصق", "تهنئة")),
    (CAT_BRAND, ("logo", "neon", "calligraphy", "embroidery", "identity", "شعار", "خط عربي")),
    (CAT_INTERIOR, ("interior", "living room", "bohemian", "داخلي", "غرفة")),
    (CAT_INDUSTRY, ("mechanical", "machine", "spare part", "gear", "industrial", "product design",
                    "soap", "food", "packaging", "ميكانيك", "قطعة غيار", "صابون")),
]


def _guess_cat(blob: str) -> str:
    b = blob.lower()
    for cat, words in _CAT_RULES:
        if any(w in b for w in words):
            return cat
    return CAT_ARCH


def _aspect_from(text: str) -> str:
    m = re.search(r"(\d{1,2})\s*:\s*(\d{1,2})", text or "")
    if not m:
        return ""
    cand = f"{int(m.group(1))}:{int(m.group(2))}"
    return cand if cand in _ASPECTS else ""


_NEEDS_IMG_RE = re.compile(
    r"image[\s\-]*to[\s\-]*image|reference image|attached|uploaded|الصور? المرفق|الصورة المرجعية|"
    r"الصور المرجعية|المرفقة|مرفق|ControlNet|style transfer", re.IGNORECASE)


# ══════════════════════════════════════════════════════════════════════
# 3) التلخيص للمحرك (FLUX يحب وصفاً قصيراً مرتباً، لا تعليمات وقواعد)
# ══════════════════════════════════════════════════════════════════════
_DROP_START = re.compile(
    r"^\W*(you are|your task|role\b|task\b|rules?\b|do not|don't|never|strictly|strict\b|ensure|make sure|"
    r"output|preserve|the output|must|no\b|absolutely|important|note\b|critical|forbidden|"
    r"this is (not|a strict)|أنت|مهمتك|يمنع|ممنوع|لا تقم|لا تغير|تأكد|قواعد)", re.IGNORECASE)
_TITLE_LINE_RE = re.compile(r"\bprompt\s*(\(|$)", re.IGNORECASE)
_VAR_RE = re.compile(r"\{\{\s*([^}]+?)\s*\}\}")


def _words(t: str) -> List[str]:
    return [w for w in re.split(r"\s+", t.strip()) if w]


def condense(text: str, max_words: int = SHORT_WORDS) -> str:
    """نسخة مختصرة (≤ max_words) تحتفظ بالوصف المرئي وتحذف التعليمات والعناوين والقواعد."""
    t = _VAR_RE.sub(lambda m: m.group(1).replace("_", " "), str(text or ""))
    t = re.sub(r"[#*`>]+", " ", t)
    if len(_words(t)) <= max_words:
        return re.sub(r"\s+", " ", t).strip()
    parts = re.split(r"(?<=[.!?؟])\s+|\n+", t)
    kept: List[str] = []
    for p in parts:
        p = p.strip(" -—•:\t")
        if len(p) < 12:
            continue
        letters = [c for c in p if c.isalpha() and c.isascii()]
        if letters and sum(c.isupper() for c in letters) / len(letters) > 0.6:
            continue                      # عناوين بأحرف كبيرة (STRICT GEOMETRY LOCK …)
        if p.startswith(("═", "╔", "║", "╚", "NODE", "/*", "//")):
            continue
        if _DROP_START.match(p) or _TITLE_LINE_RE.search(p):
            continue
        kept.append(p)
    out = " ".join(kept) if kept else re.sub(r"\s+", " ", t)
    ws = _words(out)
    return " ".join(ws[:max_words]).strip(" ,.;")


# ══════════════════════════════════════════════════════════════════════
# 4) بناء عنصر من ملف
# ══════════════════════════════════════════════════════════════════════
def _item_from_file(path: Path) -> Tuple[Optional[Dict], str]:
    """يعيد (عنصر، سبب_التجاهل). السبب فارغ عند النجاح."""
    stem = path.stem
    raw = _read(path)
    if not raw.strip():
        return None, "ملف فارغ"
    data = _parse_json_lenient(raw) if path.suffix.lower() == ".json" else None
    title, prompt, negative, category, aspect_src = "", "", "", "", ""
    tags: List[str] = []

    if isinstance(data, dict):
        title = _first_str(data, ("title", "engine_name", "name")) or _humanize(stem)
        category = _first_str(data, ("category",))
        if "negative prompt" in category.lower():
            return None, "قانون برومت سلبي (ليس برومت توليد)"
        prompt = _first_str(data, ("prompt_text", "prompt", "content"))
        neg = data.get("NEGATIVE_PROMPT", data.get("negative_prompt", ""))
        negative = ", ".join(map(str, neg)) if isinstance(neg, list) else str(neg or "")
        t = data.get("tags") or data.get("TAGS") or []
        tags = [str(x) for x in t] if isinstance(t, list) else []
        style = data.get("style") if isinstance(data.get("style"), dict) else {}
        if "maxscript" in json.dumps(style, ensure_ascii=False).lower() or prompt.lstrip().startswith("/*"):
            return None, "كود 3ds Max (ليس برومت صورة)"
        aspect_src = _first_str(data, ("aspect_ratio",)) or str(style.get("aspect_ratio", "")) \
            or json.dumps(data.get("OUTPUT_SPECIFICATIONS", data.get("CANVAS_ORIENTATION", "")), ensure_ascii=False)
        if not prompt:  # صيغة «المحرك»: CORE_DIRECTIVE + FINAL_COMMAND + حقول الوصف
            parts: List[str] = []
            for k in ("CORE_DIRECTIVE", "FINAL_COMMAND"):
                v = _first_str(data, (k,))
                if v:
                    parts.append(v)
            for k in ("LIGHTING_AND_EFFECTS", "LIGHTING_AND_MATERIAL", "STYLE_ENGINE", "LAYOUT_SPECIFICATIONS"):
                _flat_strings(data.get(k), parts)
            prompt = ". ".join(x.rstrip(". ") for x in parts)
        if not prompt:
            tmp: List[str] = []
            _flat_strings(data, tmp)
            prompt = ". ".join(tmp)
    elif data is not None:  # قائمة JSON
        tmp = []
        _flat_strings(data, tmp)
        prompt, title = ". ".join(tmp), _humanize(stem)
    else:  # نص حر (txt / md / JSON تالف تماماً)
        prompt = raw.strip()
        title = _humanize(stem)
        first = next((ln.strip(" #*") for ln in raw.splitlines() if ln.strip()), "")
        if path.suffix.lower() == ".md" and first and not first.startswith(("═", "╔")) and len(first) < 90:
            title = first

    prompt = prompt.strip()
    if len(prompt) < 20:
        return None, "لا يوجد نص برومت"

    cat = _guess_cat(" ".join([title, category, " ".join(tags), stem.replace("_", " ")]))
    if stem.lower().endswith("urban_master_planning_gulf") or "master planning" in (title + stem).lower():
        cat = CAT_ARCH
    aspect = _aspect_from(aspect_src) or _aspect_from(prompt[:600])
    needs_image = bool(_NEEDS_IMG_RE.search(prompt[:1500]))
    long_only = len(_words(prompt)) > 450 and needs_image   # تعليمات مخططات طويلة: للصق في Gemini/ChatGPT فقط
    item = {
        "key": stem.lower(),
        "title": title,
        "cat": cat,
        "aspect": aspect,
        "prompt": prompt,
        "short": "" if long_only else condense(prompt),
        "long_only": long_only,
        "negative": negative.strip(),
        "tags": tags,
        "needs_image": needs_image,
        "has_vars": bool(_VAR_RE.search(prompt)),
        "words": len(_words(prompt)),
        "file": path.name,
    }
    return item, ""


# ══════════════════════════════════════════════════════════════════════
# 5) الواجهة العامة
# ══════════════════════════════════════════════════════════════════════
def _signature(d: Path) -> Tuple:
    try:
        return tuple(sorted((p.name, p.stat().st_mtime_ns) for p in d.iterdir() if p.suffix.lower() in EXTS))
    except Exception:
        return ()


def load_library(force: bool = False, lib_dir: Optional[Path] = None) -> List[Dict]:
    """يقرأ المجلد (مع كاش يتجدد عند تغيّر الملفات). لا يرمي استثناءً أبداً."""
    d = Path(lib_dir) if lib_dir else LIB_DIR
    sig = (str(d), _signature(d))
    if not force and _CACHE["sig"] == sig:
        return _CACHE["items"]
    items: List[Dict] = []
    skipped: List[Tuple[str, str]] = []
    if d.is_dir():
        for p in sorted(d.iterdir(), key=lambda x: x.name.lower()):
            if p.suffix.lower() not in EXTS or p.name.startswith((".", "~")):
                continue
            try:
                it, why = _item_from_file(p)
            except Exception as e:  # ملف واحد تالف لا يُسقط المكتبة
                it, why = None, f"خطأ قراءة: {str(e)[:60]}"
            if it:
                items.append(it)
            else:
                skipped.append((p.name, why))
    _CACHE.update({"sig": sig, "items": items, "skipped": skipped})
    return items


def skipped() -> List[Tuple[str, str]]:
    return list(_CACHE.get("skipped") or [])


def categories(items: Optional[List[Dict]] = None) -> List[str]:
    out: List[str] = []
    for it in (items if items is not None else load_library()):
        if it["cat"] not in out:
            out.append(it["cat"])
    return out


def items_in(cat: str = "") -> List[Dict]:
    return [it for it in load_library() if not cat or it["cat"] == cat]


def get(key: str) -> Optional[Dict]:
    for it in load_library():
        if it["key"] == key:
            return it
    return None
