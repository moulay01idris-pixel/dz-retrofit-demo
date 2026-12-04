# image_engines_dz.py — DZ-RetroFit v25.16 — DZ-Image Studio Engines (محركات توليد الصور)
# ★ v25.16 — «حماية حصة GPU + قوالب كانفا»:
#    1) حصة Hugging Face المجانية (≈5 دقائق/يوم لكل الحساب) مشتركة بين كل السيرفرات:
#       عند انتهائها تُعطَّل كل محركات HF معاً بمؤقت صادق ويُحوَّل تلقائياً لمحرك بديل.
#    2) النسخة الأولى تُولَّد وحدها (مع احتياط)، وبقية النسخ فقط إن نجحت — لا حرق للحصة.
#    3) أي برومت JSON/طويل يُلخَّص تلقائياً (FLUX لا يفهم JSON). prompt_ready للبرومتات الجاهزة.
# ★ v25.15 — «محرّكات عالمية مجانية + هندسة أوامر احترافية + بوابة جودة»:
#    1) محركات جديدة مجانية 100% عبر Hugging Face Spaces (FLUX × 3 + Z-Image Turbo)
#       — تعمل بالمفتاح HF_TOKEN الموجود أصلاً في .env (بلا أي تكلفة).
#    2) سلسلة احتياط تلقائية: المحرك المختار ← المحركات المجانية بالترتيب.
#    3) قاطع أعطال (Circuit Breaker) في image_status.json: المحرك الذي يفشل
#       مرتين يُعطَّل مؤقتاً حتى لا نضيّع وقت المستخدم.
#    4) كاش الصور (image_cache/) — نفس البرومت لا يُولَّد مرتين.
#    5) 4 نسخ متوازية ببذور مختلفة (Generate 4 variants).
#    6) بوابة جودة تلقائية (image_qa_dz.py) قبل عرض أي صورة.
#    7) كل نص عربي يُحوَّل عبر prompt_architect_dz (هندسة أوامر عالمية).
#
# محرّكات OpenRouter و Gemini المباشر موجودة لكنها معطّلة/معلّمة بالأسباب الحقيقية.
# Created for: Karami — Djelfa Business Incubator (Decision 1275)

import io
import os
import re
import json
import time
import base64
import hashlib
import threading
import urllib.parse
import requests
from typing import Dict, List, Optional, Tuple
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CACHE_DIR = os.path.join(BASE_DIR, "image_cache")
CACHE_INDEX = os.path.join(BASE_DIR, "image_prompt_cache.json")
STATUS_FILE = os.path.join(BASE_DIR, "image_status.json")

_status_lock = threading.Lock()
_cache_lock = threading.Lock()


