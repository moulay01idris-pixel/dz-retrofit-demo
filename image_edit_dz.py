# image_edit_dz.py — DZ-RetroFit v25.18 — تعديل/تجديد صورة موجودة (Gemini) — قلب منصة RetroFit
# فكرتها: صوّر المبنى أو الغرفة كما هي الآن ← صف التجديد المطلوب ← يعيد Gemini الصورة بعد التجديد
# مع الحفاظ على زاوية التصوير والأبعاد. يشارك حصة Gemini ومؤقّت التبريد مع بقية الاستوديو.
# ملاحظة صادقة: لا يوجد محرك تعديل مجاني بديل حالياً؛ إن انتهت حصة Gemini ينتظر المستخدم تجددها.

import base64
import io
from typing import Dict, List, Optional

import requests
from PIL import Image

import image_engines_dz as eng

# تعديلات جاهزة شائعة عند عملاء التجديد والبناء: (التسمية العربية، التعليمة الإنجليزية)
PRESETS: Dict[str, tuple] = {
    "modern_facade": ("🏢 واجهة عصرية بخطوط نظيفة",
                      "Renovate this building into a modern contemporary facade with clean lines, new cladding "
                      "and larger glazing, keeping the same structure, footprint and openings positions"),
    "white_stone": ("🪨 كسوة حجر أبيض طبيعي",
                    "Clad the exterior walls with clean white natural stone, keep windows, doors, roof and "
                    "everything else unchanged"),
    "repaint": ("🎨 طلاء خارجي جديد (بيج دافئ)",
                "Repaint the exterior walls in a fresh warm beige finish with crisp trims, keep everything else "
                "identical"),
    "insulation": ("🧱 عزل حراري خارجي بتشطيب أنيق",
                   "Show the building after external thermal insulation (ETICS) with a smooth light render "
                   "finish and neat window reveals, keep geometry unchanged"),
    "finish_building": ("🏗️ من هيكل غير منجز إلى مبنى مكتمل",
                        "Show this unfinished concrete structure as a fully finished building: plastered and "
                        "painted walls, windows, doors, balconies railings, tidy surroundings; keep the exact "
                        "structure and floor layout"),
    "garden": ("🌿 حديقة وأشجار ومحيط مرتّب",
               "Add a landscaped garden with lawn, shrubs and a few trees and a neat paved path in front, "
               "keep the building unchanged"),
    "evening": ("🌇 مشهد مسائي بإضاءة دافئة",
                "Transform the scene to a warm evening golden hour with soft glowing interior lights, "
                "keep everything else unchanged"),
    "interior_modern": ("🛋️ تحديث داخلي عصري",
                        "Restyle this interior into a modern minimalist space with neutral palette and tasteful "
                        "furniture, keep room layout, windows, doors and perspective"),
    "new_floor": ("🪵 أرضية جديدة (خشب بلوط فاتح)",
                  "Replace the floor with light oak wood flooring, keep everything else unchanged"),
    "declutter": ("🧹 إزالة الأغراض والفوضى",
                  "Remove clutter, loose objects and debris so the space looks clean and tidy, keep structure "
                  "and finishes unchanged"),
}

_GUARD = ("Preserve the original camera angle, perspective, proportions and geometry, and keep every element "
          "that is not mentioned exactly as it is. Photorealistic, natural lighting, high detail. "
          "Return the edited image.")


def build_instruction(preset_key: str = "", extra: str = "", has_reference: bool = False) -> str:
    """يبني تعليمة التعديل: القالب الجاهز + ما كتبه المستخدم (عربي أو إنجليزي) + حارس الحفاظ على الهيكل."""
    parts: List[str] = []
    if preset_key in PRESETS:
        parts.append(PRESETS[preset_key][1] + ".")
    extra = str(extra or "").strip()
    if extra:
        parts.append(("Additional requirements: " if parts else "Edit request: ") + extra + ".")
    if not parts:
        return ""
    if has_reference:
        parts.append("The extra image(s) are style/material references only — borrow their look, "
                     "do not copy their layout.")
    parts.append(_GUARD)
    return " ".join(parts)


