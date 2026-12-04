# -*- coding: utf-8 -*-
# llm_hub_dz.py — DZ-RetroFit v25.7 — المحور الموحّد للذكاء الاصطناعي
# ★ v25.7: قائمة نماذج حيّة من المزوّد نفسه + ذاكرة النماذج الميتة (لا تُجرَّب مجدداً)
# ★ v25.14: مزوّد «محلي» (Ollama / OmniRoute / جهاز صديق) + سجل قدرات لكل نموذج
#         + دوالّ عنوان المزوّد وجهوزيته + تحليل عدة صور معاً
# ★ v25.27 (6 نوفمبر 2026): قائمة Gemini صارت «المُثبت حيّاً» فقط — حُذفت
#   1.5-flash · 1.5-pro · 2.0-flash (كلها 404 عند Google) وأُضيفت نماذج 200 فعلية،
#   ونماذج Pro/Argon (تحتاج رصيداً ⇒ 429) لا تُعرض إلا إذا نجحت فعلاً بمفتاحك.
# ملف جديد: يخدم الدردشة + تحليل الصور (3D) + أي ميزة تحتاج ذكاءً اصطناعياً
# المزايا: اختيار نموذج حقيقي | أسباب الفشل ظاهرة | لا يطبع المفاتيح أبداً
import os
import re
import json
import time
import base64
import requests
from typing import Dict, List, Tuple, Optional

_TIMEOUT = 90
_TEXT_TIMEOUT = 45           # ★ v25.65 — سقف محاولة المحادثة (Gemini يقيس 34ث فعلياً)
_VISION_TIMEOUT = 70         # تحليل صورة أثقل: سقف أوسع لكنه ليس 90ث بلا نهاية
_LIVE_FETCH_TIMEOUT = 10     # جلب قائمة النماذج الحيّة (كان 25ث × 3 مزوّدين)
_TEST_TIMEOUT = 25          # اختبار النماذج في الواجهة: لا نُنتظر 90 ثانية لكل نموذج


class LLMError(RuntimeError):
    def __init__(self, msg, status=None):
        super().__init__(msg)
        self.status = status


def _load_env_key(key_name: str) -> str:
    key = os.environ.get(key_name, "")
    if key:
        return key
    try:
        base = os.path.dirname(os.path.abspath(__file__))
        for env_path in (os.path.join(base, ".env"), ".env"):
            if os.path.exists(env_path):
                with open(env_path, "r", encoding="utf-8-sig") as f:
                    for line in f:
                        line = line.strip()
                        if line.startswith(key_name + "="):
                            return line.split("=", 1)[1].strip().strip('"').strip("'")
    except Exception:
        pass
    return ""


PROVIDERS: Dict[str, Dict] = {
    "groq": {
        "label": "⚡ Groq (free)", "env": "GROQ_API_KEY",
        "url": "https://api.groq.com/openai/v1/chat/completions",
        # ★ v25.65 (4 ديسمبر 2026) — القائمة القديمة (llama-3.3-70b · mixtral · gemma2)
        #   أعادت 404 على كل نموذج ⇒ كل رد ينتظر 4 محاولات فاشلة قبل Gemini (94 ثانية).
        #   هذه الأسماء مأخوذة من /models الحيّ لمفتاحك فعلياً.
        "models": ["openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b", "allam-2-7b"],
        "vision_models": [],
    },
    # ★ v25.17 (23 أكتوبر 2026) — القوائم الثابتة صارت «المُتحقَّق منه حيّاً» فقط.
    #   القاعدة: القائمة الحيّة من المزوّد هي المرجع الأول، وهذه احتياط عند تعذّر الجلب.
    "gemini": {
        "label": "✨ Google Gemini", "env": "GOOGLE_GEMINI_API_KEY",
        "url": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
        # ★ v25.27 — كل اسم هنا ردّ 200 فعلياً بمفتاحك المجاني (6 نوفمبر 2026).
        #   حُذفت 1.5-flash · 1.5-pro · 2.0-flash · 2.5-flash-lite ⇒ ترجع 404 «no longer available».
        #   ترتيب متعمّد: flash-lite أولاً (سريع ولا «يفكّر»)، ثم flash، ثم preview.
        "models": ["gemini-3.1-flash-lite", "gemini-3.5-flash-lite", "gemini-flash-lite-latest",
                   "gemini-3.6-flash", "gemini-3.5-flash", "gemini-3-flash-preview"],
        "vision_models": ["gemini-3.1-flash-lite", "gemini-3.5-flash-lite", "gemini-flash-lite-latest",
                          "gemini-3.6-flash", "gemini-3.5-flash", "gemini-3-flash-preview"],
    },
    "openrouter": {
        "label": "🔀 OpenRouter", "env": "OPENROUTER_API_KEY",
        "url": "https://openrouter.ai/api/v1/chat/completions",
        # المجاني فقط يعمل (رصيد الحساب $0) — والمُتحقَّق حيّاً اليوم:
        "models": ["recursive/flint-v1.0:free", "nvidia/nemotron-3.5-lightning:free",
                   "dots-studio/dots-3-note-preview:free", "liquid/lfm-2.5-2.6b:free",
                   "poolside/laguna-s-2.1:free"],
        "vision_models": ["nvidia/nemotron-3.5-super-vl:free"],
        "headers": {"HTTP-Referer": "https://dz-retrofit.local", "X-Title": "DZ-RetroFit"},
    },
    "router": {
        "label": "🌐 TokenRouter", "env": "TOKENROUTER_API_KEY",
        "url": "https://api.tokenrouter.com/v1/chat/completions",
        # المفتاح صالح لكن رصيد الهدية $0.000000 ⇒ كل الطلبات 403 (قرار: معطّل بحق)
        "models": [],
        "vision_models": [],
        "disabled_reason": "رصيد حساب TokenRouter صفر ⇒ كل الطلبات ترجع 403. اشحن الحساب أو تجاهله.",
    },
    "bytez": {
        "label": "🚀 Bytez", "env": "BYTEZ_AGENT_API_KEY",
        "url": "https://api.bytez.com/models/v2/openai/v1/chat/completions",
        # لا قائمة نماذج عامة عند Bytez — لا نضع اسماً مُخمَّناً يفشل بـ404
        "models": ([_load_env_key("BYTEZ_MODEL")] if _load_env_key("BYTEZ_MODEL") else []),
        "vision_models": [],
        "disabled_reason": "Bytez لا يوفّر قائمة نماذج عامة — ضع اسم النموذج في BYTEZ_MODEL داخل .env.",
    },
    # ★ v25.14 — المزوّد المحلي: أي خادم OpenAI-compatible محلي أو على جهاز صديق.
    #   العنوان: LOCAL_LLM_URL  (مثال: http://127.0.0.1:20128/v1  أو  http://127.0.0.1:11434/v1)
    #   المفتاح: LOCAL_LLM_API_KEY (اختياري — Ollama لا يطلب مفتاحاً، OmniRoute يطلب)
    #   النماذج: LOCAL_LLM_MODELS  (قائمة مفصولة بفواصل — تُجلب حيّاً إن تركت فارغة)
    "local": {
        "label": "🏠 محلي (Ollama / OmniRoute / جهاز صديق)",
        "env": "LOCAL_LLM_API_KEY",
        "url_env": "LOCAL_LLM_URL",
        "url": "",
        "models": [],
        "vision_models": [],
        "key_optional": True,
        "needs_url": True,
    },
}
# ★ v25.22 — حُذف «morph» لأنه غير معرّف في PROVIDERS، وكان يرفع KeyError('morph')
# في كل استدعاء لـ _plan ⇒ فشل chat_auto دائماً ⇒ تعطّل الترجمة الذكية بصمت في الاستوديو.
ORDER = ("groq", "gemini", "openrouter", "router", "bytez", "local")

