# -*- coding: utf-8 -*-
# modules_3d_engine_dz.py — DZ-RetroFit v25.14 — Unified 3D Multi-Engine (FIXED)
# ★ v25.14 (بعد مراجعة الفريق): ضمان الألوان صار صادقاً وآمناً:
#   - _glb_has_color: لا يعتبر «مادة بيضاء» أو UV لوناً — يفحص ألوان الرؤوس فعلياً (عيّنة)
#   - _glb_add_material: كتابة ذرّية (.tmp ثم os.replace) + بلا تحميل الـBIN في الذاكرة
#   - _ensure_vertex_colors: لا تلوين رمادي بصمت — ترجع False وتُسجّل السبب
#   - download_model: تنزيل متدفّق + اسم فريد + امتداد صحيح + تلوين يعمل أيضاً مع file://
# ★ v25.13: إصلاح «المجسم يظهر بلا ألوان» في المحرك المجاني:
#   - اختيار ملف GLB الذي يحمل الخامة فعلاً (لا أول ملف .glb يُعثر عليه)
#   - Hunyuan3D: تصدير المجسم مع خامة الصورة عبر /on_export_click (export_texture=True)
#   - شبكة أمان: لو رجع المجسم بلا أي لون → تلوين رؤوسه بألوان الصورة الأصلية
# ★ v25.12: Tripo3D انتقل إلى واجهة v3 الرسمية → texture+pbr (المجسم ملوّن لا أبيض) + تفاصيل أدق + رصيد 2000 لأول مفتاح
# ★ v25.11: المحركات المدفوعة (Tripo/Meshy/Replicate): رسائل خطأ واضحة + اختبار المفاتيح بدون رصيد + Replicate بنموذج حقيقي (firtoz/trellis) + سلسلة احتياط تلقائية
# ★ v25.10: سيرفرا TRELLIS القديمان معطّلان عند Hugging Face → فحص الحالة + بدائل (TRELLIS.2 / trellis-community / Hunyuan3D) + جودة قابلة للاختيار
# ★ v25.9:
#   - محرك مجاني جديد: TRELLIS عبر Hugging Face Space (بدون مفتاح، بدون كرت شاشة)
#   - إصلاح Tripo3D: العناوين القديمة /v1 استُبدلت بـ /v2/openapi وقراءة pbr_model/model
#   - إصلاح Meshy: حذف "وضع التجربة" الوهمي (كان يعيد رابط example.com)
#   - إصلاح Hunyuan3D/Replicate: حذف رقم النسخة الوهمي
#   - تنزيل ملف GLB محلياً + تحويل تلقائي إلى OBJ و STL (صيغ مجانية ومفتوحة)
#   - عارض GLB حقيقي داخل المنصة (model-viewer)
# Created for: Karami — Djelfa Business Incubator (Decision 1275)

import os
import sys
import time
import json
import base64
import shutil
import struct
import uuid
import requests
import subprocess
from typing import Dict, List, Optional, Callable
from datetime import datetime
from dataclasses import dataclass


# ── Environment Loader ──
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


def _mask(text: str) -> str:
    """إخفاء أي مفتاح يظهر في رسائل الخطأ."""
    out = str(text)
    for k in ("TRIPO3D_API_KEY", "MESHY_API_KEY", "REPLICATE_API_TOKEN", "HF_TOKEN"):
        v = _load_env_key(k)
        if v and len(v) > 8:
            out = out.replace(v, v[:4] + "****")
    return out


def _http_msg(e: Exception) -> str:
    """رسالة عربية واضحة لأخطاء الـ API (بدون كشف المفاتيح)."""
    resp = getattr(e, "response", None)
    code = getattr(resp, "status_code", None)
    body = ""
    try:
        body = (resp.text or "")[:200] if resp is not None else ""
    except Exception:
        pass
    hint = {401: "المفتاح غير صالح أو منتهٍ — انسخه كاملاً من موقع الخدمة.",
            402: "الرصيد لا يكفي — اشحن رصيد الحساب.",
            403: "غير مسموح: الخطة الحالية لا تتيح الـ API (مثلاً Meshy المجاني بلا API) أو الرصيد منتهٍ.",
            404: "العنوان/النموذج غير موجود — راجع اسم النموذج.",
            429: "تجاوزت الحد المسموح — انتظر دقيقة وأعد المحاولة."}.get(code, "")
    base = f"HTTP {code}: {hint}" if code and hint else (f"HTTP {code} {body}" if code else str(e))
    return _mask(base)


# ═══════════════════════════════════════════════════════════════
# TASK MANAGER
# ═══════════════════════════════════════════════════════════════
@dataclass
class Task3D:
    task_id: str
    engine: str
    model_name: str
    image_path: str
    status: str = "processing"
    created: str = ""
    model_url: str = ""
    stl_url: str = ""
    preview_url: str = ""
    progress: int = 0
    cost_usd: float = 0.0
    error: str = ""


class TaskManager:
    def __init__(self):
        self.tasks: Dict[str, Task3D] = {}

    def add_task(self, task_id: str, engine: str, model_name: str, image_path: str):
        self.tasks[task_id] = Task3D(task_id=task_id, engine=engine, model_name=model_name,
                                     image_path=image_path, created=datetime.now().isoformat())

    def get_task(self, task_id: str) -> Optional[Task3D]:
        return self.tasks.get(task_id)

    def update_task(self, task_id: str, **kwargs):
        if task_id in self.tasks:
            for k, v in kwargs.items():
                if hasattr(self.tasks[task_id], k):
                    setattr(self.tasks[task_id], k, v)

    def list_tasks(self) -> List[Task3D]:
        return list(self.tasks.values())


task_manager = TaskManager()


def _mime_for(path: str) -> str:
    ext = path.rsplit(".", 1)[-1].lower()
    return {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp"}.get(ext, "image/png")


def _ext_for(path: str) -> str:
    ext = path.rsplit(".", 1)[-1].lower()
    return "jpg" if ext == "jpeg" else (ext if ext in ("png", "jpg", "webp") else "png")


# ═══════════════════════════════════════════════════════════════
# ENGINE 1 (مجاني): سيرفرات Hugging Face — TRELLIS / TRELLIS.2 / Hunyuan3D
# ★ v25.10: سيرفرا microsoft/TRELLIS و JeffreyXiang/TRELLIS تعطّلا عند Hugging Face
#   (CONFIG_ERROR) فصارا يفشلان دائماً. الآن: يفحص حالة كل سيرفر أولاً، يتخطى المعطّل،
#   ويجرّب البدائل الشغّالة بالترتيب، ويتعرّف على واجهة كل سيرفر تلقائياً.
# ═══════════════════════════════════════════════════════════════
HF_SPACES_DEFAULT = [
    "trellis-community/TRELLIS",     # TRELLIS الأصلي — مجسم ملوّن (يحتاج حصة GPU)
    "microsoft/TRELLIS.2",           # الجيل الجديد — ملوّن (يحتاج حصة GPU)
    "tencent/Hunyuan3D-2",           # ★ v25.13: /generation_all بـ90ث فقط → يخرج ملوّناً للزوار
    "tencent/Hunyuan3D-2.1",         # أدق، لكن /generation_all يطلب 270ث (يتجاوز حد الزوار)
    "microsoft/TRELLIS",             # معطّل حالياً — يبقى في آخر القائمة إن أصلحه صاحبه
    "JeffreyXiang/TRELLIS",
]
_BAD_STAGES = ("CONFIG_ERROR", "BUILD_ERROR", "RUNTIME_ERROR", "NO_APP_FILE", "DELETING", "PAUSED", "NOT_FOUND")

QUALITY_PRESETS = {
    "fast":     {"steps": 8,  "simplify": 0.95, "tex": 1024, "res": "512",  "dec": 200000},
    "balanced": {"steps": 12, "simplify": 0.93, "tex": 2048, "res": "1024", "dec": 300000},
    "high":     {"steps": 20, "simplify": 0.90, "tex": 2048, "res": "1024", "dec": 500000},
}


def save_env_key(name: str, value: str) -> bool:
    """يحفظ/يحدّث سطراً NAME=value في ملف .env بجانب المنصة (بدون طباعة القيمة)."""
    try:
        base = os.path.dirname(os.path.abspath(__file__))
        path = os.path.join(base, ".env")
        lines = []
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                lines = f.read().splitlines()
        new, done = [], False
        for ln in lines:
            if ln.startswith(f"{name}="):
                new.append(f"{name}={value}")
                done = True
            else:
                new.append(ln)
        if not done:
            new.append(f"{name}={value}")
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(new) + "\n")
        os.environ[name] = value
        return True
    except Exception:
        return False


def _gradio_available() -> bool:
    try:
        import gradio_client  # noqa: F401
        return True
    except Exception:
        return False


def _hf_client(space: str):
    from gradio_client import Client
    token = _load_env_key("HF_TOKEN")
    if token:
        try:
            return Client(space, token=token)
        except TypeError:
            return Client(space, hf_token=token)
    return Client(space)


def _spaces_list() -> List[str]:
    custom = [s.strip() for s in _load_env_key("HF_TRELLIS_SPACE").replace(";", ",").split(",") if s.strip()]
    seen, out = set(), []
    for s in custom + HF_SPACES_DEFAULT:
        if s not in seen:
            seen.add(s)
            out.append(s)
    return out