# ══════════════════════════════════════════════════════════════════════
# 0) البيئة (قراءة BOM-safe) + إخفاء المفاتيح
# ══════════════════════════════════════════════════════════════════════
def _load_env_key(key_name: str) -> str:
    key = os.environ.get(key_name, "")
    if key:
        return key
    try:
        env_path = os.path.join(BASE_DIR, ".env")
        if not os.path.exists(env_path):
            env_path = ".env"
        with open(env_path, "r", encoding="utf-8-sig") as f:
            for line in f:
                line = line.strip()
                if line.startswith(f"{key_name}="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    except Exception:
        pass
    return ""


def _mask(text: str) -> str:
    """يخفي المفاتيح داخل نص الخطأ قبل عرضه."""
    t = str(text or "")
    for name in ("HF_TOKEN", "GOOGLE_GEMINI_API_KEY", "OPENROUTER_API_KEY",
                 "REPLICATE_API_TOKEN", "CLOUDFLARE_API_TOKEN"):
        v = _load_env_key(name)
        if v and len(v) > 8:
            t = t.replace(v, v[:4] + "..." + v[-4:])
    return t


def _has_arabic(text: str) -> bool:
    """★ v25.22 — هل بقي حرف عربي في البرومت؟ (محركات FLUX لا تقرأ العربية)"""
    return bool(re.search(r"[\u0600-\u06FF]", str(text or "")))


# ══════════════════════════════════════════════════════════════════════
# 1) سجل المحركات
# ══════════════════════════════════════════════════════════════════════
ENGINES: Dict[str, Dict] = {
    # ── محركات Hugging Face Spaces (مجانية 100% — تحتاج HF_TOKEN فقط) ──
    "flux_mma": {
        "label": "🎨 FLUX (multimodalart)",
        "kind": "space",
        "space": "multimodalart/flux",
        "api_name": "/infer",
        "extra": {"randomize_seed": False},
        "cost_note": "مجاني 100% — سيرفر Hugging Face",
        "quality": "جيد جداً · ~20 ثانية",
        "free": True,
        "avg_time": 20,
        "timeout": 300,
        "order": 1,
    },
    "flux_schnell": {
        "label": "⚡ FLUX.1 Schnell",
        "kind": "space",
        "space": "black-forest-labs/FLUX.1-schnell",
        "api_name": "/infer",
        "extra": {"randomize_seed": False, "num_inference_steps": 4},
        "cost_note": "مجاني 100% — سيرفر Hugging Face",
        "quality": "جيد جداً · ~30 ثانية",
        "free": True,
        "avg_time": 30,
        "timeout": 360,
        "order": 2,
    },
    "dzfree": {
        "label": "🆓 DZ-Free (Pollinations)",
        "kind": "pollinations",
        "cost_note": "مجاني 100% — صورة واحدة كل 45 ثانية لكل جهاز",
        "quality": "جيد · بلا مفتاح",
        "free": True,
        "avg_time": 10,
        "timeout": 120,
        "order": 80,   # ★ v25.65 — كان 3: يفشل فعلياً ويهدر 5–38ث قبل FLUX
    },
    "zimage_turbo": {
        "label": "🌀 Z-Image Turbo",
        "kind": "space",
        "space": "Tongyi-MAI/Z-Image-Turbo",
        "api_name": "/generate",
        "extra": {"steps": 8, "shift": 3.0, "random_seed": False, "gallery_images": []},
        "uses_resolution": True,
        "cost_note": "مجاني 100% — سيرفر Hugging Face",
        "quality": "جيد · غير مستقر أحياناً",
        "free": True,
        "avg_time": 70,
        "timeout": 300,
        "order": 4,
    },
    "flux_dev": {
        "label": "💎 FLUX.1 Dev (أعلى جودة)",
        "kind": "space",
        "space": "black-forest-labs/FLUX.1-dev",
        "api_name": "/infer",
        "extra": {"randomize_seed": False, "num_inference_steps": 28, "guidance_scale": 3.5},
        "cost_note": "مجاني 100% — سيرفر Hugging Face",
        "quality": "الأعلى جودة · ~2 دقيقة",
        "free": True,
        "avg_time": 130,
        "timeout": 420,
        "order": 5,
    },
    "gemini_direct": {
        "label": "🖼️ Gemini مباشر",
        "kind": "gemini",
        "models": ["gemini-3.1-flash-image", "gemini-3-pro-image", "gemini-2.5-flash-image"],
        "cost_note": "مجاني — حصة Google اليومية",
        "quality": "ألوان دقيقة + تفاصيل عالية",
        "free": True,
        "avg_time": 25,
        "timeout": 200,
        "order": 81,   # ★ v25.65 — كان 6: يرجع فشلاً دائماً بمفتاح Gemini المجاني الحالي
    },
    # ── محركات مدفوعة (معطّلة حالياً بسبب رصيد 0) ──
    "nano-banana": {
        "label": "🍌 Nano-banana",
        "kind": "openrouter",
        "model_id": "google/gemini-2.5-flash-image",
        "cost_note": "~$0.04/صورة",
        "quality": "سريع وجيد",
        "free": False,
        "avg_time": 20,
        "timeout": 200,
        "order": 90,
        "disabled_reason": "رصيد OpenRouter = 0 دولار — اشحن من openrouter.ai/settings/credits",
    },
    "nano-banana-pro": {
        "label": "🍌✨ Nano-banana Pro",
        "kind": "openrouter",
        "model_id": "google/gemini-2.5-flash-image-preview",
        "cost_note": "~$0.13/صورة",
        "quality": "جودة عالية",
        "free": False,
        "avg_time": 30,
        "timeout": 240,
        "order": 91,
        "disabled_reason": "رصيد OpenRouter = 0 دولار — اشحن من openrouter.ai/settings/credits",
    },
    "gpt-image-2": {
        "label": "🖼️ GPT IMAGE 2",
        "kind": "openrouter",
        "model_id": "openai/gpt-image-1",
        "cost_note": "~$0.04/صورة",
        "quality": "دقة تفاصيل عالية",
        "free": False,
        "avg_time": 40,
        "timeout": 240,
        "order": 92,
        "disabled_reason": "رصيد OpenRouter = 0 دولار — اشحن من openrouter.ai/settings/credits",
    },
}

# اسم أنيق للمحرك الأول (للتوافق مع الإصدارات السابقة)
ENGINES["flux_mma"]["label"] = "🎨 FLUX (multimodalart)"

# سلسلة المحركات المجانية (بالترتيب) — ★ v25.65: المُثبت عمله أولاً، والميت آخراً
FREE_CHAIN: List[str] = ["flux_mma", "flux_schnell", "zimage_turbo", "flux_dev",
                          "gemini_direct", "dzfree"]

# المحركات المجانية التي تدعم توليد عدة نسخ دفعة واحدة
PARALLEL_OK_ENGINES = {"flux_mma", "flux_schnell", "flux_dev", "zimage_turbo"}


def _engine_label(engine: str) -> str:
    return ENGINES.get(engine, {}).get("label", engine)


def engine_keys(include_disabled: bool = True) -> List[str]:
    out = []
    for k, v in ENGINES.items():
        if not include_disabled and v.get("disabled_reason"):
            continue
        out.append(k)
    return sorted(out, key=lambda k: ENGINES[k].get("order", 50))


# ══════════════════════════════════════════════════════════════════════
# 2) قاطع الأعطال (Circuit Breaker) — ملف image_status.json
# ══════════════════════════════════════════════════════════════════════
def _load_status() -> Dict:
    try:
        with open(STATUS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict):
                data.setdefault("engines", {})
                return data
    except Exception:
        pass
    return {"engines": {}}


def _save_status(data: Dict) -> None:
    try:
        with open(STATUS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def engine_blocked(engine: str) -> Tuple[bool, str]:
    """هل المحرك معطّل مؤقتاً؟ يعيد (محجوب، السبب)."""
    if (ENGINES.get(engine) or {}).get("kind") == "space":
        q_blocked, q_left = hf_quota_blocked()
        if q_blocked:
            return True, (f"حصة GPU المجانية عند Hugging Face منتهية — تتجدد بعد نحو {_fmt_secs(q_left)} "
                          f"(≈5 دقائق يومياً لكل الحساب).")
    st = _load_status()
    rec = (st.get("engines") or {}).get(engine) or {}
    until = float(rec.get("cooldown_until") or 0)
    if until > time.time():
        left = int(until - time.time())
        return True, f"معطّل مؤقتاً بعد إخفاقات متكرّرة ({left} ثانية). السبب: {rec.get('last_error', '')[:120]}"
    return False, ""


def _record_fail(engine: str, error: str) -> None:
    with _status_lock:
        st = _load_status()
        rec = (st.get("engines") or {}).get(engine) or {"fails": 0}
        rec["fails"] = int(rec.get("fails", 0)) + 1
        rec["last_error"] = str(error)[:400]
        rec["last_fail"] = int(time.time())
        if rec["fails"] >= 2:
            rec["cooldown_until"] = int(time.time()) + 600   # 10 دقائق
            rec["fails"] = 0
        st.setdefault("engines", {})[engine] = rec
        _save_status(st)


def _record_ok(engine: str) -> None:
    with _status_lock:
        st = _load_status()
        rec = (st.get("engines") or {}).get(engine) or {}
        rec["fails"] = 0
        rec["cooldown_until"] = 0
        rec["last_ok"] = int(time.time())
        rec.pop("last_error", None)
        st.setdefault("engines", {})[engine] = rec
        _save_status(st)


def reset_status() -> None:
    """مسح حالة المحركات (زر «إعادة ضبط المحركات»)."""
    with _status_lock:
        _save_status({"engines": {}})


# ── حصة GPU عند Hugging Face: مشتركة بين كل سيرفرات Spaces لنفس الحساب ──
HF_QUOTA_KEY = "_hf_quota"
QUOTA_MARK = "انتهت حصة GPU"


def _fmt_secs(sec: int) -> str:
    sec = max(0, int(sec))
    h, rem = divmod(sec, 3600)
    m, _ = divmod(rem, 60)
    if h:
        return f"{h} ساعة و{m} دقيقة" if m else f"{h} ساعة"
    if m:
        return f"{m} دقيقة"
    return f"{sec} ثانية"


def _parse_quota_seconds(err: str) -> int:
    """يستخرج مدة الانتظار من رسالة ZeroGPU (Try again in 0:12:34)."""
    t = str(err or "")
    m = re.search(r"try again in\s*(\d+):(\d{1,2}):(\d{1,2})", t, flags=re.IGNORECASE)
    if m:
        return min(int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3)), 21600)
    m = re.search(r"try again in\s*(\d+)\s*(hour|minute|second)", t, flags=re.IGNORECASE)
    if m:
        unit = {"hour": 3600, "minute": 60, "second": 1}[m.group(2).lower()]
        return min(int(m.group(1)) * unit, 21600)
    if re.search(r"\d+s requested vs\.?\s*\d+s left", t, flags=re.IGNORECASE):
        return 600
    return 1800


