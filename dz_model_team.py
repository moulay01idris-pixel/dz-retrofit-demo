# -*- coding: utf-8 -*-
# dz_model_team.py — DZ-RetroFit v25.14 — «فريق النماذج»
# ★ الهدف: كل مهمة تُوجَّه تلقائياً إلى النموذج الأنسب لها:
#     نص ← نموذج نصّي · تحليل صورة ← نموذج رؤية · توليد صورة ← محرّك صور
#     كود ← نموذج برمجي · سياق طويل ← نموذج Pro · مهام كثيرة ← الموديل المحلي
# ★ يجمع كل المزوّدين في مكان واحد: Google Gemini · OpenRouter · TokenRouter · Bytez
#     + «محلي» (Ollama / OmniRoute / جهاز الصديق) عبر llm_hub_dz.py
# ★ يُرجع دائماً: من أنجز المهمة + قائمة المحاولات الفاشلة + سبب الاختيار
# ★ لا يطبع أي مفتاح — أبداً.
# ملاحظة: منطق خالص (بلا Streamlit) ⇒ قابل للاختبار من سطر الأوامر.
import os
import re
import json
import time
import base64
from typing import Dict, List, Optional, Tuple

try:
    import llm_hub_dz as hub
except Exception:
    hub = None

try:
    import image_engines_dz as img_engines
except Exception:
    img_engines = None


# ═══════════════════════════════════════════════════════════════
#  أنواع المهام — كل نوع له قدرة مطلوبة + نماذج مفضّلة
# ═══════════════════════════════════════════════════════════════
TASKS: Dict[str, Dict] = {
    "text": {
        "label": "💬 نص / شرح",
        "need": "text",
        "prefer": ["gemini-3-flash", "gemini-3.1-flash-lite", "gpt-oss", "gemma"],
        "desc": "دردشة، شرح، ترجمة، تلخيص.",
    },
    "code": {
        "label": "💻 برمجة",
        "need": "code",
        "prefer": ["coder", "qwen", "code", "gemini-3.5-flash", "gpt-oss"],
        "desc": "كتابة أو تصحيح كود.",
    },
    "vision": {
        "label": "👁 تحليل صورة",
        "need": "vision",
        "prefer": ["gemini-3-pro-image", "gemini-3-flash", "gpt-4o", "gemini"],
        "desc": "قراءة صورة (واجهة، بناء، مخطط) واستخراج المعطيات.",
    },
    "image_gen": {
        "label": "🎨 توليد صورة",
        "need": "image_gen",
        "prefer": ["gemini-3-pro-image", "nano-banana"],
        "desc": "إنتاج صورة من وصف نصّي (محرك صور مجاني).",
    },
    "long": {
        "label": "📚 سياق طويل",
        "need": "long",
        "prefer": ["pro", "ultra", "max", "gemini-3.1-pro"],
        "desc": "تحليل مستند طويل أو تقرير مفصّل.",
    },
    "bulk": {
        "label": "⚙️ مهام كثيرة ورخيصة",
        "need": "text",
        "prefer": [],
        "desc": "مهام متكرّرة (فرز، توليد، تحقق) ⇒ الموديل المحلي أولاً.",
    },
}

# كلمات تُرجع نوع المهمة تلقائياً من نص المستخدم
_KEYWORDS: Dict[str, List[str]] = {
    "image_gen": ["ولّد صورة", "ولد صورة", "انشئ صورة", "أنشئ صورة", "اعمل صورة",
                  "ارسم", "أرسم", "تصميم صورة", "generate image", "create an image",
                  "draw a", "make a picture"],
    "vision": ["حلّل صورة", "حلل صورة", "تحليل صورة", "صورة البناء", "صورة الموقع",
               "صورة الواجهة", "قارن بين صور", "رؤية", "vision", "analyze this image",
               "read the image", "شوف الصورة", "شنو في الصورة"],
    "code": ["كود", "برمج", "دالة", "وظيفة", "script", "python", "javascript",
             "html", "css", "خطأ في الكود", "debug", "script"],
    "long": ["تقرير", "مستند", "ملف كامل", "كتاب", "بحث مفصّل", "summary", "report",
             "مراجعة شاملة", "تحليل مستند"],
}