def _space_stage(space: str, timeout: int = 8) -> str:
    """حالة السيرفر عند Hugging Face: RUNNING / CONFIG_ERROR / ... ('' = تعذّر الفحص)."""
    try:
        headers = {}
        tok = _load_env_key("HF_TOKEN")
        if tok:
            headers["Authorization"] = f"Bearer {tok}"
        r = requests.get(f"https://huggingface.co/api/spaces/{space}", headers=headers, timeout=timeout)
        if r.status_code == 200:
            return str((r.json().get("runtime") or {}).get("stage", "")).upper()
        if r.status_code == 404:
            return "NOT_FOUND"
    except Exception:
        pass
    return ""


def check_free_spaces() -> List[Dict]:
    """يفحص كل سيرفر مجاني ويعيد حالته (لزر «فحص السيرفرات» في الواجهة)."""
    out = []
    for s in _spaces_list():
        st_ = _space_stage(s)
        out.append({"space": s, "stage": st_ or "غير معروف", "ok": st_ == "RUNNING"})
    return out


def _first_path(obj) -> str:
    """يستخرج مسار ملف من أي شكل يعيده gradio (نص / قائمة / قاموس)."""
    if obj is None:
        return ""
    if isinstance(obj, str):
        return obj
    if isinstance(obj, dict):
        for k in ("path", "value", "name", "url"):
            if k in obj and obj[k]:
                return _first_path(obj[k])
        return ""
    if isinstance(obj, (list, tuple)):
        for it in obj:
            p = _first_path(it)
            if p:
                return p
    return ""


def _all_paths(obj) -> List[str]:
    out = []
    if isinstance(obj, (list, tuple)):
        for it in obj:
            out.extend(_all_paths(it))
    elif isinstance(obj, dict) and not any(k in obj for k in ("path", "value", "name", "url")):
        for v in obj.values():
            out.extend(_all_paths(v))
    else:
        p = _first_path(obj)
        if p:
            out.append(p)
    return out


def _endpoints(client) -> Dict:
    try:
        info = client.view_api(return_format="dict", print_info=False)
        return info.get("named_endpoints", {}) or {}
    except Exception:
        return {}


def _fill_params(client, api_name: str, overrides: Dict, eps: Optional[Dict] = None) -> Dict:
    """يبني معاملات الاستدعاء حسب ما يطلبه الـ Space فعلاً (يتأقلم مع تغيّر النسخة)."""
    try:
        eps = eps if eps is not None else _endpoints(client)
        params = (eps.get(api_name) or {}).get("parameters", [])
        if not params:
            return dict(overrides)
        kwargs = {}
        for p in params:
            n = p.get("parameter_name") or p.get("label")
            if n in overrides:
                kwargs[n] = overrides[n]
            elif p.get("parameter_has_default"):
                kwargs[n] = p.get("parameter_default")
        return kwargs
    except Exception:
        return dict(overrides)


def _friendly_hf_error(e: Exception) -> str:
    msg = _mask(e)
    low = msg.lower()
    if "config_error" in low or "invalid state" in low:
        return "السيرفر معطّل عند Hugging Face (ليس خطأً عندك)."
    if "quota" in low or "zerogpu" in low or "exceeded" in low:
        return ("انتهت حصة GPU المجانية (حدّ يومي للزوار بدون حساب). "
                "الحل: حساب مجاني في huggingface.co ثم ضع HF_TOKEN في الخانة أسفل، أو جرّب بعد ساعات.")
    if "401" in low or "unauthorized" in low or "invalid token" in low:
        return "HF_TOKEN غير صالح. تأكد من نسخه كاملاً من huggingface.co/settings/tokens."
    if "queue" in low or "busy" in low or "too many" in low:
        return "السيرفر مزدحم الآن. أعد المحاولة بعد دقائق."
    if "timed out" in low or "timeout" in low:
        return "انتهت المهلة قبل اكتمال التوليد. أعد المحاولة."
    return msg[:300]


def _wait_job(job, timeout: int, prog, p0: int, p1: int, label: str):
    """ينتظر مهمة gradio ويحدّث الشريط (مع رتبة الطابور إن وُجدت)."""
    t0 = time.time()
    while not job.done():
        el = time.time() - t0
        if el > timeout:
            try:
                job.cancel()
            except Exception:
                pass
            raise TimeoutError("timed out")
        q = ""
        try:
            rank = getattr(job.status(), "rank", None)
            if rank is not None:
                q = f" — دورك في الطابور: {int(rank) + 1}"
        except Exception:
            pass
        prog(int(p0 + (p1 - p0) * min(el / 150.0, 0.95)), f"{label}{q} ({int(el)}ث)")
        time.sleep(2)
    return job.result()


def _find_glb(res) -> str:
    for p in _all_paths(res):
        if isinstance(p, str) and p.lower().endswith(".glb") and os.path.exists(p):
            return p
    return ""


# ═══════════════════════════════════════════════════════════════
# ★ v25.13 — إصلاح «المجسم بلا ألوان»
#   السبب الحقيقي: بعض سيرفرات Hugging Face تُرجع mesh بلا خامة (materials=0)
#   وأسماءها مثل white_mesh.glb ⇒ الهندسة موجودة لكن بيضاء/رمادية في العارض.
# ═══════════════════════════════════════════════════════════════
def _glb_json(glb_path: str) -> Dict:
    """يقرأ كتلة JSON من ملف GLB (سريع — بلا تحميل الهندسة)."""
    try:
        with open(glb_path, "rb") as f:
            head = f.read(12)
            if len(head) < 12:
                return {}
            magic, _ver, _length = struct.unpack("<4sII", head)
            if magic != b"glTF":
                return {}
            for _ in range(4):
                hdr = f.read(8)
                if len(hdr) < 8:
                    break
                clen, ctype = struct.unpack("<I4s", hdr)
                data = f.read(clen)
                if ctype == b"JSON":
                    return json.loads(data.decode("utf-8", "ignore"))
            return {}
    except Exception:
        return {}


def _glb_chunks(glb_path: str) -> List[Dict]:
    """يعيد كتل GLB (النوع/الطول/إزاحة البيانات) بلا تحميل أي بيانات في الذاكرة."""
    out: List[Dict] = []
    try:
        with open(glb_path, "rb") as f:
            head = f.read(12)
            if len(head) < 12:
                return out
            magic, _ver, _length = struct.unpack("<4sII", head)
            if magic != b"glTF":
                return out
            pos = 12
            for _ in range(32):
                f.seek(pos)
                hdr = f.read(8)
                if len(hdr) < 8:
                    break
                clen, ctype = struct.unpack("<I4s", hdr)
                out.append({"type": ctype, "length": int(clen), "offset": pos + 8})
                pos += 8 + int(clen)
    except Exception:
        return []
    return out