def _is_quota_text(err: str) -> bool:
    low = str(err or "").lower()
    return ("quota" in low or "zerogpu" in low or "exceeded your" in low
            or ("gpu" in low and "limit" in low))


def _hf_quota_set(seconds: int, msg: str = "") -> None:
    with _status_lock:
        st = _load_status()
        st.setdefault("engines", {})[HF_QUOTA_KEY] = {
            "cooldown_until": int(time.time()) + max(60, int(seconds)),
            "last_error": str(msg)[:300],
        }
        _save_status(st)


def hf_quota_blocked() -> Tuple[bool, int]:
    """هل حصة HF منتهية الآن؟ يعيد (محجوب، الثواني المتبقية)."""
    rec = (_load_status().get("engines") or {}).get(HF_QUOTA_KEY) or {}
    until = float(rec.get("cooldown_until") or 0)
    if until > time.time():
        return True, int(until - time.time())
    return False, 0


# ══════════════════════════════════════════════════════════════════════
# 3) كاش الصور
# ══════════════════════════════════════════════════════════════════════
def _cache_key(prompt: str, engine: str, width: int, height: int, seed: int) -> str:
    raw = f"{engine}|{prompt}|{width}x{height}|{seed}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:24]


def _cache_get(key: str, max_age_days: int = 7) -> Optional[str]:
    try:
        with open(CACHE_INDEX, "r", encoding="utf-8") as f:
            idx = json.load(f)
    except Exception:
        return None
    rec = idx.get(key)
    if not rec:
        return None
    path = rec.get("file") or ""
    if not path or not os.path.exists(path):
        return None
    age_days = (time.time() - float(rec.get("created", 0))) / 86400.0
    if age_days > max_age_days:
        return None
    return path


def _cache_put(key: str, path: str, engine: str, prompt: str) -> None:
    with _cache_lock:
        try:
            os.makedirs(CACHE_DIR, exist_ok=True)
            idx = {}
            if os.path.exists(CACHE_INDEX):
                with open(CACHE_INDEX, "r", encoding="utf-8") as f:
                    idx = json.load(f)
            idx[key] = {"file": path, "created": int(time.time()), "engine": engine,
                        "prompt": prompt[:400]}
            # تنظيف السجل من القديم
            if len(idx) > 300:
                items = sorted(idx.items(), key=lambda kv: kv[1].get("created", 0))
                for k, _v in items[:100]:
                    idx.pop(k, None)
            with open(CACHE_INDEX, "w", encoding="utf-8") as f:
                json.dump(idx, f, ensure_ascii=False, indent=2)
        except Exception:
            pass


# ══════════════════════════════════════════════════════════════════════
# 4) أدوات Hugging Face Spaces
# ══════════════════════════════════════════════════════════════════════
_ep_cache: Dict[str, Dict] = {}
_ep_lock = threading.Lock()


def _hf_client(space: str):
    from gradio_client import Client
    token = _load_env_key("HF_TOKEN")
    try:
        return Client(space, token=token, verbose=False) if token else Client(space, verbose=False)
    except TypeError:
        return Client(space, hf_token=token, verbose=False)


def _endpoints(space: str, client) -> Dict:
    """معلومات نقاط الاتصال (مع كاش)."""
    with _ep_lock:
        if space in _ep_cache:
            return _ep_cache[space]
    info: Dict = {}
    try:
        data = client.view_api(return_format="dict", print_info=False)
        info = data.get("named_endpoints", {}) or {}
    except Exception:
        info = {}
    with _ep_lock:
        _ep_cache[space] = info
    return info


def _fill_params(space: str, client, api_name: str, overrides: Dict) -> Dict:
    """يبني المعاملات حسب ما يطلبه الـ Space فعلاً (يتأقلم مع تغيّر نسخته)."""
    try:
        eps = _endpoints(space, client)
        params = (eps.get(api_name) or {}).get("parameters", []) or []
        if not params:
            return dict(overrides)
        kwargs = {}
        for p in params:
            n = p.get("parameter_name") or p.get("label")
            if n in overrides:
                kwargs[n] = overrides[n]
            elif p.get("parameter_has_default"):
                kwargs[n] = p.get("parameter_default")
        # لا نُمرّر معاملات غير معروفة ⇒ نُسقط unknowns
        return kwargs
    except Exception:
        return dict(overrides)


def _collect_candidates(obj) -> List[Dict]:
    """يجمع كل ملفات/روابط الصورة من أي شكل يُعيده gradio."""
    out: List[Dict] = []
    if obj is None:
        return out
    if isinstance(obj, str):
        out.append({"path": obj})
        return out
    if isinstance(obj, dict):
        if any(k in obj for k in ("path", "url", "name")):
            out.append(obj)
        for k in ("image", "images", "gallery", "output", "output_0", "result", "generated"):
            if k in obj:
                out.extend(_collect_candidates(obj.get(k)))
        return out
    if isinstance(obj, (list, tuple)):
        for it in obj:
            out.extend(_collect_candidates(it))
        return out
    return out


def _resolve_candidate(obj) -> Optional[Dict]:
    """يحوّل ناتج gradio إلى {kind: file|b64|url, ...}"""
    for c in _collect_candidates(obj):
        p = c.get("path")
        u = c.get("url")
        if isinstance(p, str) and os.path.exists(p):
            return {"kind": "file", "path": p}
        if isinstance(u, str) and u.startswith("data:"):
            return {"kind": "b64", "data": u}
        if isinstance(u, str) and u.startswith("http"):
            return {"kind": "url", "url": u}
        if isinstance(p, str) and p.startswith("data:"):
            return {"kind": "b64", "data": p}
    return None