_STATE_KEY = "team"


# ═══════════════════════════════════════════════════════════════
#  إحصاء بسيط: كم مهمة أنجزها كل نموذج (يُحفظ في llm_status.json)
# ═══════════════════════════════════════════════════════════════
def _load_stats() -> Dict:
    try:
        st = hub._load_state() if hub else {}
        stats = st.get(_STATE_KEY, {})
        return stats if isinstance(stats, dict) else {}
    except Exception:
        return {}


def _save_stats(stats: Dict) -> None:
    try:
        if not hub:
            return
        st = hub._load_state()
        st[_STATE_KEY] = stats
        hub._save_state(st)
    except Exception:
        pass


def record(provider: str, model: str, ok: bool) -> None:
    """تسجيل نجاح/فشل نموذج في الإحصاء."""
    if not hub:
        return
    stats = _load_stats()
    key = f"{provider}|{model}"
    row = stats.get(key) or {"ok": 0, "fail": 0, "last": 0}
    row["ok" if ok else "fail"] = int(row.get("ok" if ok else "fail", 0)) + 1
    row["last"] = time.time()
    stats[key] = row
    _save_stats(stats)


def stats_for(provider: str, model: str) -> Dict:
    return _load_stats().get(f"{provider}|{model}", {"ok": 0, "fail": 0, "last": 0})


# ═══════════════════════════════════════════════════════════════
#  تصنيف المهمة + اختيار الفريق
# ═══════════════════════════════════════════════════════════════
def classify_task(text: str) -> str:
    """يخمّن نوع المهمة من نص المستخدم (عربي/إنجليزي)."""
    t = str(text or "").lower()
    if not t.strip():
        return "text"
    for task, words in _KEYWORDS.items():
        for w in words:
            if w.lower() in t:
                return task
    return "text"


def task_label(task: str) -> str:
    return TASKS.get(task, TASKS["text"])["label"]


def candidates(task: str = "text") -> List[Dict]:
    """كل النماذج الجاهزة التي تملك القدرة المطلوبة."""
    if not hub:
        return []
    need = TASKS.get(task, TASKS["text"])["need"]
    vision = need == "vision"
    out: List[Dict] = []
    for p in hub.ORDER:
        if not hub.provider_ready(p):
            continue
        mods = list(hub.models_for(p, vision))
        if not mods and vision:
            mods = list(hub.models_for(p, False))
        for m in mods:
            caps = hub.caps_for(p, m)
            if need not in caps:
                continue
            out.append({"provider": p, "model": m, "caps": caps,
                        "state": hub.get_status(p, m),
                        "label": hub.PROVIDERS[p]["label"]})
    return out


def plan(task: str = "text", provider: Optional[str] = None,
         model: Optional[str] = None, limit: int = 8) -> List[Dict]:
    """ترتيب الفريق: الاختيار اليدوي أولاً ⇒ المفضّل للنوع ⇒ الناجح سابقاً ⇒ المحلي للمهام الكثيرة."""
    items = candidates(task)
    prefer = TASKS.get(task, TASKS["text"]).get("prefer", [])

    def score(it: Dict) -> float:
        s = 0.0
        low = str(it["model"]).lower()
        for i, hint in enumerate(prefer):
            if hint.lower() in low:
                s += 120 - i * 4
        if it["state"] == "good":
            s += 40
        if it["state"] == "limited":
            s -= 300
        if it["state"] == "bad":
            s -= 900
        if "free" in it["caps"]:
            s += 18
        if it["provider"] == "local":
            s += 45 if task == "bulk" else 12
        if provider and it["provider"] == provider:
            s += 500
        if model and it["model"] == model:
            s += 300
        return -s

    items.sort(key=score)
    items = [i for i in items if i["state"] != "bad"] or items
    return items[:limit]