_HINTS = {
    400: "طلب غير صالح (غالباً اسم النموذج)", 401: "المفتاح غير صالح أو منتهي",
    403: "المفتاح لا يملك صلاحية لهذا النموذج", 404: "النموذج غير موجود بهذا الاسم",
    429: "نفدت الحصة أو الطلبات كثيرة — انتظر أو بدّل النموذج",
    500: "خطأ مؤقت عند المزوّد", 503: "الخادم مشغول مؤقتاً",
}


def get_key(provider: str) -> str:
    """★ v25.22 — آمن: مزوّد غير معرّف يعيد "" بدل KeyError يوقف كل السلسلة."""
    spec = PROVIDERS.get(provider) or {}
    env_name = spec.get("env")
    if not env_name:
        return ""
    return _load_env_key(env_name)


def get_keys() -> Dict[str, str]:
    return {p: get_key(p) for p in ORDER}

def _mask(text: str, key: str) -> str:
    if key and key in text:
        text = text.replace(key, "****")
    return text


def _short_error(resp, key: str) -> str:
    try:
        data = resp.json()
        err = data.get("error", data)
        msg = err.get("message") if isinstance(err, dict) else str(err)
        return _mask(str(msg)[:160], key)
    except Exception:
        return _mask(resp.text[:160], key)


# ═══════════════════════════════════════════════════════════════
#  ★ v25.14 — عنوان المزوّد وجهوزيته (المزوّد المحلي يُقرأ من .env)
# ═══════════════════════════════════════════════════════════════
_VISION_HINTS = ("vl", "vision", "llava", "multimodal", "pixtral", "minicpm-v",
                 "internvl", "moondream", "gpt-4o", "gemini", "gemma-3", "qwen2-vl",
                 "qwen2.5-vl", "qwen3-vl", "-vl-")


def _looks_like_vision(name: str) -> bool:
    """استنتاج: هل هذا النموذج يقرأ الصور؟ (heuristic بالاسم)."""
    low = str(name or "").lower()
    return any(h in low for h in _VISION_HINTS)


def provider_url(provider: str) -> str:
    """عنوان الـ endpoint — يُقرأ من .env إن كان المزوّد «محلياً»."""
    cfg = PROVIDERS.get(provider, {})
    url = cfg.get("url", "") or ""
    env_name = cfg.get("url_env")
    if env_name:
        val = (_load_env_key(env_name) or "").strip()
        if val:
            url = val
    return url.rstrip("/")


def provider_has_credentials(provider: str) -> bool:
    """مفتاح + عنوان موجودان؟ (لا يحكم على الرصيد ولا على صلاحية النموذج)."""
    cfg = PROVIDERS.get(provider, {})
    if cfg.get("needs_url") and not provider_url(provider):
        return False
    if cfg.get("key_optional"):
        return bool(provider_url(provider))
    return bool(get_key(provider))


# ★ v25.17 — حكم على مستوى المزوّد (لا على نموذج واحد): رصيد صفر أو مفتاح بلا صلاحية.
_BLOCK_TTL = 6 * 3600
_CREDIT_WORDS = ("balance", "credit", "insufficient", "payment required",
                 "billing", "afford", "gift balance", "no credit")