def _resolution_label(width: int, height: int) -> str:
    """صيغة نسبة الاختيار في Z-Image (مثل «1024x1024 ( 1:1 )»)."""
    def gcd(a, b):
        while b:
            a, b = b, a % b
        return a or 1
    g = gcd(int(width), int(height))
    return f"{int(width)}x{int(height)} ( {int(width)//g}:{int(height)//g} )"


def _friendly_space_error(err: str) -> str:
    low = (err or "").lower()
    if "config_error" in low or "invalid state" in low:
        return "السيرفر معطّل عند Hugging Face (ليس خطأً عندك)."
    if _is_quota_text(err):
        secs = _parse_quota_seconds(err)
        _hf_quota_set(secs, err)
        return (f"{QUOTA_MARK} المجانية عند Hugging Face (≈5 دقائق يومياً لكل الحساب، مشتركة بين كل السيرفرات). "
                f"تتجدد بعد نحو {_fmt_secs(secs)}.")
    if "401" in low or "unauthorized" in low or "invalid token" in low or "gated" in low:
        return "HF_TOKEN غير صالح أو السيرفر محجوب (gated). أنشئ حساباً مجانياً على huggingface.co."
    if "queue" in low or "busy" in low or "too many" in low:
        return "السيرفر مزدحم الآن — أعد المحاولة بعد دقائق."
    if "timed out" in low or "timeout" in low:
        return "انتهت المهلة قبل اكتمال التوليد — أعد المحاولة."
    if "nameerror" in low or "apperror" in low:
        return "السيرفر عليه خطأ تقني مؤقت (AppError) — جرّب محركاً آخر."
    return _mask(err)[:280]


# ══════════════════════════════════════════════════════════════════════
# 5) توليد الصور — محركات Hugging Face Spaces
# ══════════════════════════════════════════════════════════════════════
def _gen_space(prompt: str, width: int, height: int, seed: int, cfg: Dict,
               engine_key: str) -> Dict:
    space = cfg.get("space", "")
    api_name = cfg.get("api_name", "/infer")
    if not _load_env_key("HF_TOKEN"):
        return {"success": False, "engine": engine_key,
                "error": "لا يوجد HF_TOKEN في .env. أضف مفتاحاً مجانياً من huggingface.co/settings/tokens "
                         "لتفعيل محركات FLUX المجانية (بلا تكلفة)."}
    try:
        from gradio_client import Client  # noqa: F401
    except Exception:
        return {"success": False, "engine": engine_key,
                "error": "مكتبة gradio_client غير مثبّتة — ثبّتها: pip install gradio_client"}
    try:
        client = _hf_client(space)
    except Exception as e:
        return {"success": False, "engine": engine_key,
                "error": _friendly_space_error(f"تعذّر فتح السيرفر {space}: {e}")}

    overrides: Dict = {"prompt": prompt, "seed": int(seed)}
    overrides.update(cfg.get("extra", {}) or {})
    if cfg.get("uses_resolution"):
        overrides["resolution"] = _resolution_label(width, height)
    else:
        overrides["width"] = int(width)
        overrides["height"] = int(height)

    kwargs = _fill_params(space, client, api_name, overrides)
    if "prompt" not in kwargs:
        kwargs["prompt"] = prompt

    try:
        job = client.submit(api_name=api_name, **kwargs)
        try:
            res = job.result(timeout=int(cfg.get("timeout", 300)))
        except Exception:
            try:
                job.cancel()
            except Exception:
                pass
            raise
    except Exception as e:
        msg = str(e)
        # معامل غير معروف في هذه النسخة ⇒ نعيد المحاولة بأقل معاملات ممكنة
        if ("unexpected" in msg.lower() or "invalid" in msg.lower()
                or "argument" in msg.lower()) and len(kwargs) > 2:
            minimal = {"prompt": prompt}
            if "seed" in kwargs:
                minimal["seed"] = int(seed)
            try:
                job = client.submit(api_name=api_name, **minimal)
                res = job.result(timeout=int(cfg.get("timeout", 300)))
            except Exception as e2:
                return {"success": False, "engine": engine_key,
                        "error": _friendly_space_error(str(e2))}
        else:
            return {"success": False, "engine": engine_key,
                    "error": _friendly_space_error(msg)}

    cand = _resolve_candidate(res)
    if not cand:
        return {"success": False, "engine": engine_key,
                "error": "لم يُرجع السيرفر ملف صورة (ناتج غير متوقّع)."}
    return {"success": True, "engine": engine_key, "engine_label": cfg.get("label", engine_key),
            "cost_note": cfg.get("cost_note", ""), "free": True,
            "space": space, "seed": int(seed), **_cand_to_result(cand)}


def _cand_to_result(cand: Dict) -> Dict:
    if cand.get("kind") == "file":
        return {"image_url": cand["path"], "is_base64": False, "local_path": cand["path"]}
    if cand.get("kind") == "b64":
        return {"image_url": cand["data"], "is_base64": True}
    return {"image_url": cand.get("url", ""), "is_base64": False}


# ══════════════════════════════════════════════════════════════════════
# 6) توليد الصور — Pollinations (مجاني بلا مفتاح)
# ══════════════════════════════════════════════════════════════════════
def _parse_retry_seconds(body: str) -> int:
    m = re.search(r"retry after\s*(\d+)\s*s", body or "", flags=re.IGNORECASE)
    if m:
        return int(m.group(1))
    m = re.search(r"every\s*(\d+)\s*second", body or "", flags=re.IGNORECASE)
    if m:
        return int(m.group(1))
    return 0