def explain(task: str, provider: Optional[str] = None, model: Optional[str] = None) -> str:
    """شرح نصّي: لماذا اختار الفريق هذا النموذج."""
    chain = plan(task, provider, model)
    if not chain:
        return "لا يوجد نموذج جاهز لهذه المهمة (تحقّق من .env)."
    top = chain[0]
    caps = " · ".join(hub.CAPABILITIES.get(c, c) for c in top["caps"]) if hub else ""
    return (f"المهمة «{task_label(task)}» ⇒ {top['label']} · {top['model']} "
            f"(القدرات: {caps}) — البدلاء: {len(chain) - 1}")


# ═══════════════════════════════════════════════════════════════
#  التنفيذ
# ═══════════════════════════════════════════════════════════════
def _call_vision(provider: str, model: str, system: str, user_text: str,
                 image_bytes: bytes, mime: str = "image/jpeg") -> str:
    """استدعاء نموذج رؤية (OpenAI-compatible) بصورة مضمّنة."""
    b64 = base64.b64encode(image_bytes).decode("utf-8")
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": [
            {"type": "text", "text": user_text},
            {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
        ]},
    ]
    return hub._call(provider, model, messages, 0.0, 8192)


def run(task: str = "text", messages: Optional[List[Dict]] = None, prompt: str = "",
        image_bytes: Optional[bytes] = None, mime: str = "image/jpeg",
        system: str = "أنت مساعد مهندس معماري في مشروع DZ-RetroFit. أجب بالعربية وباختصار.",
        provider: Optional[str] = None, model: Optional[str] = None,
        temperature: float = 0.3, max_tokens: Optional[int] = None,
        width: int = 1024, height: int = 1024) -> Dict:
    """ينفّذ المهمة عبر الفريق. يعيد قاموساً كاملاً (نص + من أنجزها + المحاولات)."""
    t0 = time.time()
    task = task if task in TASKS else "text"
    out: Dict = {"ok": False, "task": task, "task_label": task_label(task), "text": "",
                 "source": "", "provider": "", "model": "", "attempts": [],
                 "error": "", "image_url": "", "elapsed": 0.0}
    if not hub:
        out["error"] = "ملف llm_hub_dz.py غير متاح"
        return out

    # ── توليد صورة ⇒ محرّكات الصور (المجانية أولاً) ──
    if task == "image_gen":
        if img_engines is None:
            out["error"] = "محرك الصور (image_engines_dz.py) غير متاح"
            out["elapsed"] = round(time.time() - t0, 2)
            return out
        text_prompt = prompt or ""
        if not text_prompt and messages:
            last = messages[-1].get("content", "")
            text_prompt = last if isinstance(last, str) else ""
        res = img_engines.generate_image_unified(text_prompt, width=width, height=height)
        out["elapsed"] = round(time.time() - t0, 2)
        if res.get("success"):
            out["ok"] = True
            out["image_url"] = res.get("image_url", "")
            out["provider"] = "images"
            out["model"] = res.get("engine", "")
            out["source"] = "🎨 محرّك الصور · " + str(res.get("engine_label", res.get("engine", "")))
            out["text"] = res.get("notice", "") or "تم توليد الصورة ✅"
        else:
            out["error"] = res.get("error", "فشل توليد الصورة")
        return out

    # ── تحليل صورة ⇒ نموذج رؤية ──
    if task == "vision":
        if not image_bytes:
            out["error"] = "لا توجد صورة للتحليل"
            return out

    chain = plan(task, provider, model)
    if not chain:
        out["error"] = "لا يوجد نموذج جاهز لهذه المهمة (تحقّق من ملف .env)"
        out["elapsed"] = round(time.time() - t0, 2)
        return out

    msgs = messages or [{"role": "user", "content": prompt or ""}]
    for item in chain:
        p, m = item["provider"], item["model"]
        try:
            if task == "vision":
                text = _call_vision(p, m, system, prompt or "حلّل هذه الصورة بالتفصيل.", image_bytes, mime)
            else:
                text = hub._call(p, m, msgs, temperature, max_tokens)
            hub._mark(p, m, True)
            record(p, m, True)
            out.update(ok=True, text=text, provider=p, model=m,
                       source=f"{item['label']} · {m}")
            break
        except Exception as e:                       # noqa: BLE001 — نريد سبب كل فشل
            err = str(e)
            try:
                hub._mark(p, m, False, e if isinstance(e, hub.LLMError) else None)
            except Exception:
                pass
            record(p, m, False)
            out["attempts"].append(f"❌ {item['label']} · {m}: {err[:160]}")
    if not out["ok"]:
        out["error"] = "فشلت كل المحاولات:\n" + "\n".join(out["attempts"])
    out["elapsed"] = round(time.time() - t0, 2)
    return out