def _note_provider(provider: str, level: str, reason: str = "") -> None:
    """يحفظ حكماً على المزوّد نفسه في llm_status.json (level: ok | blocked)."""
    try:
        st = _load_state()
        st.setdefault("providers", {})[provider] = {
            "level": level, "reason": str(reason)[:300], "ts": time.time()}
        _save_state(st)
    except Exception:
        pass


def provider_block(provider: str) -> str:
    """سبب تعطيل المزوّد كلّه — أو '' إن كان صالحاً للاستعمال."""
    cfg = PROVIDERS.get(provider, {})
    live = (_load_state()["live"].get(provider) or {})
    has_models = bool(cfg.get("models")) or bool(live.get("text"))
    if cfg.get("disabled_reason") and not has_models:
        return cfg["disabled_reason"]
    note = ((_load_state().get("providers") or {}).get(provider) or {})
    if note.get("level") == "blocked" and time.time() - note.get("ts", 0) < _BLOCK_TTL:
        return note.get("reason") or "المزوّد معطّل مؤقتاً"
    return ""


def provider_ready(provider: str) -> bool:
    """هل المزوّد قابل للاستعمال الآن؟ (مفتاح + عنوان + غير محجوب)."""
    return provider_has_credentials(provider) and not provider_block(provider)


def provider_health(provider: str) -> Dict[str, str]:
    """حالة المزوّد للعرض في الواجهة: level = ok | no_key | no_url | blocked."""
    cfg = PROVIDERS.get(provider, {})
    label = cfg.get("label", provider)
    if not provider_has_credentials(provider):
        if cfg.get("needs_url") and not provider_url(provider):
            return {"provider": provider, "label": label, "level": "no_url",
                    "icon": "⚪", "ready": False,
                    "reason": "العنوان غير موجود — أضف LOCAL_LLM_URL في .env"}
        return {"provider": provider, "label": label, "level": "no_key",
                "icon": "⚪", "ready": False, "reason": "المفتاح غير موجود في .env"}
    blocked = provider_block(provider)
    if blocked:
        return {"provider": provider, "label": label, "level": "blocked",
                "icon": "🔴", "ready": False, "reason": blocked}
    return {"provider": provider, "label": label, "level": "ok",
            "icon": "🟢", "ready": True, "reason": ""}


def local_models(vision: bool = False) -> List[str]:
    """نماذج المزوّد المحلي: من LOCAL_LLM_MODELS في .env أو من القائمة الحيّة المحفوظة."""
    raw = (_load_env_key("LOCAL_LLM_MODELS") or "").strip()
    names = [n.strip() for n in re.split(r"[,\n;]+", raw) if n.strip()]
    if names:
        if vision:
            return [n for n in names if _looks_like_vision(n)] or names
        return names
    live = _load_state().get("live", {}).get("local")
    if live:
        return list(live.get("vision" if vision else "text", []))
    return []


# ═══════════════════════════════════════════════════════════════
#  ذاكرة الحالة: النماذج الميتة لا تُجرَّب، والقوائم الحيّة تُحفظ
# ═══════════════════════════════════════════════════════════════
_STATE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "llm_status.json")
_BAD_TTL = 12 * 3600       # نموذج غير موجود/ممنوع: نتجاهله 12 ساعة
_LIMIT_TTL = 10 * 60       # نفدت الحصة: نتجاهله 10 دقائق
_LIVE_TTL = 24 * 3600      # القائمة الحيّة تُعتبر طازجة يوماً كاملاً


def _load_state() -> Dict:
    try:
        with open(_STATE_PATH, "r", encoding="utf-8") as f:
            st = json.load(f)
        if isinstance(st, dict):
            for k in ("bad", "limited", "good", "live", "providers"):
                st.setdefault(k, {})
            return st
    except Exception:
        pass
    return {"bad": {}, "limited": {}, "good": {}, "live": {}, "providers": {}}


def _save_state(st: Dict) -> None:
    try:
        with open(_STATE_PATH, "w", encoding="utf-8") as f:
            json.dump(st, f, ensure_ascii=False, indent=1)
    except Exception:
        pass


def _mark(provider: str, model: str, ok: bool, err: "Optional[LLMError]" = None) -> None:
    st = _load_state()
    key = f"{provider}|{model}"
    now = time.time()
    if ok:
        st["good"][key] = now
        st["bad"].pop(key, None)
        st["limited"].pop(key, None)
    elif err is not None:
        msg = str(err).lower()
        if err.status in (403, 404) or "no longer available" in msg or \
                (err.status == 400 and "model" in msg):
            st["bad"][key] = now
            st["good"].pop(key, None)
        elif err.status in (429, 500, 502, 503, 504):
            # ★ v25.27 — 503 «ضغط عالٍ» ليست عطلاً دائماً: تُتجاهل 10 دقائق ثم تُجرَّب ثانية
            st["limited"][key] = now
    _save_state(st)


def reset_status() -> None:
    """يمسح ذاكرة النماذج الميتة والمحدودة وحجب المزوّدين (زر «إعادة المحاولة»)."""
    st = _load_state()
    st["bad"], st["limited"], st["providers"] = {}, {}, {}
    _save_state(st)


def _is_skipped(st: Dict, provider: str, model: str) -> bool:
    key = f"{provider}|{model}"
    now = time.time()
    if now - st["bad"].get(key, 0) < _BAD_TTL:
        return True
    if now - st["limited"].get(key, 0) < _LIMIT_TTL:
        return True
    return False