def _gen_pollinations(prompt: str, width: int, height: int, seed: int, cfg: Dict,
                      engine_key: str) -> Dict:
    """Pollinations.ai — مجاني بلا مفتاح (صورة واحدة كل 45 ثانية لكل IP)."""
    encoded = urllib.parse.quote(prompt, safe="")
    url = (f"https://image.pollinations.ai/prompt/{encoded}"
           f"?width={int(width)}&height={int(height)}&seed={int(seed)}"
           f"&nologo=true&enhance=false&model=flux&safe=true")
    waited = False
    last_err = ""
    for attempt in (1, 2):
        try:
            resp = requests.get(url, timeout=int(cfg.get("timeout", 120)))
            if resp.status_code in (402, 429, 503):
                secs = _parse_retry_seconds(resp.text)
                txt = (resp.text or "")[:160]
                last_err = f"الخدمة المجانية مشغولة ({resp.status_code}): {txt}"
                if attempt == 1 and secs and secs <= 70:
                    waited = True
                    time.sleep(min(secs + 3, 70))
                    continue
                return {"success": False, "engine": engine_key, "error": last_err}
            if resp.status_code != 200 or len(resp.content) < 1000:
                return {"success": False, "engine": engine_key,
                        "error": f"Pollinations ردّ {resp.status_code} — أعد المحاولة."}
            b64 = base64.b64encode(resp.content).decode("utf-8")
            return {"success": True, "engine": engine_key, "engine_label": cfg.get("label", engine_key),
                    "image_url": f"data:image/jpeg;base64,{b64}", "is_base64": True,
                    "cost_note": cfg.get("cost_note", ""), "free": True,
                    "waited_for_limit": waited, "seed": int(seed)}
        except requests.exceptions.Timeout:
            return {"success": False, "engine": engine_key,
                    "error": "انتهت مهلة تحميل الصورة المجانية — أعد المحاولة."}
        except Exception as e:
            return {"success": False, "engine": engine_key, "error": _mask(str(e))[:200]}
    return {"success": False, "engine": engine_key, "error": last_err or "الخدمة المجانية مشغولة."}


# ══════════════════════════════════════════════════════════════════════
# 7) توليد الصور — Google Gemini مباشر (يحتاج مفتاحاً)
# ══════════════════════════════════════════════════════════════════════
def _gen_gemini(prompt: str, width: int, height: int, seed: int, cfg: Dict,
                engine_key: str) -> Dict:
    api_key = _load_env_key("GOOGLE_GEMINI_API_KEY")
    if not api_key:
        return {"success": False, "engine": engine_key,
                "error": "مفتاح GOOGLE_GEMINI_API_KEY غير موجود في .env"}
    sized = f"{prompt} — aspect ratio {width}x{height}, highly detailed, professional render"
    last_err = ""
    for m in (cfg.get("models") or ["gemini-3.1-flash-image"]):
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent"
        body = {"contents": [{"parts": [{"text": sized}]}],
                "generationConfig": {"responseModalities": ["IMAGE", "TEXT"]}}
        try:
            resp = requests.post(url, params={"key": api_key}, json=body,
                                 timeout=int(cfg.get("timeout", 200)))
            if resp.status_code == 429:
                last_err = "⏳ حصة Google اليومية للصور انتهت (429) — جرّب بعد قليلاً."
                continue
            if resp.status_code == 404:
                last_err = f"النموذج {m} غير متاح — جرّب محركاً آخر."
                continue
            if resp.status_code != 200:
                last_err = f"Gemini {resp.status_code}: {resp.text[:160]}"
                continue
            data = resp.json()
            parts = (((data.get("candidates") or [{}])[0].get("content") or {}).get("parts") or [])
            for p in parts:
                idata = p.get("inlineData") or p.get("inline_data")
                if not idata:
                    continue
                raw = base64.b64decode(idata["data"])
                mime = idata.get("mimeType", "image/png")
                b64 = base64.b64encode(raw).decode("utf-8")
                return {"success": True, "engine": engine_key, "engine_label": cfg.get("label", engine_key),
                        "image_url": f"data:{mime};base64,{b64}", "is_base64": True,
                        "cost_note": cfg.get("cost_note", ""), "free": True, "model": m}
            last_err = "لم يُرجع Gemini صورة — جرّب محركاً آخر."
        except requests.exceptions.Timeout:
            last_err = "انتهت مهلة اتصال Gemini."
        except Exception as e:
            last_err = _mask(str(e))[:200]
    return {"success": False, "engine": engine_key, "error": last_err or "فشل توليد الصورة عبر Gemini."}


# ══════════════════════════════════════════════════════════════════════
# 8) توليد الصور — OpenRouter (مدفوع)
# ══════════════════════════════════════════════════════════════════════
def _gen_openrouter(prompt: str, width: int, height: int, seed: int, cfg: Dict,
                     engine_key: str) -> Dict:
    api_key = _load_env_key("OPENROUTER_API_KEY")
    if not api_key:
        return {"success": False, "engine": engine_key,
                "error": "مفتاح OPENROUTER_API_KEY غير موجود في .env"}
    sized = f"{prompt} — aspect ratio {width}x{height}"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json",
               "HTTP-Referer": "https://dz-retrofit.local", "X-Title": "DZ-RetroFit Image Studio"}
    payload = {"model": cfg.get("model_id", "google/gemini-2.5-flash-image"),
               "messages": [{"role": "user", "content": sized}],
               "modalities": ["image", "text"]}
    try:
        resp = requests.post("https://openrouter.ai/api/v1/chat/completions",
                             headers=headers, json=payload,
                             timeout=int(cfg.get("timeout", 200)))
        if resp.status_code == 402:
            return {"success": False, "engine": engine_key,
                    "error": "💳 رصيد OpenRouter = 0 دولار — المحرك مدفوع. استعمل المحركات المجانية "
                             "أو اشحن من openrouter.ai/settings/credits."}
        if resp.status_code != 200:
            return {"success": False, "engine": engine_key,
                    "error": f"OpenRouter {resp.status_code}: {resp.text[:200]}"}
        message = (resp.json().get("choices") or [{}])[0].get("message") or {}
        images = message.get("images") or []
        if not images:
            return {"success": False, "engine": engine_key,
                    "error": "النموذج لم يُعِد صورة — جرّب محركاً آخر."}
        url = ((images[0] or {}).get("image_url") or {}).get("url", "")
        if not url:
            return {"success": False, "engine": engine_key, "error": "صورة غير صالحة من OpenRouter."}
        return {"success": True, "engine": engine_key, "engine_label": cfg.get("label", engine_key),
                "image_url": url, "is_base64": url.startswith("data:"),
                "cost_note": cfg.get("cost_note", ""), "free": False}
    except requests.exceptions.Timeout:
        return {"success": False, "engine": engine_key, "error": "انتهت مهلة OpenRouter (3 دقائق)."}
    except Exception as e:
        return {"success": False, "engine": engine_key, "error": _mask(str(e))[:200]}