# ═══════════════════════════════════════════════════════════════
#  حالة الفريق (للعرض في لوحة «🏢 فريق النماذج»)
# ═══════════════════════════════════════════════════════════════
def provider_rows() -> List[Dict]:
    """صف لكل مزوّد: جاهز؟ أين عنوانه؟ كم نموذجاً؟"""
    rows: List[Dict] = []
    if not hub:
        return rows
    for p in hub.ORDER:
        cfg = hub.PROVIDERS[p]
        ready = hub.provider_ready(p)
        mods = list(dict.fromkeys(list(hub.models_for(p, False)) + list(hub.models_for(p, True))))
        if ready:
            detail = "جاهز ✅"
        elif cfg.get("needs_url"):
            detail = "العنوان غير محدّد ✖ (LOCAL_LLM_URL)"
        else:
            detail = "المفتاح غير موجود ✖"
        rows.append({"provider": p, "label": cfg["label"], "ready": ready,
                     "detail": detail, "url": hub.provider_url(p), "count": len(mods),
                     "models": mods})
    return rows


def model_rows() -> List[Dict]:
    """صف لكل نموذج: المزوّد، النموذج، القدرات، الحالة، عدد المهام."""
    rows: List[Dict] = []
    if not hub:
        return rows
    seen = set()
    for p in hub.ORDER:
        if not hub.provider_ready(p):
            continue
        for m in list(dict.fromkeys(list(hub.models_for(p, False)) + list(hub.models_for(p, True)))):
            if (p, m) in seen:
                continue
            seen.add((p, m))
            st = stats_for(p, m)
            rows.append({"provider": p, "label": hub.PROVIDERS[p]["label"], "model": m,
                         "caps": hub.caps_for(p, m),
                         "caps_label": hub.caps_label(p, m),
                         "state": hub.get_status(p, m),
                         "done": int(st.get("ok", 0)), "failed": int(st.get("fail", 0)),
                         "source": f"{hub.PROVIDERS[p]['label']} · {m}"})
    return rows


def report_md() -> str:
    """تقرير نصّي (Markdown) لحالة الفريق — يُعرض في الواجهة أو يُحفظ كملف."""
    lines = ["# 🏢 فريق النماذج — DZ-RetroFit", ""]
    for r in provider_rows():
        mark = "✅" if r["ready"] else "⚠️"
        lines.append(f"- {mark} **{r['label']}** — {r['detail']} — {r['count']} نموذج")
    lines.append("")
    rows = model_rows()
    if rows:
        lines.append("| المزوّد | النموذج | القدرات | الحالة | مهام |")
        lines.append("|---|---|---|---|---|")
        icons = {"good": "يعمل ✅", "bad": "معطّل ⛔", "limited": "حصة خلصت ⏳", "unknown": "لم يُجرَّب ⚪"}
        for r in rows[:40]:
            lines.append(f"| {r['label']} | `{r['model']}` | {r['caps_label']} | "
                         f"{icons.get(r['state'], r['state'])} | {r['done']} |")
    return "\n".join(lines)


def local_ready() -> bool:
    """هل المزوّد المحلي مفعّل؟ (Ollama / OmniRoute / جهاز صديق)"""
    if not hub:
        return False
    return hub.provider_ready("local")


def local_url() -> str:
    return hub.provider_url("local") if hub else ""