def get_status(provider: str, model: str) -> str:
    """'good' | 'bad' | 'limited' | 'unknown' — للعرض في الواجهة."""
    st = _load_state()
    key = f"{provider}|{model}"
    now = time.time()
    if now - st["bad"].get(key, 0) < _BAD_TTL:
        return "bad"
    if now - st["limited"].get(key, 0) < _LIMIT_TTL:
        return "limited"
    if key in st["good"]:
        return "good"
    return "unknown"


def _note_failure(provider: str, status: Optional[int], body: str) -> None:
    """يرصد عطلاً على مستوى المزوّد نفسه (رصيد صفر / مفتاح بلا رصيد) — لا على النموذج."""
    low = (body or "").lower()
    if status == 403 and any(w in low for w in _CREDIT_WORDS):
        _note_provider(provider, "blocked", f"HTTP 403 — {(body or '')[:200]}")


def _clear_block(provider: str) -> None:
    """نجاح نداء واحد يُلغي حجب المزوّد (ربما شُحن الرصيد)."""
    note = ((_load_state().get("providers") or {}).get(provider) or {})
    if note.get("level") == "blocked":
        _note_provider(provider, "ok", "")


# ═══════════════════════════════════════════════════════════════
#  قوائم النماذج الحيّة من المزوّد نفسه
# ═══════════════════════════════════════════════════════════════
_GEMINI_SKIP = ("embedding", "image", "tts", "live", "audio", "imagen", "veo", "robotics",
                "computer-use", "learnlm", "aqa", "omni", "lyria", "gemma", "transcribe",
                "deep-research", "antigravity", "nano-banana", "clip", "customtools")
# ★ v25.27 — أُسر Pro/Argon تحتاج رصيداً مدفوعاً على المفتاح المجاني (ترجع 429 دائماً)
#   ⇒ لا تظهر كأنها متاحة إلا إذا نجحت فعلاً مرّة واحدة (سجلّ «good»).
_GEMINI_PAID = ("-pro", "pro-latest", "argon")


def _gemini_rank(name: str) -> Tuple[int, int, bool, str]:
    """ترتيب العرض: lite قبل flash، وأحدث إصدار قبل preview (بلا نماذج تفكير ثقيلة في الأول)."""
    low = str(name or "").lower()
    return (0 if "lite" in low else 1,
            0 if low.startswith("gemini-3.") else 1,
            "preview" in low,
            low)


def _gemini_clean(names: List[str], st: Optional[Dict] = None) -> List[str]:
    """★ v25.27 — ينظّف أي قائمة Gemini: يحذف غير المحادثة وPro غير المُثبت، ويرتّب ويُنقّي المكرّر.
    يُطبَّق على القائمة الحيّة وعلى القائمة المدمجة معاً، فلا يصل للمستخدم اسم ميّت."""
    st = st if isinstance(st, dict) else _load_state()
    good = st.get("good") or {}
    out: List[str] = []
    for n in names or []:
        mid = str(n or "").replace("models/", "").strip()
        low = mid.lower()
        if not low.startswith("gemini") or any(k in low for k in _GEMINI_SKIP):
            continue
        if any(k in low for k in _GEMINI_PAID) and f"gemini|{mid}" not in good:
            continue
        if mid not in out:
            out.append(mid)
    out.sort(key=_gemini_rank)
    return out


_NON_CHAT_HINTS = ("whisper", "orpheus", "tts", "-audio", "audio-", "embed", "rerank",
                   "guard", "moderation", "transcribe", "voice", "speech", "clip-", "-clip",
                   "prompt-guard")

# ترتيب الأفضلية عند تساوي الحالة (نموذج كبير أولاً)
_PREF_CHAT = ("gpt-oss-120b", "gpt-oss-20b", "qwen3.8-27b", "qwen/qwen3", "allam")


def _is_chat_model(mid: str) -> bool:
    """★ v25.65 — Groq يعيد Whisper/Orpheus/prompt-guard في /models وكلها ترجع 400 أو هراء."""
    low = str(mid or "").lower()
    return bool(low) and not any(h in low for h in _NON_CHAT_HINTS)


def _rank_chat(ids: List[str]) -> List[str]:
    return sorted(ids, key=lambda m: next(
        (i for i, p in enumerate(_PREF_CHAT) if p in m.lower()), len(_PREF_CHAT)))


def _models_url(provider: str) -> str:
    url = provider_url(provider)
    return re.sub(r"/chat/completions/?$", "/models", url)


def _parse_live(provider: str, data: Dict) -> Tuple[List[str], List[str]]:
    """يعيد (نماذج النص، نماذج الرؤية) من رد /models."""
    items = data.get("data") if isinstance(data, dict) else None
    if not isinstance(items, list):
        return [], []
    text_ids: List[str] = []
    vis_ids: List[str] = []
    if provider == "gemini":
        names = []
        for it in items:
            mid = str(it.get("id", "")).replace("models/", "")
            low = mid.lower()
            if low.startswith("gemini"):
                names.append(mid)
        names = _gemini_clean(names)
        if any(n.startswith("gemini-3") or "latest" in n.lower() for n in names):
            names = [n for n in names if not n.startswith(("gemini-2.", "gemini-1."))]
        return names[:10], names[:10]
    if provider == "openrouter":
        free, paid = [], []
        free_v, paid_v = [], []
        for it in items:
            mid = str(it.get("id", ""))
            if not mid:
                continue
            pr = it.get("pricing") or {}
            is_free = mid.endswith(":free") or (str(pr.get("prompt", "1")) in ("0", "0.0") and
                                                str(pr.get("completion", "1")) in ("0", "0.0"))
            mods = ((it.get("architecture") or {}).get("input_modalities")) or []
            has_img = "image" in mods
            (free if is_free else paid).append(mid)
            if has_img:
                (free_v if is_free else paid_v).append(mid)
        keep_paid = [m for m in paid if m in ("openai/gpt-4o-mini", "google/gemini-3.5-flash",
                                              "google/gemini-3.1-flash-lite", "anthropic/claude-haiku-4.5")]
        keep_paid_v = [m for m in paid_v if m in ("openai/gpt-4o-mini", "google/gemini-3.5-flash",
                                                  "google/gemini-3.1-flash-lite")]
        return (free[:14] + keep_paid), (free_v[:10] + keep_paid_v)
    if provider == "local":
        ids = [str(it.get("id", "")) for it in items if it.get("id")]
        vis = [i for i in ids if _looks_like_vision(i)]
        txt = [i for i in ids if i not in vis]
        return txt[:30], vis[:12]
    ids = [str(it.get("id", "")) for it in items if it.get("id")]
    ids = _rank_chat([i for i in ids if _is_chat_model(i)])
    return ids[:30], []