# ══════════════════════════════════════════════════════════════════════
# 9) الموجّه العام (Router)
# ══════════════════════════════════════════════════════════════════════
def _run_engine(engine: str, prompt: str, width: int, height: int, seed: int) -> Dict:
    cfg = ENGINES.get(engine)
    if not cfg:
        return {"success": False, "engine": engine, "error": f"محرك غير معروف: {engine}"}
    if cfg.get("disabled_reason"):
        return {"success": False, "engine": engine, "error": cfg["disabled_reason"]}
    blocked, reason = engine_blocked(engine)
    if blocked:
        return {"success": False, "engine": engine, "error": reason}
    try:
        if cfg.get("kind") == "space":
            res = _gen_space(prompt, width, height, seed, cfg, engine)
        elif cfg.get("kind") == "pollinations":
            res = _gen_pollinations(prompt, width, height, seed, cfg, engine)
        elif cfg.get("kind") == "gemini":
            res = _gen_gemini(prompt, width, height, seed, cfg, engine)
        elif cfg.get("kind") == "openrouter":
            res = _gen_openrouter(prompt, width, height, seed, cfg, engine)
        else:
            res = {"success": False, "engine": engine, "error": "نوع محرك غير معروف."}
    except Exception as e:
        res = {"success": False, "engine": engine, "error": _mask(str(e))[:250]}
    if res.get("success"):
        _record_ok(engine)
    elif QUOTA_MARK in str(res.get("error", "")):
        pass   # حصة الحساب منتهية: سُجّلت عالمياً، ولا نحسبها عطلاً في هذا المحرك
    else:
        _record_fail(engine, res.get("error", ""))
    return res


def _apply_qa(res: Dict, mode: str = "auto") -> Dict:
    """يفحص الصورة المولَّدة (بوابة الجودة) ويرفق الحكم بالنتيجة."""
    try:
        import image_qa_dz as qa
    except Exception:
        return res
    try:
        if res.get("is_base64") and str(res.get("image_url", "")).startswith("data:"):
            raw = base64.b64decode(res["image_url"].split(",", 1)[1])
            report = qa.check(data=raw, mode=mode)
        elif res.get("local_path"):
            report = qa.check(path=res["local_path"], mode=mode)
        else:
            return res
        res["qa"] = report
        res["qa_summary"] = qa.summary_line(report)
    except Exception:
        pass
    return res


def _architect_prompt(prompt: str, mode: str, style_extra: str, width: int, height: int,
                      use_ai: bool) -> Tuple[str, Dict]:
    """يحوّل النص العربي إلى برومت عالمي (هندسة أوامر). يعيد (البرومت، الخطة)."""
    try:
        import prompt_architect_dz as pa
    except Exception:
        return prompt, {}
    try:
        plan = pa.architect(prompt, mode=mode, style_extra=style_extra,
                             width=width, height=height, use_ai=use_ai)
        # ★ v25.22 — لا نُعيد النص العربي الأصلي حين يمنع المعماري التوليد
        if plan.get("blocked"):
            return "", plan
        return str(plan.get("prompt") or prompt), plan
    except Exception:
        return prompt, {}


def _prepare_prompt(prompt: str, mode: str, style_extra: str, width: int, height: int,
                    use_ai: bool, prompt_ready: bool = False) -> Tuple[str, Dict]:
    """يجهّز البرومت: تلخيص JSON/الطويل ← هندسة أوامر للعربي. prompt_ready ⇒ يُترك كما هو."""
    text = str(prompt or "").strip()
    if prompt_ready:
        return text, {}
    plan: Dict = {}
    try:
        import image_templates_dz as tpl
        if tpl.looks_structured(text):
            text = tpl.compress_prompt(text, 70)
            plan["notes_ar"] = ["تم تلخيص البرومت الطويل/JSON تلقائياً (FLUX يفهم الوصف القصير أفضل)."]
    except Exception:
        pass
    try:
        import prompt_architect_dz as pa
        if pa._has_arabic(text):
            text, arch_plan = _architect_prompt(text, mode, style_extra, width, height, use_ai)
            if arch_plan:
                notes = list(plan.get("notes_ar") or [])
                plan = dict(arch_plan)
                if notes:
                    plan["notes_ar"] = notes + list(plan.get("notes_ar") or [])
    except Exception:
        pass
    return text, plan


def generate_image_unified(prompt: str, engine: str = "flux_mma",
                            width: int = 1024, height: int = 1024,
                            auto_fallback: bool = True,
                            seed: Optional[int] = None,
                            use_cache: bool = True,
                            mode: str = "auto",
                            style_extra: str = "",
                            use_ai_prompt: bool = False,
                            apply_qa: bool = True,
                            prompt_ready: bool = False) -> Dict:
    """الواجهة الموحّدة لتوليد الصور (متوافقة مع dz_model_team و dz_worker).

    engine: 'flux_mma' | 'flux_schnell' | 'flux_dev' | 'zimage_turbo' | 'dzfree'
            | 'gemini_direct' | 'nano-banana' | 'gpt-image-2'
    """
    if not prompt or len(str(prompt).strip()) < 3:
        return {"success": False, "error": "اكتب وصفاً أوضح للصورة أولاً."}

    # ── تلخيص الطويل/JSON + النص العربي ⇒ هندسة أوامر عالمية ──
    final_prompt, plan = _prepare_prompt(prompt, mode, style_extra, width, height,
                                         use_ai_prompt, prompt_ready)

    # ★ v25.22 — حاجز أمان: محركات FLUX/Pollinations لا تقرأ العربية.
    #   بقاء العربية كان يجعل النموذج يتجاهل الموضوع ويتبع وصفة الكاميرا ⇒ «صورة كاميرا».
    if final_prompt and _has_arabic(final_prompt):
        if (ENGINES.get(engine) or {}).get("kind") != "gemini":
            ar_words = re.findall(r"[\u0600-\u06FF][\u0600-\u06FF\s]*", final_prompt)[:6]
            return {"success": False, "engine": engine, "prompt_used": final_prompt,
                    "prompt_plan": plan, "arabic_left": [w.strip() for w in ar_words if w.strip()],
                    "error": ("البرومت يحتوي كلمات عربية ولم تُترجم (" + "، ".join(
                        [w.strip() for w in ar_words if w.strip()]) +
                        "). محرك «" + _engine_label(engine) + "» لا يقرأ العربية، وسيرسم شيئاً آخر. "
                        "اكتب الوصف بالإنجليزية أو فعّل «ترجمة وتحسين ذكي»، أو اختر محرك Gemini.")}

    if not final_prompt or len(str(final_prompt).strip()) < 3:
        return {"success": False, "engine": engine, "prompt_plan": plan,
                "error": (plan.get("blocked_reason")
                          or "تعذّر بناء برومت صالح من هذا الوصف — جرّب صياغة أوضح أو بالإنجليزية.")}

    seed = int(seed) if seed is not None else int(time.time() * 1000) % 2147483647

    # ── الكاش ──
    cache_key = _cache_key(final_prompt, engine, width, height, seed)
    if use_cache:
        hit = _cache_get(cache_key)
        if hit:
            res = {"success": True, "engine": engine, "engine_label": _engine_label(engine),
                   "image_url": hit, "is_base64": False, "local_path": hit,
                   "cost_note": ENGINES.get(engine, {}).get("cost_note", ""),
                   "free": ENGINES.get(engine, {}).get("free", True),
                   "from_cache": True, "prompt_used": final_prompt}
            return _apply_qa(res, mode) if apply_qa else res

    order = [engine]
    if auto_fallback:
        for e in FREE_CHAIN:
            if e not in order:
                order.append(e)

    runnable: List[str] = []
    skip_note = ""
    for e in order:
        blocked, why = engine_blocked(e)
        if blocked or (ENGINES.get(e) or {}).get("disabled_reason"):
            if not skip_note and blocked:
                skip_note = why
            continue
        runnable.append(e)
    if not runnable:
        return {"success": False, "engine": engine, "tried": order, "prompt_used": final_prompt,
                "error": skip_note or "كل المحركات المتاحة معطّلة مؤقتاً — اضغط «إعادة ضبط المحركات» أو جرّب لاحقاً."}
    order = runnable

    errors: List[str] = []
    for e in order:
        res = _run_engine(e, final_prompt, width, height, seed)
        if res.get("success"):
            res["prompt_used"] = final_prompt
            if plan:
                res["prompt_plan"] = plan
            if e != engine:
                res["fallback_from"] = engine
                res["notice"] = (f"تعذّر «{_engine_label(engine)}» — تم التوليد تلقائياً عبر "
                                 f"«{res.get('engine_label', e)}»")
            if use_cache and res.get("local_path"):
                try:
                    _cache_put(cache_key, res["local_path"], e, final_prompt)
                except Exception:
                    pass
            return _apply_qa(res, mode) if apply_qa else res
        errors.append(f"{_engine_label(e)}: {res.get('error', 'فشل')}")
        # خطأ قاطع (رصيد/مفتاح) ⇒ لا نكمل السلسلة
        err_txt = str(res.get("error", ""))
        if "رصيد" in err_txt or "غير موجود في .env" in err_txt:
            break
    if skip_note:
        errors.insert(0, skip_note)
    return {"success": False, "error": " || ".join(errors[:4]), "engine": engine,
            "tried": order, "prompt_used": final_prompt}