def _prep(raw: bytes, max_side: int = 1536) -> Optional[Dict]:
    """يصغّر الصورة ويحوّلها JPEG لتخفيف الحجم المُرسل."""
    try:
        im = Image.open(io.BytesIO(raw))
        im.load()
    except Exception:
        return None
    if im.mode != "RGB":
        im = im.convert("RGB")
    im.thumbnail((max_side, max_side), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=90)
    return {"mime_type": "image/jpeg", "data": base64.b64encode(buf.getvalue()).decode("ascii")}


def edit_image(image_bytes: bytes, instruction: str, ref_images: Optional[List[bytes]] = None,
               models: Optional[List[str]] = None, timeout: int = 200) -> Dict:
    """يعدّل الصورة عبر Gemini. يعيد {success, image_bytes, model, text} أو {success False, error}."""
    instruction = str(instruction or "").strip()
    if len(instruction) < 5:
        return {"success": False, "error": "اكتب التعديل المطلوب أو اختر تعديلاً جاهزاً."}
    api_key = eng._load_env_key("GOOGLE_GEMINI_API_KEY")
    if not api_key:
        return {"success": False, "error": "مفتاح GOOGLE_GEMINI_API_KEY غير موجود في .env — التعديل يحتاجه."}
    try:
        blocked, why = eng.engine_blocked("gemini_direct")
    except Exception:
        blocked, why = False, ""
    if blocked:
        return {"success": False, "error": why or "حصة Gemini مؤقتاً غير متاحة — جرّب بعد قليل."}
    main = _prep(image_bytes)
    if not main:
        return {"success": False, "error": "تعذّر قراءة الصورة المصدر."}
    parts: List[Dict] = [{"text": instruction}, {"inline_data": main}]
    for r in (ref_images or [])[:2]:
        p = _prep(r, 1024)
        if p:
            parts.append({"inline_data": p})
    model_list = models or list((eng.ENGINES.get("gemini_direct") or {}).get("models") or ["gemini-2.5-flash-image"])
    last_err = ""
    for m in model_list:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent"
        body = {"contents": [{"parts": parts}], "generationConfig": {"responseModalities": ["IMAGE", "TEXT"]}}
        try:
            resp = requests.post(url, params={"key": api_key}, json=body, timeout=timeout)
        except requests.exceptions.Timeout:
            last_err = "انتهت مهلة اتصال Gemini."
            continue
        except Exception as e:
            last_err = eng._mask(str(e))[:200]
            continue
        if resp.status_code == 429:
            last_err = "⏳ حصة Google اليومية للصور انتهت (429) — جرّب بعد قليل."
            try:
                eng._record_fail("gemini_direct", last_err)
            except Exception:
                pass
            continue
        if resp.status_code == 404:
            last_err = f"النموذج {m} غير متاح — جرّبنا غيره."
            continue
        if resp.status_code != 200:
            last_err = eng._mask(f"Gemini {resp.status_code}: {resp.text[:160]}")
            continue
        try:
            data = resp.json()
        except Exception:
            last_err = "ردّ غير مفهوم من Gemini."
            continue
        block = (data.get("promptFeedback") or {}).get("blockReason")
        if block:
            return {"success": False, "error": f"رفض Gemini الطلب ({block}) — عدّل الوصف أو الصورة وأعد المحاولة."}
        cand_parts = (((data.get("candidates") or [{}])[0].get("content") or {}).get("parts") or [])
        text = " ".join(str(p.get("text", "")) for p in cand_parts if p.get("text")).strip()
        for p in cand_parts:
            idata = p.get("inlineData") or p.get("inline_data")
            if idata and idata.get("data"):
                try:
                    raw = base64.b64decode(idata["data"])
                except Exception:
                    continue
                try:
                    eng._record_ok("gemini_direct")
                except Exception:
                    pass
                return {"success": True, "image_bytes": raw, "model": m, "text": text[:300]}
        last_err = ("لم يُرجع Gemini صورة" + (f" — ردّه: {eng._mask(text)[:140]}" if text else "")
                    + ". جرّب صياغة أبسط.")
    return {"success": False, "error": last_err or "فشل التعديل عبر Gemini."}