def refresh_models(provider: str) -> Tuple[bool, str, int]:
    """يسأل المزوّد عن النماذج المتاحة فعلاً لمفتاحك ويحفظها. يعيد (نجح؟، رسالة، عدد)."""
    if provider not in PROVIDERS:
        return False, "مزوّد غير معروف", 0
    if not provider_ready(provider):
        if PROVIDERS[provider].get("needs_url"):
            return False, "العنوان غير موجود — أضف LOCAL_LLM_URL في ملف .env", 0
        return False, "المفتاح غير موجود في ملف .env", 0
    key = get_key(provider)
    if provider == "bytez":
        return False, "Bytez لا يوفّر قائمة عامة — ضع اسم النموذج في BYTEZ_MODEL داخل .env", 0
    headers = {}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    headers.update(PROVIDERS[provider].get("headers", {}))
    try:
        # ★ v25.65 — كان 25ث لكل مزوّد: ثلاثة مزوّدين = 75ث انتظاراً قبل أول كلمة على السحابة.
        #   قائمة النماذج تصل عادةً في أقل من ثانية؛ 10ث سقف آمن.
        resp = requests.get(_models_url(provider), headers=headers, timeout=_LIVE_FETCH_TIMEOUT)
    except requests.exceptions.Timeout:
        return False, "انتهت مهلة الاتصال", 0
    except Exception as e:
        return False, _mask(str(e), key)[:160], 0
    if resp.status_code != 200:
        body = _short_error(resp, key)
        _note_failure(provider, resp.status_code, body)
        return False, f"HTTP {resp.status_code} — {_HINTS.get(resp.status_code, '')} | {body}", 0
    try:
        text_ids, vis_ids = _parse_live(provider, resp.json())
    except Exception:
        return False, "رد غير مفهوم من الخادم", 0
    if not text_ids:
        return False, "لم يرجع المزوّد أي نموذج صالح", 0
    st = _load_state()
    st["live"][provider] = {"text": text_ids, "vision": vis_ids, "ts": time.time()}
    for m in text_ids:                       # القائمة الحيّة تلغي حكم «ميّت» السابق
        st["bad"].pop(f"{provider}|{m}", None)
    _save_state(st)
    return True, f"تم جلب {len(text_ids)} نموذج", len(text_ids)


def models_for(provider: str, vision: bool = False) -> List[str]:
    """النماذج المعروضة/المستعملة: القائمة الحيّة إن وُجدت، وإلا القائمة المدمجة."""
    st = _load_state()
    live = st["live"].get(provider)
    kind = "vision" if vision else "text"
    names: List[str] = []
    if live and live.get(kind) and time.time() - live.get("ts", 0) < 7 * _LIVE_TTL:
        names = list(live[kind])
    elif provider == "local":
        names = local_models(vision)
    else:
        spec = PROVIDERS.get(provider)
        if not spec:
            return []
        names = list(spec["vision_models" if vision else "models"])
    if provider == "gemini":
        # ★ v25.27 — حتى القائمة الحيّة المحفوظة سابقاً تُنظَّف عند القراءة
        names = _gemini_clean(names, st)
    return names


def live_age_hours(provider: str) -> Optional[float]:
    live = _load_state()["live"].get(provider)
    return (time.time() - live["ts"]) / 3600 if live and live.get("ts") else None


def available(vision: bool = False) -> List[str]:
    return [p for p in ORDER if provider_ready(p) and models_for(p, vision)]


# ★ v25.65 — القوائم المدمجة تتقادم فتكلّف المستخدم دقائق (Groq: 4 نماذج ميتة = 60ث ضائعة).
#   نجلب القائمة الحيّة مرة واحدة لكل جلسة، ونتجاهل أي فشل بهدوء (نكمل بالقائمة المدمجة).
_LIVE_REFRESH_TRIED: set = set()


def _auto_refresh_live() -> None:
    """يحدّث نماذج المزوّدين الأحياء تلقائياً (مرة كل 24 ساعة، ومرة لكل جلسة على الأكثر)."""
    for p in ORDER:
        if p in _LIVE_REFRESH_TRIED:
            continue
        _LIVE_REFRESH_TRIED.add(p)
        try:
            if p == "bytez" or not provider_ready(p):
                continue
            age = live_age_hours(p)
            if age is not None and age < 24:
                continue
            refresh_models(p)
        except Exception:
            continue