def generate_variants(prompt: str, engine: str = "flux_mma",
                      width: int = 1024, height: int = 1024,
                      count: int = 4, base_seed: Optional[int] = None,
                      mode: str = "auto", style_extra: str = "",
                      use_ai_prompt: bool = False, prompt_ready: bool = False) -> Dict:
    """يولّد عدة نسخ (بذور مختلفة).

    v25.16: النسخة الأولى وحدها عبر generate_image_unified (كاش + احتياط تلقائي + جودة).
    بقية النسخ تُولَّد فقط إن نجحت الأولى بالمحرك المطلوب نفسه — حتى لا تُحرق الحصة المجانية.
    """
    count = max(1, min(int(count), 6))
    base = int(base_seed) if base_seed is not None else int(time.time() * 1000) % 2147483647
    final_prompt, plan = _prepare_prompt(prompt, mode, style_extra, width, height,
                                         use_ai_prompt, prompt_ready)
    seeds = [(base + i * 7919) % 2147483647 for i in range(count)]

    first = generate_image_unified(final_prompt, engine=engine, width=width, height=height,
                                   auto_fallback=True, seed=seeds[0], mode=mode,
                                   prompt_ready=True)
    if not first.get("success"):
        err = first.get("error", "فشل التوليد")
        return {"success": False, "engine": engine, "engine_label": _engine_label(engine),
                "results": [], "errors": [err], "notice": "",
                "prompt_used": final_prompt, "prompt_plan": plan, "error": err}

    first["index"] = 0
    first["seed"] = seeds[0]
    first["prompt_used"] = final_prompt
    results: List[Dict] = [first]
    errors: List[str] = []
    notice = str(first.get("notice", "") or "")
    used = first.get("engine", engine)

    if count > 1 and not first.get("fallback_from") and not first.get("from_cache"):
        rest = list(enumerate(seeds[1:], start=1))

        def _finish(i: int, r: Dict) -> None:
            r = _apply_qa(r, mode)
            r["index"] = i
            r["seed"] = seeds[i]
            r["prompt_used"] = final_prompt
            if r.get("success"):
                results.append(r)
            else:
                errors.append(f"نسخة {i + 1}: {r.get('error', 'فشل')}")

        if used in PARALLEL_OK_ENGINES:
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=min(len(rest), 3)) as ex:
                futures = [(i, ex.submit(_run_engine, used, final_prompt, width, height, sd))
                           for i, sd in rest]
                for i, fut in futures:
                    try:
                        r = fut.result(timeout=int(ENGINES.get(used, {}).get("timeout", 300)) + 60)
                    except Exception as e:
                        r = {"success": False, "engine": used, "error": str(e)[:150]}
                    _finish(i, r)
        else:
            for i, sd in rest:
                r = _run_engine(used, final_prompt, width, height, sd)
                _finish(i, r)
                if not r.get("success"):
                    break
        results.sort(key=lambda x: x.get("index", 0))

    return {
        "success": True,
        "engine": used,
        "engine_label": _engine_label(used),
        "results": results,
        "errors": errors[:4],
        "notice": notice,
        "prompt_used": final_prompt,
        "prompt_plan": plan,
        "error": "",
    }