def _glb_sample_vertex_colors(glb_path: str, max_bytes: int = 2 * 1024 * 1024):
    """يعيد عيّنة ألوان رؤوس (n,3) من COLOR_0، أو None إن تعذّر.
    يقرأ شريحة محدودة من الـBIN فقط (لا يحمّل الملف كاملاً) ويجمع حتى 3 أجزاء."""
    try:
        import numpy as np
    except Exception:
        return None
    gj = _glb_json(glb_path)
    if not gj:
        return None
    accs = gj.get("accessors") or []
    views = gj.get("bufferViews") or []
    nums = {5120: "i1", 5121: "u1", 5122: "i2", 5123: "u2", 5125: "u4", 5126: "f4"}
    ncomp = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
    bin_chunk = next((c for c in _glb_chunks(glb_path) if c["type"] == b"BIN\x00"), None)
    if not bin_chunk:
        return None
    samples = []
    for mesh in gj.get("meshes", []) or []:
        for pr in mesh.get("primitives", []) or []:
            if len(samples) >= 3:
                break
            ai = (pr.get("attributes") or {}).get("COLOR_0")
            if ai is None:
                continue
            try:
                acc = accs[int(ai)]
                bv = views[int(acc["bufferView"])]
            except Exception:
                continue
            dt = nums.get(int(acc.get("componentType") or 0))
            nc = ncomp.get(acc.get("type") or "", 0)
            if not dt or nc < 3:
                continue
            count = int(acc.get("count") or 0)
            if count <= 0:
                continue
            isz = np.dtype(dt).itemsize
            item = isz * nc
            stride = int(bv.get("byteStride") or item)
            start = (bin_chunk["offset"] + int(bv.get("byteOffset") or 0)
                     + int(acc.get("byteOffset") or 0))
            n_read = min(count, max(1, max_bytes // max(stride, 1)))
            try:
                with open(glb_path, "rb") as f:
                    f.seek(start)
                    buf = f.read(stride * n_read)
            except Exception:
                continue
            n_read = len(buf) // stride
            if n_read <= 0:
                continue
            raw = np.frombuffer(buf[:stride * n_read], dtype="u1").reshape(n_read, stride)[:, :item]
            vals = np.frombuffer(raw.tobytes(), dtype=dt).reshape(n_read, nc)
            if acc.get("normalized"):
                if dt == "u1":
                    vals = vals.astype("float32") / 255.0
                elif dt == "i1":
                    vals = np.clip(vals.astype("float32") / 127.0, 0.0, 1.0)
                elif dt == "u2":
                    vals = vals.astype("float32") / 65535.0
                elif dt == "i2":
                    vals = np.clip(vals.astype("float32") / 32767.0, 0.0, 1.0)
            vals = np.nan_to_num(vals[:, :3].astype("float32"))
            if float(vals.max()) > 1.5:          # ألوان 0..255 بلا normalized
                vals = vals / 255.0
            samples.append(np.clip(vals, 0.0, 1.0))
    if not samples:
        return None
    try:
        import numpy as np
        return np.concatenate(samples, axis=0)
    except Exception:
        return None


def _glb_spread(vals) -> float:
    """مقدار اختلاف الألوان: 0 = لون واحد موحّد (رمادي/أبيض)."""
    try:
        import numpy as np
        if vals is None or len(vals) < 4:
            return 0.0
        return float(np.max(np.ptp(np.asarray(vals, dtype="float32"), axis=0)))
    except Exception:
        return 0.0


def _glb_color_stats(vals):
    """(أقصى تشبّع داخل الرأس، أقصى مدى كلي).
    التشبّع = اختلاف قنوات RGB داخل الرأس نفسه ⇒ الرمادي/الأبيض = 0 مهما تغيّر سطوعه."""
    try:
        import numpy as np
        a = np.asarray(vals, dtype="float32")
        if a is None or a.ndim != 2 or len(a) < 1:
            return 0.0, 0.0
        return float(np.max(np.ptp(a, axis=1))), float(np.max(np.ptp(a, axis=0)))
    except Exception:
        return 0.0, 0.0


def _glb_has_color(glb_path: str) -> bool:
    """هل يحمل الـGLB لوناً حقيقياً؟ (ألوان رؤوس متغيّرة / نسيج فعلي / baseColor غير أبيض)
    ★ v25.14: وجود «مادة» أو UV لم يعد كافياً — المجسم الأبيض يُعدّ بلا لون."""
    if not glb_path or not os.path.exists(glb_path):
        return False
    gj = _glb_json(glb_path)
    if not gj:
        return False
    has_tex = bool(gj.get("textures")) and bool(gj.get("images"))
    for mat in (gj.get("materials") or []):
        pbr = mat.get("pbrMetallicRoughness") or {}
        bt = pbr.get("baseColorTexture") or {}
        if has_tex and isinstance(bt.get("index"), int):
            return True
        bc = pbr.get("baseColorFactor")
        if isinstance(bc, (list, tuple)) and len(bc) >= 3:
            try:
                if max(abs(float(c) - 1.0) for c in bc[:3]) > 0.05:
                    return True
            except Exception:
                pass
    prims = [pr for mesh in (gj.get("meshes") or []) for pr in (mesh.get("primitives") or [])]
    if any("COLOR_0" in (pr.get("attributes") or {}) for pr in prims):
        vals = _glb_sample_vertex_colors(glb_path)
        if vals is None:
            return False          # ★ v25.14b: غير مقروءة ⇒ لا نعتبرها لوناً (لا نجاح كاذب)
        sat, rng = _glb_color_stats(vals)
        # تشبّع فعلي (ألوان مختلفة داخل الرأس) أو تدرّج لوني واضح
        return sat > 0.05 or (rng > 0.10 and sat > 0.02)
    return False


def glb_has_real_color(glb_path: str) -> bool:
    """واجهة عامة للواجهات: هل المجسم ملوّن فعلاً؟ (ليست نجاحاً كاذباً)"""
    try:
        return bool(_glb_has_color(glb_path))
    except Exception:
        return False


def _pick_colored_glb(paths: List[str]) -> str:
    """من بين ملفات GLBMultiple نختار الملف الذي يحمل الألوان (وإلا أول ملف)."""
    glbs = [p for p in (paths or []) if isinstance(p, str) and p.lower().endswith(".glb")
            and os.path.exists(p)]
    if not glbs:
        return ""
    for p in glbs:
        try:
            if _glb_has_color(p):
                return p
        except Exception:
            continue
    return glbs[0]


def _glb_add_material(glb_path: str) -> bool:
    """يضيف مادة بيضاء (baseColorFactor=1) حتى تُعرض ألوان الرؤوس في كل العارضات.
    ★ v25.14: بلا تحميل الـBIN في الذاكرة + كتابة ذرّية (.tmp ثم os.replace) ⇒ لا ملف مبتور."""
    tmp = ""
    try:
        chunks = _glb_chunks(glb_path)
        json_chunk = next((c for c in chunks if c["type"] == b"JSON"), None)
        if not json_chunk:
            return False
        with open(glb_path, "rb") as f:
            f.seek(json_chunk["offset"])
            js = json.loads(f.read(json_chunk["length"]).decode("utf-8", "ignore"))
        changed = False
        mats = js.get("materials") or []
        white_idx = None
        for i, mat in enumerate(mats):
            if mat.get("name") == "dz_vertex_colors":
                white_idx = i
                break
        if white_idx is None:
            mats.append({
                "name": "dz_vertex_colors",
                "pbrMetallicRoughness": {
                    "baseColorFactor": [1.0, 1.0, 1.0, 1.0],
                    "metallicFactor": 0.0,
                    "roughnessFactor": 0.9,
                },
            })
            white_idx = len(mats) - 1
            changed = True
        js["materials"] = mats
        for m in js.get("meshes", []) or []:
            for pr in m.get("primitives", []) or []:
                mi = pr.get("material")
                if mi is None:
                    pr["material"] = white_idx
                    changed = True
                    continue
                try:
                    mat = mats[int(mi)]
                except Exception:
                    pr["material"] = white_idx
                    changed = True
                    continue
                pbr = mat.setdefault("pbrMetallicRoughness", {})
                # ★ v25.14b: مادة موجودة بلا نسيج قد تُصبغ فوق ألوان الرؤوس → نُبيّضها
                if "baseColorTexture" not in pbr:
                    if pbr.get("baseColorFactor") != [1.0, 1.0, 1.0, 1.0]:
                        pbr["baseColorFactor"] = [1.0, 1.0, 1.0, 1.0]
                        changed = True
                    if float(pbr.get("metallicFactor", 1.0) or 0.0) != 0.0:
                        pbr["metallicFactor"] = 0.0
                        changed = True
        if not changed:
            return False
        new_json = json.dumps(js, separators=(",", ":")).encode("utf-8")
        new_json += b" " * ((4 - (len(new_json) % 4)) % 4)
        total = 12 + 8 + len(new_json)
        for c in chunks:
            if c["type"] != b"JSON":
                total += 8 + c["length"]
        tmp = glb_path + ".dzmat.tmp"
        with open(glb_path, "rb") as src, open(tmp, "wb") as dst:
            dst.write(struct.pack("<4sII", b"glTF", 2, total))
            dst.write(struct.pack("<I4s", len(new_json), b"JSON"))
            dst.write(new_json)
            for c in chunks:
                if c["type"] == b"JSON":
                    continue
                dst.write(struct.pack("<I4s", c["length"], c["type"]))
                src.seek(c["offset"])
                left = int(c["length"])
                while left > 0:
                    piece = src.read(min(1024 * 1024, left))
                    if not piece:
                        break
                    dst.write(piece)
                    left -= len(piece)
                if left > 0:
                    raise IOError("GLB مبتور")
        os.replace(tmp, glb_path)          # استبدال ذرّي: إمّا الملف القديم أو الجديد، لا نصفه
        return True
    except Exception:
        try:
            if tmp and os.path.exists(tmp):
                os.remove(tmp)
        except Exception:
            pass
        return False


def _mesh_vertex_normals(geo) -> Optional["np.ndarray"]:
    """أ.normals للvertices محسوبة بـnumpy فقط (بدون scipy)."""
    try:
        import numpy as np
        v = np.asarray(geo.vertices, dtype="float64")
        f = np.asarray(geo.faces, dtype="int64")
        if len(f) == 0 or len(v) == 0:
            return None
        tri = v[f]
        nrm = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        ln = np.linalg.norm(nrm, axis=1)
        ln[ln == 0] = 1.0
        nrm = nrm / ln[:, None]
        vn = np.zeros_like(v)
        for k in range(3):
            np.add.at(vn, f[:, k], nrm)
        ln2 = np.linalg.norm(vn, axis=1)
        ln2[ln2 == 0] = 1.0
        return vn / ln2[:, None]
    except Exception:
        return None


def _ensure_vertex_colors(glb_path: str, image_path: str, notes: Optional[List[str]] = None) -> bool:
    """شبكة أمان: لو المجسم بلا لون → نلوّن رؤوسه بألوان الصورة الأصلية.
    ★ v25.14: لا تلوين رمادي بصمت — تُرجع False وتُسجّل السبب في notes إن فشلت."""
    def note(msg: str):
        if notes is not None:
            notes.append(msg)

    try:
        import numpy as np
        import trimesh
        from PIL import Image
    except Exception as e:
        note(f"مكتبات ناقصة ({e}) — ثبّت trimesh/numpy/pillow")
        return False
    try:
        if not os.path.exists(glb_path):
            note("ملف المجسم غير موجود")
            return False
        if _glb_has_color(glb_path):
            return True
        if not image_path or not os.path.exists(image_path):
            note("لا صورة مصدر متاحة لتلوين الرؤوس")
            return False
        try:
            img = Image.open(image_path).convert("RGB")
            arr = np.asarray(img).astype("float32")
            H, W = arr.shape[:2]
        except Exception as e:
            note(f"تعذّرت قراءة صورة المصدر ({e})")
            return False
        # process=False → سريع وبدون scipy (لا دمج رؤوس ثقيل)
        scene = trimesh.load(glb_path, force="scene", process=False)
        geoms = [g for g in scene.geometry.values()
                 if hasattr(g, "vertices") and len(getattr(g, "vertices", [])) > 0]
        if not geoms:
            note("الملف لا يحوي هندسة قابلة للتلوين")
            return False
        painted = 0
        for geo in geoms:
            try:
                v = np.asarray(geo.vertices, dtype="float64")
                if len(v) < 8:
                    continue
                lo, hi = v.min(axis=0), v.max(axis=0)
                ext = hi - lo
                order = np.argsort(-ext)
                i, j = int(order[0]), int(order[1])
                ei = float(ext[i]) or 1.0
                ej = float(ext[j]) or 1.0
                u = np.clip((v[:, i] - lo[i]) / ei, 0.0, 1.0)
                w = np.clip((v[:, j] - lo[j]) / ej, 0.0, 1.0)
                px = np.clip((u * (W - 1)).astype(int), 0, W - 1)
                py = np.clip(((1.0 - w) * (H - 1)).astype(int), 0, H - 1)
                rgb = arr[py, px]
                vn = _mesh_vertex_normals(geo)
                if vn is not None:
                    light = np.array([0.40, -0.60, 0.70])
                    light = light / np.linalg.norm(light)
                    shade = np.clip(np.abs(vn @ light), 0.0, 1.0)
                    factor = (0.75 + 0.35 * shade)[:, None]
                else:
                    factor = np.ones((len(v), 1), dtype="float32")
                cols = np.zeros((len(v), 4), dtype="uint8")
                cols[:, :3] = np.clip(rgb * factor, 0, 255).astype("uint8")
                cols[:, 3] = 255
                if hasattr(geo, "visual") or hasattr(geo, "vertices"):
                    geo.visual = trimesh.visual.ColorVisuals(mesh=geo, vertex_colors=cols)
                painted += 1
            except Exception as e:
                note(f"هندسة لم تُلوَّن ({e})")
                continue
        if not painted:
            note("لم تُلوَّن أي هندسة")
            return False
        tmp = glb_path + ".colored.tmp"
        scene.export(tmp, file_type="glb")
        os.replace(tmp, glb_path)            # استبدال ذرّي بدل نسخ فوق الملف الأصلي
        _glb_add_material(glb_path)
        if not _glb_has_color(glb_path):
            note("بقيت الألوان موحّدة بعد التلوين (لم ينتج لون حقيقي)")
            return False
        return True
    except Exception as e:
        note(f"فشل التلوين ({e})")
        return False


def _hunyuan_export_textured(client, eps, paths: List[str], prog) -> str:
    """Hunyuan3D: إن رجع مجسم بنسيج (OBJ) نصدّره مع خامته عبر /on_export_click."""
    if "/on_export_click" not in (eps or {}):
        return ""
    glbs = [p for p in (paths or []) if str(p).lower().endswith(".glb")]
    objs = [p for p in (paths or []) if str(p).lower().endswith(".obj")]
    # ★ v25.14b: نقطة /on_export_click تتوقّع GLB للهندسة وملفاً منفصلاً للخامة
    mesh = next((p for p in glbs if "textur" not in os.path.basename(str(p)).lower()), "")
    mesh = mesh or (glbs[0] if glbs else "")
    textured = next((p for p in objs if "textur" in os.path.basename(str(p)).lower()), "")
    textured = textured or next((p for p in objs if p != mesh), "")
    if not mesh or not os.path.exists(mesh):
        return ""
    if not textured:
        return ""
    try:
        from gradio_client import handle_file
        kw = {"file_out": handle_file(mesh)}
        kw["file_out2"] = handle_file(textured)
        kw["file_type"] = "glb"
        kw["reduce_face"] = False
        kw["export_texture"] = True
        kw["target_face_num"] = 300000
        kw = _fill_params(client, "/on_export_click", kw, eps)
        prog(93, "تصدير المجسم مع خامة اللون...")
        out = client.predict(api_name="/on_export_click", **kw)
        p = _first_path(out)
        if p and os.path.exists(p) and _glb_has_color(p):
            return p
        return ""
    except Exception as e:
        prog(93, f"تعذّر تصدير الخامة ({str(e)[:60]})")
        return ""


def _run_trellis1(client, eps, src, q, prog):
    """TRELLIS الأصلي / trellis-community: استدعاء واحد generate_and_extract_glb."""
    ov = {"image": src, "multiimages": [], "seed": 0, "randomize_seed": False,
          "ss_guidance_strength": 7.5, "ss_sampling_steps": q["steps"],
          "slat_guidance_strength": 3, "slat_sampling_steps": q["steps"],
          "multiimage_algo": "stochastic", "mesh_simplify": q["simplify"], "texture_size": q["tex"]}
    kw = _fill_params(client, "/generate_and_extract_glb", ov, eps)
    job = client.submit(api_name="/generate_and_extract_glb", **kw)
    res = _wait_job(job, 600, prog, 30, 92, "توليد المجسم وبناء الخامات")
    return res


def _run_trellis2(client, eps, src, q, prog):
    """TRELLIS.2 (والنسخة القديمة): image_to_3d ثم extract_glb في نفس الجلسة."""
    steps = q["steps"]
    ov = {"image": src, "seed": 0, "randomize_seed": False, "resolution": q["res"],
          "ss_guidance_strength": 7.5, "ss_sampling_steps": steps,
          "slat_guidance_strength": 3, "slat_sampling_steps": steps,
          "shape_slat_sampling_steps": steps, "tex_slat_sampling_steps": steps,
          "multiimages": [], "multiimage_algo": "stochastic"}
    kw = _fill_params(client, "/image_to_3d", ov, eps)
    _wait_job(client.submit(api_name="/image_to_3d", **kw), 600, prog, 30, 70, "توليد الشكل")
    ov2 = {"mesh_simplify": q["simplify"], "texture_size": q["tex"], "decimation_target": q["dec"]}
    kw2 = _fill_params(client, "/extract_glb", ov2, eps)
    res = _wait_job(client.submit(api_name="/extract_glb", **kw2), 420, prog, 72, 95, "استخراج GLB")
    return res


def _run_generic(client, eps, image_path, prog):
    """سيرفر مجهول الواجهة (Hunyuan3D…): نبحث عن نقطة تأخذ صورة وتُرجع GLB."""
    from gradio_client import handle_file
    cands = []
    for name, ep in eps.items():
        params = ep.get("parameters", []) or []
        has_img = any("image" in str(p.get("parameter_name", "")).lower() or
                      "image" in str(p.get("label", "")).lower() for p in params)
        low = name.lower()
        if has_img and any(k in low for k in ("generat", "shape", "3d", "all", "run")) and "preprocess" not in low:
            score = (3 if "all" in low else 0) + (2 if "generat" in low else 0)
            cands.append((score, name, ep))
    cands.sort(key=lambda x: -x[0])
    last = None
    for _, name, ep in cands[:3]:
        try:
            kw = {}
            for p in ep.get("parameters", []):
                n = p.get("parameter_name") or p.get("label")
                lab = (str(n) + str(p.get("label", ""))).lower()
                if "image" in lab and "multi" not in lab and "back" not in lab and "left" not in lab and "right" not in lab:
                    kw[n] = handle_file(image_path)
                elif p.get("parameter_has_default"):
                    kw[n] = p.get("parameter_default")
                else:
                    t = str(p.get("python_type", {}).get("type", p.get("type", ""))).lower()
                    kw[n] = ("" if "str" in t else False if "bool" in t else [] if "list" in t else 0)
            prog(40, f"توليد المجسم عبر {name} ...")
            res = _wait_job(client.submit(api_name=name, **kw), 900, prog, 40, 92, "توليد المجسم")
            if _find_glb(res):
                return res
        except Exception as e:
            last = e
    if last:
        raise last
    raise RuntimeError("لم أجد نقطة توليد مناسبة في هذا السيرفر")


def trellis_free_generate(image_path: str, model_name: str = "dz_model", out_dir: str = "",
                          on_progress: Optional[Callable[[int, str], None]] = None,
                          quality: str = "balanced") -> Dict:
    """يرسل الصورة إلى سيرفرات Hugging Face المجانية ويعيد ملف GLB محلياً. يتخطى المعطّل تلقائياً."""
    if not _gradio_available():
        return {"success": False, "engine": "trellis_free", "need_install": "gradio_client",
                "error": "مكتبة gradio_client غير مثبتة. اضغط زر التثبيت أو نفّذ: pip install -U gradio_client"}
    from gradio_client import handle_file
    q = QUALITY_PRESETS.get(quality, QUALITY_PRESETS["balanced"])
    out_dir = out_dir or os.path.join(os.path.dirname(os.path.abspath(image_path)), "models_3d")
    os.makedirs(out_dir, exist_ok=True)
    errors, tried = [], []

    def prog(p, t):
        if on_progress:
            try:
                on_progress(int(p), t)
            except Exception:
                pass

    for space in _spaces_list():
        prog(3, f"فحص السيرفر {space} ...")
        stage = _space_stage(space)
        if stage in _BAD_STAGES:
            errors.append(f"{space}: معطّل عند Hugging Face ({stage})")
            continue
        tried.append(space)
        try:
            prog(8, f"الاتصال بـ {space} ...")
            client = _hf_client(space)
            eps = _endpoints(client)
            if not eps:
                raise RuntimeError("تعذّر قراءة واجهة السيرفر")
            try:
                client.predict(api_name="/start_session")
            except Exception:
                pass
            src = handle_file(image_path)
            if "/preprocess_image" in eps:
                prog(15, "تجهيز الصورة (إزالة الخلفية)...")
                try:
                    pre = _first_path(client.predict(image=handle_file(image_path), api_name="/preprocess_image"))
                    if pre and os.path.exists(pre):
                        src = handle_file(pre)
                except Exception:
                    pass
            if "/generate_and_extract_glb" in eps:
                res = _run_trellis1(client, eps, src, q, prog)
            elif "/image_to_3d" in eps and "/extract_glb" in eps:
                res = _run_trellis2(client, eps, src, q, prog)
            else:
                res = _run_generic(client, eps, image_path, prog)
            paths = _all_paths(res)
            glb_tmp = _pick_colored_glb(paths)
            if not glb_tmp:
                raise RuntimeError("لم يُرجع السيرفر ملف GLB")
            # ★ v25.13: لو المجسم بلا خامة → نصدره مع خامة الصورة (Hunyuan3D)
            if not _glb_has_color(glb_tmp) and "/on_export_click" in eps:
                exp = _hunyuan_export_textured(client, eps, paths, prog)
                if exp:
                    glb_tmp = exp
            safe = "".join(c if c.isalnum() or c in "_-" else "_" for c in (model_name or "dz_model"))
            dest = os.path.join(out_dir, f"{safe}_{int(time.time())}_{uuid.uuid4().hex[:6]}.glb")
            shutil.copyfile(glb_tmp, dest)
            # ★ v25.13: شبكة أمان — لو بقي بلا ألوان، نلوّنه بألوان الصورة الأصلية
            # ★ v25.14: إن فشل التلوين نقول السبب ولا نُعلن «ملوّن» كذباً
            colored = _glb_has_color(dest)
            notes: List[str] = []
            if not colored:
                colored = _ensure_vertex_colors(dest, image_path, notes)
            prog(100, "اكتمل")
            msg = f"✅ تم التوليد مجاناً عبر {space}"
            if colored:
                msg += " — المجسم ملوّن"
            else:
                msg += " — تعذّر إضافة الألوان (هندسة رمادية)"
                if notes:
                    msg += f" · السبب: {notes[0]}"
            return {"success": True, "task_id": f"trellis_{uuid.uuid4().hex[:8]}", "engine": "trellis_free",
                    "actual_engine": "trellis_free", "message": msg,
                    "cost_usd": 0, "status": "succeeded", "progress": 100, "model_url": f"file://{dest}",
                    "local_path": dest, "stl_url": None, "preview_url": "", "space": space,
                    "colored": colored, "color_note": (notes[0] if notes else ""), "tried": tried}
        except Exception as e:
            errors.append(f"{space}: {_friendly_hf_error(e)}")
    return {"success": False, "engine": "trellis_free", "tried": tried, "errors": errors,
            "error": " | ".join(errors) if errors else "لا يوجد سيرفر مجاني متاح الآن"}


def trellis_free_check_status(task_id: str) -> Dict:
    t = task_manager.get_task(task_id)
    if t and t.model_url:
        return {"success": True, "status": "succeeded", "progress": 100, "model_url": t.model_url,
                "stl_url": None, "preview_url": "", "engine": "trellis_free"}
    return {"success": True, "status": "succeeded", "progress": 100, "model_url": "", "stl_url": None,
            "preview_url": "", "engine": "trellis_free"}


# ═══════════════════════════════════════════════════════════════
# ENGINE 2: Tripo3D (v3 openapi) — 2000 رصيد مجاني لأول مفتاح (بلا بطاقة)
# ★ v25.12: ترقية من v2 إلى v3 → النتيجة ملوّنة (texture + pbr) وأدق
#   - رفع الملف: POST /v3/files            → data.file_token
#   - التوليد : POST /v3/generation/image-to-model  (texture=true, pbr=true, detailed)
#   - الحالة  : GET  /v3/tasks/{task_id}  → data.output.model_url / rendered_image_url
#   - الرصيد  : GET  /v3/account/balance  → data.balance
# ═══════════════════════════════════════════════════════════════
TRIPO_BASE = "https://openapi.tripo3d.ai/v3"
TRIPO_MODEL = "v3.1-20260211"


def tripo3d_generate(image_path: str, model_name: str = "dz_model") -> Dict:
    api_key = _load_env_key("TRIPO3D_API_KEY")
    if not api_key:
        return {"success": False, "engine": "tripo3d", "error": "مفتاح TRIPO3D_API_KEY غير موجود في .env"}
    try:
        headers = {"Authorization": f"Bearer {api_key}"}
        with open(image_path, "rb") as f:
            resp = requests.post(f"{TRIPO_BASE}/files", headers=headers,
                                 files={"file": (os.path.basename(image_path), f, _mime_for(image_path))}, timeout=90)
        resp.raise_for_status()
        token = (resp.json().get("data") or {}).get("file_token")
        if not token:
            return {"success": False, "engine": "tripo3d", "error": "فشل رفع الصورة إلى Tripo3D"}
        payload = {
            "input": token,
            "model": TRIPO_MODEL,
            "texture": True,          # ★ بدونه يخرج المجسم أبيض (بلا خامة)
            "pbr": True,
            "texture_alignment": "original_image",   # الألوان تتبع ألوان صورتك
            "texture_quality": "detailed",
            "geometry_quality": "detailed",
            "enable_image_autofix": True,
        }
        resp = requests.post(f"{TRIPO_BASE}/generation/image-to-model",
                             headers={**headers, "Content-Type": "application/json"},
                             json=payload, timeout=90)
        resp.raise_for_status()
        task_id = (resp.json().get("data") or {}).get("task_id")
        if not task_id:
            return {"success": False, "engine": "tripo3d", "error": f"لم يُرجع Tripo معرّف مهمة: {_mask(resp.text[:200])}"}
        return {"success": True, "task_id": task_id, "engine": "tripo3d", "actual_engine": "tripo3d",
                "message": "تم إرسال الطلب إلى Tripo3D (بخامة ملوّنة).", "cost_usd": 0, "status": "processing"}
    except Exception as e:
        return {"success": False, "engine": "tripo3d", "error": _http_msg(e)}


def tripo3d_check_status(task_id: str) -> Dict:
    api_key = _load_env_key("TRIPO3D_API_KEY")
    if not api_key:
        return {"success": False, "engine": "tripo3d", "error": "لا يوجد مفتاح TRIPO3D_API_KEY"}
    try:
        resp = requests.get(f"{TRIPO_BASE}/tasks/{task_id}", headers={"Authorization": f"Bearer {api_key}"}, timeout=60)
        resp.raise_for_status()
        task = resp.json().get("data") or {}
        out = task.get("output") or {}
        model_url = out.get("model_url") or out.get("pbr_model") or out.get("model") or out.get("base_model") or ""
        status = str(task.get("status", "unknown")).lower()
        if status == "success":
            status = "succeeded"
        return {"success": True, "status": status, "progress": task.get("progress", 0) or 0,
                "model_url": model_url, "stl_url": None,
                "preview_url": out.get("rendered_image_url") or out.get("rendered_image") or "",
                "credits": task.get("credits_consumed"), "engine": "tripo3d"}
    except Exception as e:
        return {"success": False, "engine": "tripo3d", "error": _http_msg(e)}


# ── توافق مع الملف القديم (أسماء كانت موجودة وقد تستوردها ملفات أخرى) ──
MESHY_TEST_KEY = "msy_dummy_api_key_for_test_mode_12345678"   # للتوافق فقط — لم يعد يُستعمل


def _meshy_get_api_key() -> str:
    return _load_env_key("MESHY_API_KEY")


def _meshy_is_test_mode(api_key: str) -> bool:
    return False   # «وضع التجربة» الوهمي أُلغي (كان يعيد رابط example.com)


def _tripo3d_upload_image(image_path: str, api_key: str) -> str:
    with open(image_path, "rb") as f:
        resp = requests.post(f"{TRIPO_BASE}/files", headers={"Authorization": f"Bearer {api_key}"},
                             files={"file": (os.path.basename(image_path), f, _mime_for(image_path))}, timeout=90)
    resp.raise_for_status()
    token = (resp.json().get("data") or {}).get("file_token")
    if not token:
        raise ValueError("فشل رفع الصورة إلى Tripo3D")
    return token


def _tripo3d_create_task(image_token: str, model_name: str, api_key: str, image_path: str = "x.png") -> str:
    payload = {
        "input": image_token,
        "model": TRIPO_MODEL,
        "texture": True,
        "pbr": True,
        "texture_alignment": "original_image",
        "texture_quality": "detailed",
        "geometry_quality": "detailed",
        "enable_image_autofix": True,
    }
    resp = requests.post(f"{TRIPO_BASE}/generation/image-to-model",
                         headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                         json=payload, timeout=90)
    resp.raise_for_status()
    task_id = (resp.json().get("data") or {}).get("task_id")
    if not task_id:
        raise ValueError("فشل إنشاء مهمة Tripo3D")
    return task_id


# ═══════════════════════════════════════════════════════════════
# ENGINE 3: Meshy.ai (مدفوع — الخطة المجانية بلا API) — غير مُختبر حياً
# ═══════════════════════════════════════════════════════════════
MESHY_BASE = "https://api.meshy.ai/openapi/v1"


def meshy_generate(image_path: str, model_name: str = "dz_model") -> Dict:
    api_key = _load_env_key("MESHY_API_KEY")
    if not api_key:
        return {"success": False, "engine": "meshy",
                "error": "Meshy يحتاج MESHY_API_KEY مدفوعاً (الخطة المجانية بلا API). استخدم المحرك المجاني TRELLIS."}
    try:
        with open(image_path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("utf-8")
        payload = {"image_url": f"data:{_mime_for(image_path)};base64,{b64}", "ai_model": "latest",
                   "enable_pbr": True, "should_remesh": True, "should_texture": True,
                   "target_polycount": 200000, "topology": "triangle", "target_formats": ["glb"]}
        resp = requests.post(f"{MESHY_BASE}/image-to-3d",
                             headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                             json=payload, timeout=120)
        resp.raise_for_status()
        task_id = resp.json().get("result")
        if not task_id:
            return {"success": False, "engine": "meshy", "error": f"لم يُرجع Meshy معرّف مهمة: {_mask(resp.text[:200])}"}
        return {"success": True, "task_id": task_id, "engine": "meshy", "actual_engine": "meshy",
                "message": "تم إرسال الطلب إلى Meshy.", "cost_usd": 0, "status": "processing"}
    except Exception as e:
        return {"success": False, "engine": "meshy", "error": _http_msg(e)}


def meshy_check_status(task_id: str) -> Dict:
    api_key = _load_env_key("MESHY_API_KEY")
    if not api_key:
        return {"success": False, "engine": "meshy", "error": "لا يوجد مفتاح MESHY_API_KEY"}
    try:
        resp = requests.get(f"{MESHY_BASE}/image-to-3d/{task_id}",
                            headers={"Authorization": f"Bearer {api_key}"}, timeout=60)
        resp.raise_for_status()
        data = resp.json()
        status = str(data.get("status", "unknown")).lower()
        progress = data.get("progress")
        if progress is None:
            progress = {"pending": 10, "in_progress": 50, "succeeded": 100}.get(status, 0)
        return {"success": True, "status": status, "progress": progress,
                "model_url": (data.get("model_urls") or {}).get("glb", "") if status == "succeeded" else "",
                "stl_url": None, "preview_url": data.get("thumbnail_url", ""), "engine": "meshy"}
    except Exception as e:
        return {"success": False, "engine": "meshy", "error": _http_msg(e)}


# ═══════════════════════════════════════════════════════════════
# ENGINE 4: Replicate (اختياري) — اسم النموذج يُحدَّد في .env
# ═══════════════════════════════════════════════════════════════
def _replicate_version(slug: str, token: str) -> str:
    """يجلب رقم أحدث نسخة للنموذج تلقائياً (لا حاجة لنسخ رقم يدوياً)."""
    r = requests.get(f"https://api.replicate.com/v1/models/{slug}",
                     headers={"Authorization": f"Bearer {token}"}, timeout=30)
    r.raise_for_status()
    return ((r.json().get("latest_version") or {}).get("id")) or ""


def hunyuan3d_generate(image_path: str, model_name: str = "dz_model") -> Dict:
    """Replicate: الافتراضي firtoz/trellis. غيّره بـ REPLICATE_3D_MODEL=owner/model في .env."""
    token = _load_env_key("REPLICATE_API_TOKEN")
    slug = _load_env_key("REPLICATE_3D_MODEL") or "firtoz/trellis"
    if not token:
        return {"success": False, "engine": "hunyuan3d", "error": "مفتاح REPLICATE_API_TOKEN غير موجود في .env"}
    try:
        with open(image_path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("utf-8")
        inp = {"image": f"data:{_mime_for(image_path)};base64,{b64}"}
        if "trellis" in slug.lower():
            inp.update({"generate_model": True, "texture_size": 2048, "mesh_simplify": 0.93,
                        "seed": 0, "randomize_seed": False})
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        ver = _replicate_version(slug, token)
        if ver:
            resp = requests.post("https://api.replicate.com/v1/predictions", headers=headers,
                                 json={"version": ver, "input": inp}, timeout=120)
        else:
            resp = requests.post(f"https://api.replicate.com/v1/models/{slug}/predictions", headers=headers,
                                 json={"input": inp}, timeout=120)
        resp.raise_for_status()
        pid = resp.json().get("id")
        if not pid:
            return {"success": False, "engine": "hunyuan3d", "error": "لم يُرجع Replicate معرّف مهمة"}
        return {"success": True, "task_id": pid, "engine": "hunyuan3d", "actual_engine": "hunyuan3d",
                "message": f"تم إرسال الطلب عبر Replicate ({slug}).", "cost_usd": 0, "status": "processing"}
    except Exception as e:
        return {"success": False, "engine": "hunyuan3d", "error": _http_msg(e)}


def _find_glb_url(obj) -> str:
    """يبحث عن أول رابط .glb داخل ناتج Replicate مهما كان شكله."""
    if isinstance(obj, str):
        return obj if obj.lower().split("?")[0].endswith(".glb") else ""
    if isinstance(obj, dict):
        for k in ("model_file", "mesh", "model", "glb"):
            if isinstance(obj.get(k), str) and obj[k]:
                return obj[k]
        for v in obj.values():
            u = _find_glb_url(v)
            if u:
                return u
    if isinstance(obj, (list, tuple)):
        for v in obj:
            u = _find_glb_url(v)
            if u:
                return u
    return ""


def hunyuan3d_check_status(task_id: str) -> Dict:
    token = _load_env_key("REPLICATE_API_TOKEN")
    if not token:
        return {"success": False, "engine": "hunyuan3d", "error": "لا يوجد مفتاح REPLICATE_API_TOKEN"}
    try:
        resp = requests.get(f"https://api.replicate.com/v1/predictions/{task_id}",
                            headers={"Authorization": f"Bearer {token}"}, timeout=60)
        resp.raise_for_status()
        data = resp.json()
        status = data.get("status", "unknown")
        model_url = _find_glb_url(data.get("output")) if status == "succeeded" else ""
        progress = {"starting": 10, "processing": 50, "succeeded": 100}.get(status, 0)
        out = {"success": True, "status": status, "progress": progress, "model_url": model_url,
               "stl_url": None, "preview_url": "", "engine": "hunyuan3d"}
        if status == "failed":
            out["success"] = False
            out["error"] = _mask(str(data.get("error") or "فشلت المهمة في Replicate"))[:300]
        return out
    except Exception as e:
        return {"success": False, "engine": "hunyuan3d", "error": _http_msg(e)}


# ═══════════════════════════════════════════════════════════════
# اختبار المفاتيح (بدون استهلاك رصيد: استعلام الرصيد/الحساب فقط)
# ═══════════════════════════════════════════════════════════════
def test_keys() -> List[Dict]:
    out = []

    def one(name, key, url, fmt):
        k = _load_env_key(key)
        if not k:
            out.append({"engine": name, "has_key": False, "ok": False, "detail": "لا يوجد مفتاح"})
            return
        try:
            r = requests.get(url, headers={"Authorization": f"Bearer {k}"}, timeout=20)
            r.raise_for_status()
            out.append({"engine": name, "has_key": True, "ok": True, "detail": fmt(r.json())})
        except Exception as e:
            out.append({"engine": name, "has_key": True, "ok": False, "detail": _http_msg(e)})

    one("Tripo3D", "TRIPO3D_API_KEY", f"{TRIPO_BASE}/account/balance",
        lambda d: f"يعمل — الرصيد: {(d.get('data') or {}).get('balance', '?')} رصيد")
    one("Meshy", "MESHY_API_KEY", f"{MESHY_BASE}/balance", lambda d: f"يعمل — الرصيد: {d.get('balance', '?')}")
    one("Replicate", "REPLICATE_API_TOKEN", "https://api.replicate.com/v1/account",
        lambda d: f"يعمل — الحساب: {d.get('username', '?')}")
    one("Hugging Face", "HF_TOKEN", "https://huggingface.co/api/whoami-v2",
        lambda d: f"يعمل — الحساب: {d.get('name', '?')}")
    return out


# ═══════════════════════════════════════════════════════════════
# ENGINE 5: TripoSR محلي (يحتاج 6GB VRAM)
# ═══════════════════════════════════════════════════════════════
def triposr_local_generate(image_path: str, model_name: str = "dz_model") -> Dict:
    triposr_path = _load_env_key("TRIPOSR_PATH") or os.path.join(os.path.expanduser("~"), "TripoSR")
    if not os.path.exists(triposr_path):
        return {"success": False, "engine": "triposr_local",
                "error": f"TripoSR غير مثبت في {triposr_path}. شغّل: git clone https://github.com/VAST-AI-Research/TripoSR.git"}
    try:
        import torch
        if not torch.cuda.is_available():
            return {"success": False, "engine": "triposr_local",
                    "error": "⚠️ لا يوجد GPU CUDA. استخدم المحرك المجاني TRELLIS (سحابي)."}
        vram = torch.cuda.get_device_properties(0).total_memory / (1024 ** 3)
        if vram < 5.5:
            return {"success": False, "engine": "triposr_local",
                    "error": f"⚠️ VRAM غير كافٍ: {vram:.1f}GB (يحتاج 6GB+). استخدم المحرك المجاني TRELLIS (سحابي)."}
    except ImportError:
        return {"success": False, "engine": "triposr_local", "error": "PyTorch غير مثبت. استخدم المحرك المجاني TRELLIS (سحابي)."}
    try:
        output_dir = os.path.join(os.path.dirname(image_path), "triposr_output")
        os.makedirs(output_dir, exist_ok=True)
        cmd = [sys.executable, os.path.join(triposr_path, "run.py"), image_path, "--output-dir", output_dir,
               "--device", "cuda:0", "--model-save-format", "glb"]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        if result.returncode != 0:
            return {"success": False, "engine": "triposr_local", "error": f"فشل تشغيل TripoSR: {result.stderr[-300:]}"}
        files = [f for f in os.listdir(output_dir) if f.endswith((".glb", ".obj"))]
        if not files:
            return {"success": False, "engine": "triposr_local", "error": "لم يتم إنشاء ملف 3D"}
        model_path = os.path.join(output_dir, files[0])
        return {"success": True, "task_id": f"triposr_local_{int(time.time())}", "engine": "triposr_local",
                "actual_engine": "triposr_local", "message": "✅ تم إنشاء النموذج محلياً عبر TripoSR!",
                "cost_usd": 0, "status": "succeeded", "model_url": f"file://{model_path}", "local_path": model_path}
    except subprocess.TimeoutExpired:
        return {"success": False, "engine": "triposr_local", "error": "⏱️ انتهى الوقت (10 دقائق)."}
    except Exception as e:
        return {"success": False, "engine": "triposr_local", "error": str(e)}


def triposr_local_check_status(task_id: str) -> Dict:
    return {"success": True, "status": "succeeded", "progress": 100, "model_url": "", "stl_url": None,
            "preview_url": "", "engine": "triposr_local"}


# ═══════════════════════════════════════════════════════════════
# ENGINE 6: Colab (سكربت للنسخ) + DZ-AI (وصف فقط)
# ═══════════════════════════════════════════════════════════════
def colab_bridge_generate(image_path: str, model_name: str = "dz_model") -> Dict:
    try:
        with open(image_path, "rb") as f:
            img_b64 = base64.b64encode(f.read()).decode("utf-8")
    except Exception as e:
        return {"success": False, "error": str(e), "engine": "colab"}
    task_id = f"colab_{int(time.time())}_{hash(img_b64[:100]) % 10000}"
    vault_dir = os.path.join(os.path.expanduser("~"), "Desktop", "karami_vault_files")
    os.makedirs(vault_dir, exist_ok=True)
    with open(os.path.join(vault_dir, f"{task_id}_image.b64"), "w") as f:
        f.write(img_b64)
    colab_code = f'''# 🚀 DZ-RetroFit — TripoSR on Google Colab (FREE GPU)
!git clone https://github.com/VAST-AI-Research/TripoSR.git
%cd TripoSR
!pip install --upgrade setuptools -q
!pip install -r requirements.txt -q
import base64
img_b64 = """{img_b64}"""
with open("input_image.png", "wb") as f:
    f.write(base64.b64decode(img_b64))
!python run.py input_image.png --output-dir output/ --device cuda:0 --model-save-format glb --bake-texture
from google.colab import files
import os
for f in os.listdir("output/"):
    if f.endswith(".glb") or f.endswith(".obj"):
        print(f"✅ تم إنشاء: {{f}}")
        files.download(f"output/{{f}}")
'''
    colab_path = os.path.join(vault_dir, f"{task_id}_colab.py")
    with open(colab_path, "w", encoding="utf-8") as f:
        f.write(colab_code)
    return {"success": True, "task_id": task_id, "engine": "colab", "actual_engine": "colab",
            "message": "✅ تم إنشاء سكربت Google Colab!", "cost_usd": 0, "status": "ready",
            "colab_script_path": colab_path, "colab_code": colab_code, "is_colab": True,
            "instructions": "1. افتح colab.research.google.com | 2. أنشئ notebook جديد | 3. الصق الكود | 4. شغّل (Runtime → GPU)"}


def colab_bridge_check_status(task_id: str) -> Dict:
    return {"success": True, "status": "ready", "progress": 100, "model_url": "", "stl_url": None,
            "preview_url": "", "engine": "colab"}


def dzai_generate(image_path: str, model_name: str = "dz_model") -> Dict:
    if not _load_env_key("OPENROUTER_API_KEY"):
        return {"success": False, "engine": "dzai", "error": "مفتاح OPENROUTER_API_KEY غير موجود في .env"}
    return {"success": True, "task_id": f"dzai_desc_{int(time.time())}", "engine": "dzai", "actual_engine": "dzai",
            "message": "🧠 DZ-AI يصف فقط ولا يولّد مجسماً. استخدم TRELLIS المجاني للحصول على مجسم فعلي.",
            "cost_usd": 0, "status": "completed",
            "description": "وصف المنتج متاح عبر محرك DZ-AI. للحصول على مجسم فعلي استخدم المحرك المجاني.",
            "recommendation": "استخدم المحرك المجاني (TRELLIS) للحصول على مجسم 3D بجودة عالية."}


def dzai_check_status(task_id: str) -> Dict:
    return {"success": True, "status": "completed", "progress": 100, "model_url": "", "stl_url": None,
            "preview_url": "", "engine": "dzai"}


# ═══════════════════════════════════════════════════════════════
# UNIFIED INTERFACE
# ═══════════════════════════════════════════════════════════════
ENGINE_MAP = {
    "trellis_free": {"generate": trellis_free_generate, "check": trellis_free_check_status},
    "tripo3d": {"generate": tripo3d_generate, "check": tripo3d_check_status},
    "meshy": {"generate": meshy_generate, "check": meshy_check_status},
    "hunyuan3d": {"generate": hunyuan3d_generate, "check": hunyuan3d_check_status},
    "triposr_local": {"generate": triposr_local_generate, "check": triposr_local_check_status},
    "colab": {"generate": colab_bridge_generate, "check": colab_bridge_check_status},
    "dzai": {"generate": dzai_generate, "check": dzai_check_status},
}
SYNC_ENGINES = ("trellis_free", "triposr_local")


def _auto_chain() -> List[str]:
    chain = []
    if _load_env_key("TRIPO3D_API_KEY"):
        chain.append("tripo3d")
    if _load_env_key("MESHY_API_KEY"):
        chain.append("meshy")
    if _load_env_key("REPLICATE_API_TOKEN"):
        chain.append("hunyuan3d")
    chain.append("trellis_free")
    return chain


def _auto_select_engine() -> str:
    return _auto_chain()[0]


def generate_3d_unified(image_path: str, model_name: str = "dz_model", engine: str = "auto",
                        out_dir: str = "", on_progress: Optional[Callable[[int, str], None]] = None,
                        quality: str = "balanced") -> Dict:
    """engine: auto | trellis_free | tripo3d | meshy | hunyuan3d | triposr_local | colab | dzai"""
    chain = _auto_chain() if engine == "auto" else [engine]
    last = {"success": False, "error": "لا يوجد محرك", "engine": engine}
    for eng in chain:
        if eng not in ENGINE_MAP:
            return {"success": False, "error": f"محرك غير معروف: {eng}. المتاح: {list(ENGINE_MAP)}", "engine": eng}
        fn = ENGINE_MAP[eng]["generate"]
        result = fn(image_path, model_name, out_dir, on_progress, quality) if eng == "trellis_free" else fn(image_path, model_name)
        result["requested_engine"] = engine
        if result.get("success"):
            if result.get("task_id"):
                task_manager.add_task(result["task_id"], result.get("actual_engine", eng), model_name, image_path)
                if result.get("model_url"):
                    task_manager.update_task(result["task_id"], model_url=result["model_url"], status="succeeded")
            return result
        last = result
        last["tried"] = chain
    return last


def check_3d_status_unified(task_id: str, engine: str = "auto") -> Dict:
    if engine == "auto":
        for pre, eng in (("trellis", "trellis_free"), ("meshy", "meshy"), ("triposr_local", "triposr_local"),
                         ("colab", "colab"), ("dzai", "dzai")):
            if task_id.startswith(pre):
                engine = eng
                break
        else:
            engine = "tripo3d"
    if engine not in ENGINE_MAP:
        return {"success": False, "error": f"محرك غير معروف: {engine}", "engine": engine}
    return ENGINE_MAP[engine]["check"](task_id)


def is_done(status: Dict) -> bool:
    return str(status.get("status", "")).lower() in ("success", "succeeded", "completed") and bool(status.get("model_url"))


def is_failed(status: Dict) -> bool:
    return str(status.get("status", "")).lower() in ("failed", "cancelled", "canceled", "banned", "expired", "error")


def wait_for_model(task_id: str, engine: str, timeout: int = 300, interval: int = 4,
                   on_progress: Optional[Callable[[int, str], None]] = None) -> Dict:
    """ينتظر انتهاء مهمة سحابية (Tripo/Meshy/Replicate) ويعيد آخر حالة."""
    t0 = time.time()
    st = {}
    while time.time() - t0 < timeout:
        st = check_3d_status_unified(task_id, engine)
        if not st.get("success"):
            return st
        if on_progress:
            try:
                on_progress(int(st.get("progress") or 0), str(st.get("status", "")))
            except Exception:
                pass
        if is_done(st) or is_failed(st):
            return st
        time.sleep(interval)
    st["timeout"] = True
    return st


# ═══════════════════════════════════════════════════════════════
# تنزيل GLB محلياً + تحويل إلى صيغ مجانية (OBJ / STL)
# ═══════════════════════════════════════════════════════════════
def download_model(model_url: str, out_dir: str, name: str = "dz_model", image_path: str = "",
                   notes: Optional[List[str]] = None) -> str:
    """ينزّل رابط GLB إلى ملف محلي ويعيد المسار ('' عند الفشل).
    image_path: إن مرّرنا صورة المصدر، يُلوَّن المجسم بألوانها إن كان بلا خامة.
    notes: قائمة اختيارية تُسجّل سبب تعذّر التلوين (للتوضيح في الواجهة).
    ★ v25.14: تنزيل متدفّق + اسم فريد + امتداد حقيقي + التلوين يعمل أيضاً مع file://"""
    if not model_url:
        return ""
    if model_url.startswith("file://"):
        p = model_url[7:]
        if not os.path.exists(p):
            return ""
        if image_path and os.path.exists(image_path) and p.lower().endswith(".glb") \
                and not _glb_has_color(p):
            _ensure_vertex_colors(p, image_path, notes)
        return p
    tmp = ""
    try:
        os.makedirs(out_dir, exist_ok=True)
        safe = "".join(c if c.isalnum() or c in "_-" else "_" for c in (name or "dz_model"))
        lower = model_url.lower().split("?")[0]
        dest_ext = ""
        for e in (".glb", ".gltf", ".obj", ".stl", ".zip", ".ply"):
            if lower.endswith(e):
                dest_ext = e
                break
        head = b""
        with requests.get(model_url, timeout=180, stream=True) as r:
            r.raise_for_status()
            ctype = (r.headers.get("Content-Type") or "").lower()
            dest = os.path.join(out_dir, f"{safe}_{uuid.uuid4().hex[:8]}{dest_ext or '.part'}")
            tmp = dest + ".tmp"
            with open(tmp, "wb") as f:
                for piece in r.iter_content(chunk_size=1024 * 1024):
                    if not piece:
                        continue
                    if len(head) < 4:
                        head += piece[:4]
                    f.write(piece)
        if not os.path.exists(tmp) or os.path.getsize(tmp) < 12:
            raise IOError("الملف المنزَّل فارغ أو صغير جداً")
        if not dest_ext:
            sniff = head[:4]
            if sniff == b"glTF":
                dest_ext = ".glb"
            elif sniff == b"PK\x03\x04":
                dest_ext = ".zip"
            elif "obj" in ctype:
                dest_ext = ".obj"
            elif "stl" in ctype:
                dest_ext = ".stl"
            elif "gltf" in ctype:
                dest_ext = ".gltf"
            else:
                dest_ext = ".bin"
            dest = os.path.join(out_dir, f"{safe}_{uuid.uuid4().hex[:8]}{dest_ext}")
        os.replace(tmp, dest)                # كتابة ذرّية
        tmp = ""
        # ★ ضمان الألوان — لو رجع بلا خامة نلوّنه بألوان الصورة الأصلية (نتيجة دقيقة فقط)
        if dest_ext == ".glb" and image_path and os.path.exists(image_path) \
                and not _glb_has_color(dest):
            _ensure_vertex_colors(dest, image_path, notes)
        return dest
    except Exception:
        try:
            if tmp and os.path.exists(tmp):
                os.remove(tmp)
        except Exception:
            pass
        return ""


def convert_glb(glb_path: str, real_height_mm: float = 0.0) -> Dict:
    """يحوّل GLB إلى OBJ و STL (مجانيان ومفتوحان). real_height_mm>0 يضبط الارتفاع الحقيقي (للطباعة)."""
    out = {"glb": glb_path, "obj": "", "stl": "", "error": "", "faces": 0, "size_mm": None}
    try:
        import trimesh
    except Exception:
        out["error"] = "مكتبة trimesh غير مثبتة (pip install trimesh numpy) — يتوفر GLB فقط."
        return out
    try:
        loaded = trimesh.load(glb_path, force="scene")
        mesh = loaded.dump(concatenate=True) if hasattr(loaded, "dump") else loaded
        out["faces"] = int(len(mesh.faces))
        base = os.path.splitext(glb_path)[0]
        # GLB قياسي Y-أعلى؛ الطباعة والـ CAD يريدان Z-أعلى → نبدّل المحور للـ STL فقط
        stl_mesh = mesh.copy()
        stl_mesh.apply_transform(trimesh.transformations.rotation_matrix(1.5707963267948966, [1, 0, 0]))
        if real_height_mm and real_height_mm > 0:
            ext = stl_mesh.bounds[1] - stl_mesh.bounds[0]
            if ext[2] > 0:
                stl_mesh.apply_scale(real_height_mm / float(ext[2]))
                mesh = mesh.copy()
                ext0 = mesh.bounds[1] - mesh.bounds[0]
                if ext0[1] > 0:
                    mesh.apply_scale(real_height_mm / float(ext0[1]))
        stl_mesh.apply_translation(-stl_mesh.bounds[0])
        sz = stl_mesh.bounds[1] - stl_mesh.bounds[0]
        out["size_mm"] = [round(float(sz[0]), 1), round(float(sz[1]), 1), round(float(sz[2]), 1)]
        try:
            mesh.export(base + ".obj")
            out["obj"] = base + ".obj"
        except Exception as e:
            out["error"] += f"OBJ: {e} "
        try:
            stl_mesh.export(base + ".stl")
            out["stl"] = base + ".stl"
        except Exception as e:
            out["error"] += f"STL: {e} "
    except Exception as e:
        out["error"] = f"تعذّر التحويل: {e}"
    return out


# ═══════════════════════════════════════════════════════════════
# العارض: GLB حقيقي (model-viewer) + عارض الروابط الخارجية
# ═══════════════════════════════════════════════════════════════
def glb_viewer_html(glb_path: str, height: int = 520) -> str:
    """HTML لعرض ملف GLB محلي بالألوان والخامات. يُستعمل مع components.html. يلزم إنترنت لتحميل العارض."""
    if not glb_path or not os.path.exists(glb_path):
        return "<p style='color:#F85149;font-family:sans-serif'>الملف غير موجود</p>"
    size_mb = os.path.getsize(glb_path) / (1024 * 1024)
    if size_mb > 40:
        return (f"<p style='color:#F0B429;font-family:sans-serif;padding:16px'>الملف كبير ({size_mb:.0f}MB) "
                f"ولا يُعرض هنا. حمّله وافتحه في Blender أو MeshLab.</p>")
    with open(glb_path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("ascii")
    return f"""
<script type="module" src="https://ajax.googleapis.com/ajax/libs/model-viewer/3.5.0/model-viewer.min.js"></script>
<model-viewer id="mv" src="data:model/gltf-binary;base64,{b64}" camera-controls auto-rotate
  shadow-intensity="1" exposure="1.1" interaction-prompt="none"
  style="width:100%;height:{height}px;background:linear-gradient(145deg,#2B303B,#1C2128);border-radius:12px;">
  <div slot="poster" style="color:#8B949E;font-family:sans-serif;padding:20px;">⏳ جاري تحميل العارض (يلزم إنترنت)...</div>
</model-viewer>
<p style="color:#8B949E;font-size:12px;text-align:center;font-family:sans-serif;margin-top:6px;">
🖱️ اسحب للتدوير | 📜 العجلة للتقريب | الألوان والخامات كما ولّدها الذكاء الاصطناعي</p>
"""


def generate_cad_viewer_html(model_url: str, width: str = "100%", height: str = "500px") -> str:
    if not model_url:
        return "<p style='color:#F85149;'>لا يوجد رابط نموذج</p>"
    if model_url.startswith("file://"):
        local_path = model_url[7:]
        return f"""
        <div style="background:linear-gradient(145deg,#161B22,#1C2128);border:1px solid #FFD700;border-radius:12px;padding:20px;text-align:center;">
            <div style="font-size:3rem;">💾</div>
            <h4 style="color:#FFD700;">النموذج المحلي جاهز</h4>
            <p style="color:#C9D1D9;">المسار: <code>{local_path}</code></p>
            <p style="color:#8B949E;font-size:0.85rem;">افتح الملف بـ MeshLab أو FreeCAD أو Blender</p>
        </div>"""
    viewer_url = f"https://3dviewer.net/embed.html#model={model_url}&camera=0,0,0,0,0,1,1&bgcolor=10,12,16"
    return f"""
    <div style="width:{width};height:{height};border-radius:12px;overflow:hidden;border:1px solid #21262D;">
        <iframe src="{viewer_url}" style="width:100%;height:100%;border:none;" allowfullscreen></iframe>
    </div>
    <p style="color:#8B949E;font-size:0.8rem;text-align:center;margin-top:8px;">
        🖱️ استخدم الفأرة للتدوير | 📜 التكبير/التصغير بالعجلة | 🖐️ السحب للتحريك
    </p>"""


# ═══════════════════════════════════════════════════════════════
# SYSTEM CHECK
# ═══════════════════════════════════════════════════════════════
def get_system_3d_report() -> Dict:
    report = {
        "trellis_free": _gradio_available(),
        "hf_token": bool(_load_env_key("HF_TOKEN")),
        "tripo3d_api": bool(_load_env_key("TRIPO3D_API_KEY")),
        "meshy_api": bool(_load_env_key("MESHY_API_KEY")),
        "hunyuan3d_api": bool(_load_env_key("REPLICATE_API_TOKEN")),
        "openrouter_api": bool(_load_env_key("OPENROUTER_API_KEY")),
        "triposr_local_possible": False, "triposr_local_reason": "",
        "recommended_engine": "", "gpu_info": "", "vram_gb": 0.0,
    }
    try:
        import torch
        if torch.cuda.is_available():
            props = torch.cuda.get_device_properties(0)
            vram = props.total_memory / (1024 ** 3)
            report["vram_gb"] = round(vram, 1)
            report["gpu_info"] = props.name
            report["triposr_local_possible"] = vram >= 6
            report["triposr_local_reason"] = (f"✅ GPU جيد: {props.name}" if vram >= 6
                                              else f"❌ VRAM غير كافٍ: {vram:.1f}GB")
        else:
            report["triposr_local_reason"] = "❌ لا يوجد GPU CUDA."
    except ImportError:
        report["triposr_local_reason"] = "⚠️ PyTorch غير مثبت."
    report["recommended_engine"] = "tripo3d" if report["tripo3d_api"] else "trellis_free"
    return report