# ═══════════════════════════════════════════════════════════════
#  الاستدعاء + الخطة
# ═══════════════════════════════════════════════════════════════
def _endpoint(provider: str) -> str:
    """العنوان النهائي للمحادثة — يضيف /chat/completions إن كان .env يعرّف العنوان الأساسي وحده."""
    url = provider_url(provider)
    if url and not re.search(r"/chat/completions/?$", url):
        url = url + "/chat/completions"
    return url


def _parse_content(data: Dict) -> Tuple[str, str]:
    """يعيد (النص، finish_reason). يتعامل مع content كقائمة أو None ومع reasoning_content."""
    ch = (data.get("choices") or [{}])[0]
    finish = str(ch.get("finish_reason") or "")
    msg = ch.get("message") or {}
    text = msg.get("content")
    if isinstance(text, list):
        text = "".join(p.get("text", "") for p in text if isinstance(p, dict))
    if text is None:
        text = ""
    text = str(text)
    if not text.strip():
        rc = msg.get("reasoning_content") or msg.get("reasoning")
        if isinstance(rc, str) and rc.strip():
            return rc, finish or "reasoning"
    return text, finish


def _call(provider: str, model: str, messages: List[Dict], temperature: float = 0.3,
          max_tokens: Optional[int] = None, timeout: Optional[float] = None) -> str:
    cfg = PROVIDERS[provider]
    key = get_key(provider)
    url = _endpoint(provider)
    if not url:
        raise LLMError("عنوان المزوّد غير موجود (تحقّق من .env)")
    if not key and not cfg.get("key_optional"):
        raise LLMError("المفتاح غير موجود في ملف .env")
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    headers.update(cfg.get("headers", {}))

    def _post(budget: Optional[int]) -> Tuple[str, str]:
        payload: Dict = {"model": model, "messages": messages, "temperature": temperature}
        if budget:
            payload["max_tokens"] = budget
        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=timeout or _TIMEOUT)
        except requests.exceptions.Timeout:
            raise LLMError("انتهت مهلة الاتصال")
        except requests.exceptions.ConnectionError:
            raise LLMError("لا يوجد اتصال بالإنترنت أو الخادم لا يستجيب")
        except Exception as e:
            raise LLMError(_mask(str(e), key)[:160])
        if resp.status_code != 200:
            body = _short_error(resp, key)
            _note_failure(provider, resp.status_code, body)
            hint = _HINTS.get(resp.status_code, "")
            raise LLMError(f"HTTP {resp.status_code} — {hint} | {body}", resp.status_code)
        try:
            return _parse_content(resp.json())
        except Exception:
            raise LLMError("رد غير مفهوم من الخادم")

    text, finish = _post(max_tokens)
    if not text.strip() and (finish == "length" or (max_tokens and int(max_tokens) < 1024)):
        # ★ v25.17 — نماذج «تفكّر» قبل الجواب: ميزانية صغيرة ⇒ content فارغ و finish=length.
        bigger = 1024 if not max_tokens or int(max_tokens) < 1024 else min(int(max_tokens) * 2, 8192)
        text, finish = _post(bigger)
    if not text.strip():
        if finish == "length":
            raise LLMError("رد فارغ — النموذج استهلك ميزانية الرموز في التفكير (finish=length). "
                           "أعد المحاولة بميزانية أكبر أو اختر نموذجاً غير «مفكّر».")
        raise LLMError("رد فارغ من النموذج")
    _clear_block(provider)
    return str(text)


def _try(prov: str, mdl: str, messages: List[Dict], temperature: float,
         max_tokens: Optional[int], timeout: Optional[float] = None) -> str:
    """استدعاء + تسجيل النتيجة في الذاكرة (ناجح/ميّت/محدود)."""
    try:
        text = _call(prov, mdl, messages, temperature, max_tokens, timeout)
    except LLMError as e:
        _mark(prov, mdl, False, e)
        raise
    _mark(prov, mdl, True)
    return text


def _plan(provider: Optional[str], model: Optional[str], fallback: bool, kind: str) -> List[Tuple[str, str]]:
    """الخطة: اختيار المستخدم أولاً (دائماً)، ثم النماذج التي نجحت سابقاً، ثم المجهولة. الميتة تُتجاهل."""
    vision = kind == "vision_models"
    st = _load_state()
    plan: List[Tuple[str, str]] = []

    _auto_refresh_live()   # ★ v25.65 — قوائم حيّة قبل بناء الخطة (تمنع 404 على نماذج ملغاة)

    def ordered(p: str) -> List[Tuple[str, str]]:
        mods = models_for(p, vision)
        usable = [m for m in mods if not _is_skipped(st, p, m)]
        usable.sort(key=lambda m: -st["good"].get(f"{p}|{m}", 0))   # الأحدث نجاحاً أولاً
        return [(p, m) for m in usable[:4]]

    if provider and provider in PROVIDERS and provider_ready(provider):
        mods = models_for(provider, vision)
        first = model or (mods[0] if mods else None)
        if first:
            plan.append((provider, first))
        if not fallback:
            return plan
        plan += ordered(provider)
    for p in ORDER:
        if provider_ready(p) and models_for(p, vision):
            plan += ordered(p)
    seen, out = set(), []
    for item in plan:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


