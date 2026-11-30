# -*- coding: utf-8 -*-
# tripo3d_engine.py — DZ-RetroFit v25.12 — Tripo3D API (v3 openapi) — FIXED
# ★ v25.12: ترقية من v2 إلى v3:
#   - رفع الملف: POST /v3/files → data.file_token
#   - التوليد : POST /v3/generation/image-to-model  (texture=true + pbr=true → النتيجة ملوّنة)
#   - الحالة  : GET  /v3/tasks/{task_id} → data.output.model_url / rendered_image_url
#   - الرصيد  : GET  /v3/account/balance → data.balance
import os
import requests
from typing import Dict

TRIPO_BASE = "https://openapi.tripo3d.ai/v3"
TRIPO_MODEL = "v3.1-20260211"


def _load_env_key(key_name: str) -> str:
    key = os.environ.get(key_name, "")
    if key:
        return key
    try:
        env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
        if not os.path.exists(env_path):
            env_path = ".env"
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith(f"{key_name}="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    except Exception:
        pass
    return ""


def _safe(e, key: str) -> str:
    t = str(e)
    return t.replace(key, key[:4] + "****") if key and len(key) > 8 else t


def _mime_ext(path: str):
    ext = path.rsplit(".", 1)[-1].lower()
    ext = "jpg" if ext == "jpeg" else (ext if ext in ("png", "jpg", "webp") else "png")
    return ext, {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp"}[ext]


def generate_3d_from_image(image_path: str, model_name: str = "dz_model") -> Dict:
    api_key = _load_env_key("TRIPO3D_API_KEY")
    if not api_key:
        return {"success": False, "error": "مفتاح Tripo3D API غير موجود في .env",
                "model_url": None, "stl_url": None, "cost_usd": 0}
    try:
        headers = {"Authorization": f"Bearer {api_key}"}
        ext, mime = _mime_ext(image_path)
        with open(image_path, "rb") as f:
            resp = requests.post(f"{TRIPO_BASE}/files", headers=headers,
                                 files={"file": (os.path.basename(image_path), f, mime)}, timeout=90)
        resp.raise_for_status()
        token = (resp.json().get("data") or {}).get("file_token")
        if not token:
            return {"success": False, "error": "فشل رفع الصورة", "model_url": None, "stl_url": None, "cost_usd": 0}
        payload = {
            "input": token,
            "model": TRIPO_MODEL,
            "texture": True,
            "pbr": True,
            "texture_alignment": "original_image",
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
            return {"success": False, "error": "لم يُرجع Tripo معرّف مهمة", "model_url": None, "stl_url": None, "cost_usd": 0}
        return {"success": True, "task_id": task_id,
                "message": "تم إرسال الطلب إلى Tripo3D (بخامة ملوّنة). التحقق من الحالة خلال 30-60 ثانية.",
                "model_url": None, "stl_url": None, "cost_usd": 0, "status": "processing"}
    except Exception as e:
        return {"success": False, "error": _safe(e, api_key), "model_url": None, "stl_url": None, "cost_usd": 0}


def check_tripo3d_status(task_id: str) -> Dict:
    api_key = _load_env_key("TRIPO3D_API_KEY")
    if not api_key:
        return {"success": False, "error": "لا يوجد مفتاح API"}
    try:
        resp = requests.get(f"{TRIPO_BASE}/tasks/{task_id}", headers={"Authorization": f"Bearer {api_key}"}, timeout=60)
        resp.raise_for_status()
        task = resp.json().get("data") or {}
        out = task.get("output") or {}
        model_url = out.get("model_url") or out.get("pbr_model") or out.get("model") or out.get("base_model") or ""
        status = str(task.get("status", "unknown")).lower()
        if status == "success":
            status = "succeeded"
        return {"success": True, "status": status,
                "progress": task.get("progress", 0) or 0, "model_url": model_url, "stl_url": None,
                "preview_url": out.get("rendered_image_url") or out.get("rendered_image") or "",
                "credits": task.get("credits_consumed")}
    except Exception as e:
        return {"success": False, "error": _safe(e, api_key)}