# ══════════════════════════════════════════════════════════════════════
# 10) فحص الحالة الحيّة للمحركات
# ══════════════════════════════════════════════════════════════════════
def check_engine_health(engine: str) -> Dict:
    """فحص حيّ سريع لمحرك واحد ⇒ (ok, note)."""
    cfg = ENGINES.get(engine)
    if not cfg:
        return {"ok": False, "note": "محرك غير معروف"}
    if cfg.get("disabled_reason"):
        return {"ok": False, "note": cfg["disabled_reason"]}
    blocked, reason = engine_blocked(engine)
    if blocked:
        return {"ok": False, "note": reason}
    kind = cfg.get("kind")
    try:
        if kind == "space":
            space = cfg["space"]
            headers = {}
            tok = _load_env_key("HF_TOKEN")
            if tok:
                headers["Authorization"] = f"Bearer {tok}"
            r = requests.get(f"https://huggingface.co/api/spaces/{space}",
                             headers=headers, timeout=10)
            if r.status_code == 200:
                stage = str((r.json().get("runtime") or {}).get("stage", "")).upper()
                if stage == "RUNNING":
                    return {"ok": True, "note": "السيرفر يعمل الآن (RUNNING)"}
                if stage in ("CONFIG_ERROR", "BUILD_ERROR"):
                    return {"ok": False, "note": f"السيرفر معطّل ({stage}) — خطأ عندهم لا عندك"}
                return {"ok": False, "note": f"حالة السيرفر: {stage or 'غير معروفة'}"}
            if r.status_code == 404:
                return {"ok": False, "note": "السيرفر غير موجود (حُذف أو غُيّر اسمه)"}
            return {"ok": False, "note": f"تعذّر فحص السيرفر ({r.status_code})"}
        if kind == "pollinations":
            return {"ok": True, "note": "متاح بلا مفتاح (صورة واحدة كل 45 ثانية لكل جهاز)"}
        if kind == "gemini":
            if not _load_env_key("GOOGLE_GEMINI_API_KEY"):
                return {"ok": False, "note": "لا يوجد مفتاح GOOGLE_GEMINI_API_KEY في .env"}
            r = requests.get("https://generativelanguage.googleapis.com/v1beta/models",
                             params={"key": _load_env_key("GOOGLE_GEMINI_API_KEY")}, timeout=12)
            if r.status_code == 200:
                return {"ok": True, "note": "المفتاح صالح — حصة صور Google يومية"}
            return {"ok": False, "note": f"المفتاح رُفض ({r.status_code})"}
        if kind == "openrouter":
            if not _load_env_key("OPENROUTER_API_KEY"):
                return {"ok": False, "note": "لا يوجد مفتاح OPENROUTER_API_KEY في .env"}
            r = requests.get("https://openrouter.ai/api/v1/credits",
                             headers={"Authorization": f"Bearer {_load_env_key('OPENROUTER_API_KEY')}"},
                             timeout=12)
            if r.status_code == 200:
                d = (r.json().get("data") or {})
                total = float(d.get("total_credits") or 0)
                used = float(d.get("total_usage") or 0)
                left = total - used
                if left <= 0:
                    return {"ok": False, "note": "رصيد OpenRouter = 0 دولار"}
                return {"ok": True, "note": f"رصيد متاح: {left:.2f}$"}
            return {"ok": False, "note": f"تعذّر فحص الرصيد ({r.status_code})"}
    except Exception as e:
        return {"ok": False, "note": _mask(str(e))[:150]}
    return {"ok": False, "note": "غير معروف"}


def check_all_engines() -> Dict:
    """فحص كل المحركات (متسلسل — سريع)."""
    out = {}
    for k in ENGINES:
        out[k] = check_engine_health(k)
    return out


def get_image_studio_report() -> Dict:
    """حالة استوديو الصور — تُعرض في الواجهة."""
    engines = {}
    for k, v in ENGINES.items():
        blocked, reason = engine_blocked(k)
        status = "disabled" if v.get("disabled_reason") else ("blocked" if blocked else "ready")
        engines[k] = {
            "label": v.get("label", k),
            "cost_note": v.get("cost_note", ""),
            "quality": v.get("quality", ""),
            "free": bool(v.get("free")),
            "avg_time": v.get("avg_time", 30),
            "status": status,
            "status_note": v.get("disabled_reason", "") or reason,
        }
    return {
        "engines": engines,
        "openrouter": bool(_load_env_key("OPENROUTER_API_KEY")),
        "gemini": bool(_load_env_key("GOOGLE_GEMINI_API_KEY")),
        "hf_token": bool(_load_env_key("HF_TOKEN")),
        "hf_quota_blocked": hf_quota_blocked()[0],
        "hf_quota_left": hf_quota_blocked()[1],
        "free_note": "محركات FLUX المجانية (Hugging Face) تحتاج HF_TOKEN فقط — بلا أي تكلفة. "
                     "Pollinations بلا مفتاح لكنه يسمح صورة واحدة كل 45 ثانية لكل جهاز.",
    }


# ══════════════════════════════════════════════════════════════════════
# 11) إعدادات مشتركة (يستعملها الواجهة)
# ══════════════════════════════════════════════════════════════════════
STYLE_PRESETS: Dict[str, str] = {
    "بدون تنسيق": "",
    "📐 مخطط هندسي تقني": "technical engineering blueprint, precise line drawing, white drafting sheet, industrial design schematic, dimensions visible, CAD style",
    "🏭 تصميم صناعي واقعي": "photorealistic industrial product design, studio lighting, high detail, manufacturing prototype",
    "🎨 عرض تسويقي": "professional marketing product photo, dramatic lighting, premium advertising shot, clean background",
    "🧊 زجاجي/سايبر": "cyber glassmorphism render, dark obsidian background, gold accents, futuristic industrial concept, neon glow",
    "🏗️ تصوير معماري واقعي": "photorealistic architectural photography, natural daylight, high dynamic range, professional real estate quality",
    "📐 رسم إيزومتري": "isometric technical illustration, clean vector-like line art, engineering diagram conventions, uniform stroke weight",
    "📊 فني ثلاثي الأبعاد": "3D product render, octane-style path tracing, studio HDRI, soft shadows, physically accurate",
}

ASPECT_RATIOS: Dict[str, Tuple[int, int]] = {
    "مربع 1:1": (1024, 1024),
    "أفقي 16:9": (1280, 720),
    "عمودي 9:16": (720, 1280),
    "أفقي 4:3": (1024, 768),
    "عمودي 4:5": (896, 1120),
    "غلاف عريض 3:1": (1536, 512),
}

# أنواع الصور (تُستعمل في كشف نوع الصورة + أنماط الكاميرا)
IMAGE_MODES: Dict[str, str] = {
    "auto": "تلقائي (يكتشف بنفسه)",
    "product": "منتج صناعي / قطعة",
    "architecture": "تصوير معماري / ترميم مبنى",
    "blueprint": "مخطط هندسي تقني",
    "infrastructure": "بنية تحتية (جسر/طريق)",
    "marketing": "صورة تسويقية / إعلان",
    "interior": "تصميم داخلي",
}


def translate_prompt_for_image(prompt: str) -> str:
    """ترجمة/تنظيف سريعة للنص العربي (متوافق مع الإصدار السابق)."""
    try:
        import prompt_architect_dz as pa
        return pa.translate_prompt_for_image(prompt)
    except Exception:
        return str(prompt or "").strip()