def chat_auto(messages: List[Dict], provider: Optional[str] = None, model: Optional[str] = None,
              fallback: bool = True, temperature: float = 0.3) -> Tuple[str, str, List[str]]:
    """يعيد (النص، المصدر الفعلي، قائمة المحاولات الفاشلة). يرفع LLMError إن فشل الكل."""
    plan = _plan(provider, model, fallback, "models")
    if not plan:
        raise LLMError("لا يوجد أي مفتاح مفعّل في ملف .env (أو كل النماذج معطّلة مؤقتاً — اضغط «إعادة المحاولة»)")
    attempts: List[str] = []
    for prov, mdl in plan:
        try:
            text = _try(prov, mdl, messages, temperature, None, _TEXT_TIMEOUT)
            return text, f"{PROVIDERS[prov]['label']} · {mdl}", attempts
        except LLMError as e:
            attempts.append(f"❌ {PROVIDERS[prov]['label']} · {mdl}: {e}")
    raise LLMError("فشلت كل المحاولات:\n" + "\n".join(attempts))


def _vision_run(messages: List[Dict], provider: Optional[str]) -> Tuple[str, str, List[str]]:
    plan = _plan(provider, None, True, "vision_models")
    if not plan:
        raise LLMError("لا يوجد مفتاح يدعم تحليل الصور (أضف GOOGLE_GEMINI_API_KEY أو OPENROUTER_API_KEY)")
    attempts: List[str] = []
    for prov, mdl in plan:
        try:
            text = _try(prov, mdl, messages, 0.0, 8192, _VISION_TIMEOUT)
            return text, f"{PROVIDERS[prov]['label']} · {mdl}", attempts
        except LLMError as e:
            attempts.append(f"❌ {PROVIDERS[prov]['label']} · {mdl}: {e}")
    raise LLMError("فشل تحليل الصورة:\n" + "\n".join(attempts))


def vision(system: str, user_text: str, image_bytes: bytes, mime: str = "image/jpeg",
           provider: Optional[str] = None) -> Tuple[str, str, List[str]]:
    """تحليل صورة واحدة. يعيد (النص، المصدر، المحاولات الفاشلة)."""
    b64 = base64.b64encode(image_bytes).decode("utf-8")
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": [
            {"type": "text", "text": user_text},
            {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
        ]},
    ]
    return _vision_run(messages, provider)


def vision_multi(system: str, user_text: str, images: List[Tuple[bytes, str, str]],
                 provider: Optional[str] = None) -> Tuple[str, str, List[str]]:
    """تحليل عدة صور لنفس الشيء من زوايا مختلفة. images = [(bytes, mime, label), ...]"""
    if not images:
        raise LLMError("لم تُرفع أي صورة")
    content: List[Dict] = [{"type": "text", "text": user_text}]
    for i, (data, mime, label) in enumerate(images, 1):
        content.append({"type": "text", "text": f"Image {i} — view: {label or 'unspecified'}"})
        b64 = base64.b64encode(data).decode("utf-8")
        content.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}})
    messages = [{"role": "system", "content": system}, {"role": "user", "content": content}]
    return _vision_run(messages, provider)


def extract_json(text: str) -> Optional[Dict]:
    """يستخرج أول كائن JSON من رد النموذج (يتجاهل ``` والفواصل الزائدة)."""
    t = re.sub(r"```(?:json)?", "", text or "").strip()
    a, b = t.find("{"), t.rfind("}")
    if a == -1 or b <= a:
        return None
    s = t[a:b + 1]
    for cand in (s, re.sub(r",\s*([}\]])", r"\1", s)):
        try:
            obj = json.loads(cand)
            return obj if isinstance(obj, dict) else None
        except Exception:
            continue
    return None


def _advice_for(err: "LLMError") -> str:
    """ماذا يفعل المستخدم فعلاً بهذا الخطأ؟ (403/404 ليست أعطالاً في المنصة)."""
    status = getattr(err, "status", None)
    if status == 401:
        return "المفتاح غير صالح أو منتهي — تحقّق منه في .env"
    if status == 403:
        return "المزوّد رفض المفتاح لهذا النموذج (صلاحية أو رصيد صفر) — ليس عطلاً في المنصة"
    if status == 404:
        return "النموذج أُلغي أو تغيّر اسمه عند المزوّد — اضغط «تحديث قائمة النماذج»"
    if status == 429:
        return "حصة مؤقتة — انتظر دقائق أو اختر نموذجاً آخر"
    if status in (500, 502, 503, 504):
        return "خلل مؤقت عند المزوّد — أعد المحاولة بعد قليل"
    msg = str(err)
    if "مهلة" in msg:
        return "النموذج بطيء أو الخادم متوقف — جرّب نموذجاً آخر أو ارفع المهلة"
    if "فارغ" in msg:
        return "النموذج أرجع رداً فارغاً — جرّب نموذجاً آخر"
    return "راجع نصّ الخطأ أعلاه"


def test_provider(provider: str, refresh: bool = False) -> List[Dict]:
    """اختبار سريع لكل نموذج في المزوّد (ويحدّث ذاكرة الحالة).
    refresh=True: يجلب القائمة الحيّة أولاً حتى لا نختبر أسماء ملغاة من المزوّد."""
    if provider not in PROVIDERS:
        return [{"model": "-", "ok": False, "detail": "مزوّد غير معروف", "advice": ""}]
    if not provider_has_credentials(provider):
        return [{"model": "-", "ok": False,
                 "detail": "المفتاح أو العنوان غير موجود في .env",
                 "advice": "أضف المفتاح في .env أو اختر مزوّداً آخر"}]
    if refresh:
        try:
            refresh_models(provider)
        except Exception:
            pass
    blocked = provider_block(provider)
    if blocked:
        return [{"model": "-", "ok": False, "detail": blocked,
                 "advice": "المزوّد معطّل من جهته (رصيد/صلاحية) — الحلّ عنده لا في الكود"}]
    mods = models_for(provider)[:6]
    if not mods:
        return [{"model": "-", "ok": False, "detail": "لا نماذج معروفة لهذا المزوّد",
                 "advice": "اضغط «تحديث قائمة النماذج» أو ضع الاسم في .env"}]
    results: List[Dict] = []
    fail_codes: List[Optional[int]] = []
    for mdl in mods:
        try:
            _try(provider, mdl, [{"role": "user", "content": "اكتب كلمة واحدة: جاهز"}], 0.0, None,
                 _TEST_TIMEOUT)
            results.append({"model": mdl, "ok": True, "detail": "يعمل ✅", "advice": ""})
        except LLMError as e:
            fail_codes.append(getattr(e, "status", None))
            results.append({"model": mdl, "ok": False, "detail": str(e), "advice": _advice_for(e)})
        except Exception as e:  # noqa: BLE001 — خطأ غير متوقّع لا يجب أن يُسقط الصفحة
            fail_codes.append(None)
            results.append({"model": mdl, "ok": False,
                            "detail": f"{type(e).__name__}: {e}"[:180],
                            "advice": "خطأ غير متوقّع — أبلغ عنه"})
    if results and all(not r["ok"] for r in results) and fail_codes and all(c == 403 for c in fail_codes):
        _note_provider(provider, "blocked",
                       "كل نماذج هذا المزوّد ترجع 403 — المفتاح بلا صلاحية أو الرصيد صفر")
    return results


# ═══════════════════════════════════════════════════════════════
#  ★ v25.14 — سجل القدرات: ما الذي يتقنه كل نموذج بالضبط؟
#  (أساس «فريق النماذج»: dz_model_team.py)
# ═══════════════════════════════════════════════════════════════
CAPABILITIES: Dict[str, str] = {
    "text": "💬 نص",
    "code": "💻 كود",
    "vision": "👁 رؤية",
    "image_gen": "🎨 توليد صور",
    "long": "📚 سياق طويل",
    "free": "🆓 مجاني",
    "local": "🏠 محلي",
}

MODEL_CAPS: Dict[str, Dict[str, List[str]]] = {
    "gemini": {
        # ★ v25.27 — «free» تُوضع فقط على ما ردّ 200 فعلياً بمفتاح مجاني.
        #   نماذج Pro/Argon ترجع 429 (تحتاج رصيداً) ⇒ لا تُوسم مجانية.
        "gemini-3.1-flash-lite": ["text", "code", "vision", "free"],
        "gemini-3.5-flash-lite": ["text", "code", "vision", "free"],
        "gemini-flash-lite-latest": ["text", "code", "vision", "free"],
        "gemini-3.6-flash": ["text", "code", "vision", "free"],
        "gemini-3.5-flash": ["text", "code", "vision", "free"],
        "gemini-3-flash-preview": ["text", "code", "vision", "free"],
        "gemini-flash-latest": ["text", "code", "vision"],
        "gemini-3.1-pro-preview": ["text", "code", "vision", "long"],
        "gemini-pro-latest": ["text", "code", "vision", "long"],
        "gemini-4-argon": ["text", "code", "long"],
        "gemini-3-pro-image": ["text", "vision", "image_gen"],
        "google/gemini-3-pro-image-preview": ["text", "vision", "image_gen"],
    },
    "openrouter": {
        "openai/gpt-4o-mini": ["text", "code", "vision"],
        "google/gemini-3.5-flash": ["text", "code", "vision", "free"],
        "nvidia/nemotron-3-ultra-550b-a55b:free": ["text", "code", "free"],
        "openai/gpt-oss-120b:free": ["text", "code", "free"],
        "google/gemma-4-31b-it:free": ["text", "free"],
        "poolside/laguna-m.1:free": ["text", "code", "free"],
    },
    "router": {
        "quimera-3-free": ["text", "free"],
        "google/gemini-3.5-flash": ["text", "code", "vision", "free"],
        "google/gemini-3.1-pro-preview": ["text", "code", "vision", "long", "free"],
    },
    "bytez": {
        "Qwen/Qwen2.5-Coder-32B-Instruct": ["text", "code"],
    },
}

_IMAGE_MODEL_HINTS = ("image", "imagen", "nano-banana", "dall-e", "flux", "sdxl",
                      "qwen-image", "seedream", "imagen-")
_CODE_MODEL_HINTS = ("coder", "code", "qwen", "deepseek-coder", "starcoder", "devstral", "codestral")
_LONG_MODEL_HINTS = ("pro", "opus", "max", "ultra", "large", "70b", "72b", "405b", "reasoning")


def caps_for(provider: str, model: str) -> List[str]:
    """قدرات نموذج معيّن — تُؤخذ من السجل، وإن لم تُعرف تُستنتج من الاسم."""
    explicit = MODEL_CAPS.get(provider, {}).get(model)
    if explicit:
        caps = set(explicit)
    else:
        caps = {"text"}
        low = str(model or "").lower()
        if any(h in low for h in _IMAGE_MODEL_HINTS):
            caps |= {"image_gen"}
        elif _looks_like_vision(low):
            caps |= {"vision"}
        if any(h in low for h in _CODE_MODEL_HINTS):
            caps |= {"code"}
        if any(h in low for h in _LONG_MODEL_HINTS):
            caps |= {"long"}
        if ":free" in low or "free" in low or low.startswith("quimera"):
            caps |= {"free"}
    if provider == "local":
        caps.add("free")
        caps.add("local")
    return sorted(caps)


def caps_label(provider: str, model: str) -> str:
    """قدرات النموذج كنص مختصر للعرض في الواجهة."""
    return " · ".join(CAPABILITIES.get(c, c) for c in caps_for(provider, model))
