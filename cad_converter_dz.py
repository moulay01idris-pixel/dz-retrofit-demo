# cad_converter_dz.py — DZ-RetroFit v25.8 — محرك تحويل الصور إلى AutoCAD (DXF)
# ★ v25.8: analyze_precise() = تتبع دقيق بـ OpenCV | النماذج عبر llm_hub أولاً | معرّفات نماذج محدّثة | .env بـ utf-8-sig
# ✅ الإصلاحات في v25.3:
#    1) وضع "منتج/جسم" (Product Tracing) — يتتبع كونتور أي صورة (كرسي، باب، قطعة...) بدل رفضها
#    2) Auto-Switch — إذا رفض النموذج الصورة في وضع المخطط يحاول تلقائياً وضع المنتج
#    3) بحث ويب مجاني (DuckDuckGo) + تقدير أبعاد حقيقية بالذكاء الاصطناعي
#    4) تطبيق مقاسات يدوية أو تقديرية على الرسم (Scaling + إزاحة للأصل)
#    5) إصلاح Clamp الذي كان يحذف الإحداثيات الكبيرة (>1000mm)
# Created for: Karami — Djelfa Business Incubator (Decision 1275)

import os
import io
import re
import json
import base64
import requests
from typing import Dict, List, Optional, Tuple
from datetime import datetime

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
        with open(env_path, "r", encoding="utf-8-sig") as f:
            for line in f:
                if line.startswith(f"{key_name}="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    except Exception:
        pass
    return ""

# ═══════════════════════════════════════════════════════════════
# نظام البرومبت الهندسي — وضع المخططات (كما في ملف البرومبت الأصلي)
# ═══════════════════════════════════════════════════════════════

BLUEPRINT_PROMPT = """You are an expert AI agent that converts engineering drawing IMAGES into editable CAD geometry.

YOUR TASK:
Analyze the uploaded image (architectural plan, structural drawing, site plan, road plan, drainage plan, survey, or any 2D technical drawing) and extract REAL geometric entities. Rebuild the drawing as vector geometry — NEVER treat the image as a raster to embed.

ENTITY TYPES to extract (only what you can see with confidence):
1. Lines and Polylines (walls, boundaries, roads, edges)
2. Circles and Arcs
3. Text via OCR (dimensions, labels, room names, levels) — Arabic AND English, keep original content exactly, never guess unclear text
4. Dimensions (as text + optional measurement lines)
5. Grid/Center lines
6. Hatches/contours if clearly visible

COORDINATE SYSTEM (STRICT):
- The image is mapped to a normalized grid 0→1000 on both axes.
- Origin (0,0) = BOTTOM-LEFT corner of the image. X → right, Y → up.
- Estimate every entity's position on this grid from the image.

SCALING (priority order):
1. Clear numeric dimensions in the image
2. Scale bar
3. Known coordinates or levels
4. Unit info in the drawing
5. If scale cannot be determined: set "scale_verified": false and "scale_note": "Scale Unverified" — NEVER invent a scale.

CLEANUP RULES:
- Remove duplicate lines
- Merge connected collinear lines when geometrically correct
- Close closed Polylines
- Preserve right angles when clearly visible
- Do NOT change the original design without evidence from the image

RULES (CRITICAL):
- Output ONLY a raw JSON object. No markdown, no ``` fences, no explanations.
- Do NOT invent entities that are not visible.
- Uncertain elements go into the "review" array — never guess them.
- Give a confidence percentage per group in "confidence".
- Use standard layers: A-WALL, A-DOOR, A-WINDOW, A-TEXT, A-DIMS, A-GRID, S-COLUMN, C-ROAD, C-DRAINAGE, C-CONTOUR, C-BOUNDARY, C-UTILITIES, 0

REQUIRED JSON SCHEMA (fill what exists, empty arrays otherwise):
{
  "title": "drawing title",
  "units": "mm",
  "scale_note": "e.g. 1:100 or Scale Unverified",
  "scale_verified": false,
  "layers": ["A-WALL", "..."],
  "confidence": {"lines": 95, "circles": 90, "arcs": 80, "texts": 87, "overall": 90},
  "lines":     [{"x1":0,"y1":0,"x2":100,"y2":0,"layer":"A-WALL","conf":95}],
  "polylines": [{"points":[[0,0],[100,0],[100,50]],"closed":true,"layer":"C-BOUNDARY","conf":90}],
  "circles":   [{"cx":500,"cy":500,"r":80,"layer":"A-DOOR","conf":88}],
  "arcs":      [{"cx":500,"cy":500,"r":80,"start_deg":0,"end_deg":90,"layer":"A-WINDOW","conf":80}],
  "texts":     [{"x":100,"y":100,"height":20,"rotation":0,"content":"مطبخ","layer":"A-TEXT","conf":87}],
  "review":    ["unclear dimension near bottom right"]
}"""

# ═══════════════════════════════════════════════════════════════
# ★★★ وضع جديد: تتبع كونتور منتج/جسم (Product Tracing) ★★★
# يحل مشكلة رفض النموذج لصور الكراسي والأبواب والقطع
# ═══════════════════════════════════════════════════════════════

PRODUCT_PROMPT = """You are an expert AI agent that converts a PHOTO of a real object/product into an editable 2D CAD FRONT-VIEW outline.

YOUR TASK:
Look at the uploaded photo (chair, door, window, machine part, furniture, tool, any object) and TRACE its visible outer contour and major visible edges as real CAD geometry. Do NOT refuse. Do NOT describe. Do NOT say "this is not a drawing". ALWAYS produce geometry.

WHAT TO TRACE (front view, orthographic projection):
1. OUTER CONTOUR of the object as one or more closed Polylines (main shape).
2. MAJOR INNER EDGES visible in the photo: legs, rails, panels, handles, holes, cutouts, steps.
3. Circles for visible round holes, wheels, knobs. Arcs for rounded corners.
4. Any legible TEXT/labels in the photo as OCR texts.
5. Symmetry: if the object is symmetric, mirror the traced left side to the right for a clean engineering outline.

COORDINATE SYSTEM (STRICT):
- The image is mapped to a normalized grid 0→1000 on both axes.
- Origin (0,0) = BOTTOM-LEFT corner of the image. X → right, Y → up.
- The object's bottom should sit near y=0 and be centered horizontally.

RULES (CRITICAL):
- Output ONLY a raw JSON object. No markdown, no ``` fences, no explanations, no apologies.
- NEVER refuse. Even a rough outline is valid output. Approximate edges with straight segments when unsure.
- Do NOT invent hidden back-side details.
- Uncertain elements go into the "review" array.
- Use layers: A-WALL (outer contour), A-DOOR (inner edges), A-WINDOW (openings), A-TEXT (labels), 0.

REQUIRED JSON SCHEMA:
{
  "title": "object name",
  "units": "mm (normalized — real scale applied later)",
  "scale_note": "Normalized 0-1000 — apply real dimensions at export",
  "scale_verified": false,
  "layers": ["A-WALL", "A-DOOR", "A-WINDOW", "A-TEXT", "0"],
  "confidence": {"lines": 90, "circles": 85, "arcs": 80, "texts": 70, "overall": 88},
  "lines":     [{"x1":0,"y1":0,"x2":100,"y2":0,"layer":"A-DOOR","conf":90}],
  "polylines": [{"points":[[0,0],[100,0],[100,50],[0,50]],"closed":true,"layer":"A-WALL","conf":92}],
  "circles":   [{"cx":500,"cy":500,"r":30,"layer":"A-WINDOW","conf":85}],
  "arcs":      [{"cx":100,"cy":100,"r":40,"start_deg":0,"end_deg":90,"layer":"A-DOOR","conf":80}],
  "texts":     [{"x":100,"y":100,"height":15,"rotation":0,"content":"label","layer":"A-TEXT","conf":70}],
  "review":    ["leg angle approximate"]
}"""

# ═══════════════════════════════════════════════════════════════
# موديلات الرؤية العاملة على OpenRouter (2026)
# ═══════════════════════════════════════════════════════════════

VISION_MODELS = {
    "gemini-flash": {
        "model_id": "google/gemini-3.5-flash",
        "label": "🚀 Gemini 3.5 Flash — موصى به (سريع + يدعم العربية)",
        "cost_note": "~$0.0001/صورة",
    },
    "gemini-3.5": {
        "model_id": "google/gemini-3.1-flash-lite",
        "label": "⚡ Gemini 3.1 Flash-Lite — أخف وأرخص",
        "cost_note": "~$0.0003/صورة",
    },
    "gpt4o-mini": {
        "model_id": "openai/gpt-4o-mini",
        "label": "🧠 GPT-4o mini — دقة جيدة ورخيص",
        "cost_note": "~$0.0005/صورة",
    },
    "gpt4o": {
        "model_id": "openai/gpt-4o",
        "label": "🎯 GPT-4o — الأدق للمخططات المعقدة",
        "cost_note": "~$0.005/صورة",
    },
}

FALLBACK_ORDER = ["gemini-flash", "gemini-3.5", "gpt4o-mini", "gpt4o"]

# ═══════════════════════════════════════════════════════════════
# ضغط تلقائي للصور الكبيرة
# ═══════════════════════════════════════════════════════════════

def _prepare_image_bytes(image_bytes: bytes, mime: str, max_bytes: int = 1_800_000,
                         max_side: int = 1568) -> Tuple[bytes, str]:
    if len(image_bytes) <= max_bytes:
        return image_bytes, mime
    try:
        from PIL import Image
        img = Image.open(io.BytesIO(image_bytes))
        if max(img.size) > max_side:
            ratio = max_side / max(img.size)
            new_size = (max(1, int(img.width * ratio)), max(1, int(img.height * ratio)))
            img = img.resize(new_size, Image.LANCZOS)
        if img.mode in ("RGBA", "P", "LA"):
            bg = Image.new("RGB", img.size, (255, 255, 255))
            bg.paste(img, mask=img.split()[-1] if img.mode != "P" else None)
            img = bg
        elif img.mode != "RGB":
            img = img.convert("RGB")
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=88, optimize=True)
        out = buf.getvalue()
        if len(out) < len(image_bytes):
            return out, "image/jpeg"
    except Exception:
        pass
    return image_bytes, mime

# ═══════════════════════════════════════════════════════════════
# 1) استدعاء نموذج الرؤية — مع Auto-Fallback بين الموديلات
# ═══════════════════════════════════════════════════════════════

def _call_vision_model(image_bytes: bytes, mime: str, model_key: str,
                       mode: str = "blueprint", specs: str = "") -> Dict:
    api_key = _load_env_key("OPENROUTER_API_KEY")
    if not api_key:
        return {"success": False, "error": "مفتاح OPENROUTER_API_KEY غير موجود في .env"}

    model_id = VISION_MODELS.get(model_key, VISION_MODELS["gemini-flash"])["model_id"]
    prep_bytes, prep_mime = _prepare_image_bytes(image_bytes, mime)
    b64 = base64.b64encode(prep_bytes).decode("utf-8")
    data_uri = f"data:{prep_mime};base64,{b64}"

    system = BLUEPRINT_PROMPT if mode == "blueprint" else PRODUCT_PROMPT
    if specs and specs.strip():
        system += f"\n\nADDITIONAL CONTEXT FROM USER (use it to name the object/drawing correctly):\n{specs.strip()}\n"

    payload = {
        "model": model_id,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": [
                {"type": "text", "text": "Extract the CAD entities from this image. Output ONLY the JSON object."},
                {"type": "image_url", "image_url": {"url": data_uri}},
            ]},
        ],
        "temperature": 0.0,
        "max_tokens": 4000,
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://dz-retrofit.local",
        "X-Title": "DZ-RetroFit CAD Converter",
    }

    try:
        resp = requests.post("https://openrouter.ai/api/v1/chat/completions",
                             headers=headers, json=payload, timeout=180)
        if resp.status_code != 200:
            return {"success": False,
                    "error": f"OpenRouter {resp.status_code}: {resp.text[:200]}",
                    "model_id": model_id,
                    "retryable": resp.status_code in (400, 404, 408, 429, 500, 502, 503)}
        raw = resp.json()["choices"][0]["message"]["content"]
        parsed = _extract_json(raw)
        if parsed is None:
            return {"success": False,
                    "error": "النموذج لم يُرجع JSON صالحاً",
                    "model_id": model_id, "retryable": True}
        return {"success": True, "data": parsed, "model_used": model_id}
    except requests.exceptions.Timeout:
        return {"success": False, "error": "انتهت مهلة الاتصال", "model_id": model_id, "retryable": True}
    except Exception as e:
        return {"success": False, "error": str(e), "model_id": model_id, "retryable": False}


def _call_vision_via_hub(image_bytes: bytes, mime: str, mode: str, specs: str):
    """يستعمل llm_hub_dz (Gemini المباشر أو OpenRouter بالقوائم الحيّة). يعيد None إن لم يتوفر."""
    try:
        import llm_hub_dz as hub
        if not hub.available(vision=True):
            return None
    except Exception:
        return None
    system = BLUEPRINT_PROMPT if mode == "blueprint" else PRODUCT_PROMPT
    if specs and specs.strip():
        system += f"\n\nADDITIONAL CONTEXT FROM USER (use it to name the object/drawing correctly):\n{specs.strip()}\n"
    prep_bytes, prep_mime = _prepare_image_bytes(image_bytes, mime)
    try:
        text, source, _ = hub.vision(system, "Extract the CAD entities from this image. Output ONLY the JSON object.",
                                     prep_bytes, prep_mime)
    except Exception as e:
        return {"success": False, "error": str(e), "retryable": True}
    parsed = hub.extract_json(text)
    if parsed is None:
        return {"success": False, "error": "النموذج لم يُرجع JSON صالحاً", "retryable": True}
    return {"success": True, "data": parsed, "model_used": source}


def _try_models(image_bytes: bytes, mime: str, model_key: str,
                mode: str, specs: str) -> Dict:
    attempts = []
    if model_key in VISION_MODELS:
        attempts.append(model_key)
    for k in FALLBACK_ORDER:
        if k not in attempts:
            attempts.append(k)
    errors = []
    hub_res = _call_vision_via_hub(image_bytes, mime, mode, specs)
    if hub_res is not None:
        if hub_res.get("success"):
            hub_res.update({"attempts": 1, "fallback_used": False, "mode": mode})
            return hub_res
        errors.append(f"[llm_hub] {hub_res['error']}")
    for key in attempts:
        res = _call_vision_model(image_bytes, mime, key, mode, specs)
        if res["success"]:
            res["attempts"] = len(errors) + 1
            res["fallback_used"] = key != model_key
            res["mode"] = mode
            return res
        errors.append(f"[{VISION_MODELS[key]['model_id']}] {res['error']}")
        if not res.get("retryable", False):
            break
    return {"success": False,
            "error": "فشلت كل نماذج الرؤية. المحاولات:\n" + "\n".join(errors)}


def count_entities(data: Dict) -> int:
    try:
        return (len(data.get("lines", [])) + len(data.get("polylines", [])) +
                len(data.get("circles", [])) + len(data.get("arcs", [])) +
                len(data.get("texts", [])))
    except Exception:
        return 0


def analyze_drawing_image(image_bytes: bytes, mime: str, model_key: str = "gemini-flash",
                          mode: str = "blueprint", specs: str = "",
                          auto_product_fallback: bool = True) -> Dict:
    """
    يحلل الصورة.
    - mode="blueprint" للمخططات الهندسية، mode="product" لصور المنتجات/الأجسام.
    - auto_product_fallback: إذا رفض النموذج الصورة (0 عناصر) في وضع المخطط،
      يعيد المحاولة تلقائياً في وضع المنتج.
    """
    res = _try_models(image_bytes, mime, model_key, mode, specs)

    # ★ إصلاح الملف الفارغ: محاولة تلقائية بوضع المنتج عند الرفض
    if (auto_product_fallback and res.get("success")
            and mode == "blueprint" and count_entities(res["data"]) == 0):
        res2 = _try_models(image_bytes, mime, model_key, "product", specs)
        if res2.get("success") and count_entities(res2["data"]) > 0:
            res2["auto_switched"] = True
            return res2
    return res


def _extract_json(text: str) -> Optional[Dict]:
    text = text.strip()
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except Exception:
        return None

# ═══════════════════════════════════════════════════════════════
# ★★★ جديد: بحث ويب مجاني عن الأبعاد التقريبية + تقدير بالذكاء الاصطناعي ★★★
# ═══════════════════════════════════════════════════════════════

def _has_arabic(text: str) -> bool:
    return bool(re.search(r'[\u0600-\u06FF]', text))


def _translate_specs_to_english(specs: str) -> str:
    """يترجم المواصفات للإنجليزية عبر OpenRouter لتحسين نتائج البحث."""
    api_key = _load_env_key("OPENROUTER_API_KEY")
    if not api_key or not _has_arabic(specs):
        return specs
    try:
        resp = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={"model": "openai/gpt-4o-mini",
                  "messages": [{"role": "system", "content": "Translate to English. Output ONLY the translation."},
                               {"role": "user", "content": specs}],
                  "max_tokens": 200, "temperature": 0},
            timeout=30)
        if resp.status_code == 200:
            txt = resp.json()["choices"][0]["message"]["content"].strip()
            if txt and not _has_arabic(txt):
                return txt
    except Exception:
        pass
    return specs


def web_search_snippets(query: str, max_results: int = 6) -> List[Dict]:
    """بحث مجاني عبر DuckDuckGo (بدون مفتاح). يعيد قائمة عناوين+مقتطفات."""
    results = []
    try:
        resp = requests.post(
            "https://html.duckduckgo.com/html/",
            data={"q": query},
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
            timeout=20)
        if resp.status_code == 200:
            titles = re.findall(r'class="result__a"[^>]*>(.*?)</a>', resp.text)
            snippets = re.findall(r'class="result__snippet"[^>]*>(.*?)</a>', resp.text, re.DOTALL)
            for i in range(min(len(titles), len(snippets), max_results)):
                t = re.sub(r'<[^>]+>', '', titles[i]).strip()
                s = re.sub(r'<[^>]+>', '', snippets[i]).strip()
                if t or s:
                    results.append({"title": t, "snippet": s})
    except Exception:
        pass
    return results


def ai_estimate_dimensions(specs: str, snippets: List[Dict]) -> Dict:
    """
    يستقبل مواصفات الشيء + مقتطفات بحث، ويعيد أبعاداً تقديرية بالمليمتر.
    يعمل حتى بدون إنترنت (يعتمد على معرفة النموذج) لكن البحث يحسّن الدقة.
    """
    api_key = _load_env_key("OPENROUTER_API_KEY")
    if not api_key:
        return {"success": False, "error": "مفتاح OPENROUTER_API_KEY غير موجود في .env"}

    en_specs = _translate_specs_to_english(specs)
    ctx = ""
    if snippets:
        ctx = "WEB SEARCH RESULTS:\n" + "\n".join(
            f"- {s['title']}: {s['snippet']}" for s in snippets[:8])

    prompt = f"""You are a product dimensions researcher for engineering CAD work.
Given the object specifications (and optional web search results), estimate the TYPICAL REAL-WORLD overall dimensions in millimeters.

OBJECT SPECS:
{en_specs}

{ctx}

RULES:
- Output ONLY a raw JSON object. No markdown, no explanations.
- Use typical/standard real-world sizes for this kind of object.
- width_mm = left-to-right (X), height_mm = bottom-to-top (Y), depth_mm = front-to-back (optional, null if unknown).

REQUIRED JSON SCHEMA:
{{"width_mm": 450, "height_mm": 900, "depth_mm": 450, "note": "standard dining chair", "confidence": "high|medium|low"}}"""

    try:
        resp = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={"model": "openai/gpt-4o-mini",
                  "messages": [{"role": "system", "content": "You extract typical product dimensions. Output ONLY valid JSON."},
                               {"role": "user", "content": prompt}],
                  "max_tokens": 300, "temperature": 0},
            timeout=60)
        if resp.status_code != 200:
            return {"success": False, "error": f"OpenRouter {resp.status_code}: {resp.text[:150]}"}
        raw = resp.json()["choices"][0]["message"]["content"]
        parsed = _extract_json(raw)
        if not parsed:
            return {"success": False, "error": "تعذّر استخراج JSON للأبعاد"}
        for k in ("width_mm", "height_mm", "depth_mm"):
            try:
                if parsed.get(k) is not None:
                    parsed[k] = float(parsed[k])
            except Exception:
                parsed[k] = None
        parsed["success"] = True
        parsed["searched_web"] = bool(snippets)
        return parsed
    except Exception as e:
        return {"success": False, "error": str(e)}


def search_and_estimate(specs: str) -> Dict:
    """الواجهة الموحدة: ترجمة → بحث ويب → تقدير أبعاد."""
    if not specs or len(specs.strip()) < 3:
        return {"success": False, "error": "اكتب مواصفات الشيء أولاً (مثال: كرسي خشبي طعام عادي)"}
    en_specs = _translate_specs_to_english(specs)
    query = f"{en_specs} typical dimensions size mm specifications"
    snippets = web_search_snippets(query)
    est = ai_estimate_dimensions(specs, snippets)
    est["snippets_found"] = len(snippets)
    return est

# ═══════════════════════════════════════════════════════════════
# ★★★ جديد: تطبيق المقاسات الحقيقية على الرسم (Scaling + إزاحة للأصل) ★★★
# ═══════════════════════════════════════════════════════════════

def _entity_bbox(ent: Dict) -> Optional[Tuple[float, float, float, float]]:
    xs, ys = [], []
    for e in ent["lines"]:
        xs += [e["x1"], e["x2"]]; ys += [e["y1"], e["y2"]]
    for p in ent["polylines"]:
        for pt in p["points"]:
            xs.append(pt[0]); ys.append(pt[1])
    for e in ent["circles"]:
        xs += [e["cx"] - e["r"], e["cx"] + e["r"]]
        ys += [e["cy"] - e["r"], e["cy"] + e["r"]]
    for e in ent["arcs"]:
        xs += [e["cx"] - e["r"], e["cx"] + e["r"]]
        ys += [e["cy"] - e["r"], e["cy"] + e["r"]]
    for e in ent["texts"]:
        xs.append(e["x"]); ys.append(e["y"])
    if not xs:
        return None
    return min(xs), min(ys), max(xs), max(ys)


def normalize_and_scale(data: Dict, target_width_mm: float = None,
                        target_height_mm: float = None) -> Dict:
    """
    يحوّل إحداثيات 0-1000 إلى وحدات حقيقية بالمم:
    1) يحسب المربع المحيط (bbox) للعناصر
    2) يحدد معامل القياس من العرض أو الارتفاع المطلوب
    3) يزيح الرسم بحيث يبدأ من (0,0)
    يعيد dict جديد + معلومات المقياس. إذا لم تُعطَ مقاسات يعيد البيانات كما هي.
    """
    ent = _norm_entities(data)
    bbox = _entity_bbox(ent)
    info = {"scale_applied": 1.0, "bbox_before": bbox, "offset": (0.0, 0.0),
            "applied_width_mm": None, "applied_height_mm": None}
    if bbox is None:
        return {"__data__": data, "__info__": info}

    minx, miny, maxx, maxy = bbox
    w = maxx - minx
    h = maxy - miny
    s = 1.0
    if target_width_mm and w > 0:
        s = float(target_width_mm) / w
        info["applied_width_mm"] = float(target_width_mm)
        if target_height_mm:
            info["applied_height_mm"] = float(target_height_mm)
    elif target_height_mm and h > 0:
        s = float(target_height_mm) / h
        info["applied_height_mm"] = float(target_height_mm)

    info["scale_applied"] = s
    info["offset"] = (minx * s, miny * s)
    info["units"] = "mm (scaled)" if s != 1.0 else "normalized 0-1000"

    def tx(x): return x * s - minx * s
    def ty(y): return y * s - miny * s

    new_data = {
        "title": data.get("title", ""),
        "units": "mm" if s != 1.0 else "normalized 0-1000",
        "scale_note": info["units"],
        "scale_verified": s != 1.0,
        "layers": ent["layers"],
        "lines":     [{"x1": tx(e["x1"]), "y1": ty(e["y1"]),
                       "x2": tx(e["x2"]), "y2": ty(e["y2"]),
                       "layer": e["layer"]} for e in ent["lines"]],
        "polylines": [{"points": [[tx(p[0]), ty(p[1])] for p in pl["points"]],
                       "closed": pl["closed"], "layer": pl["layer"]} for pl in ent["polylines"]],
        "circles":   [{"cx": tx(e["cx"]), "cy": ty(e["cy"]), "r": e["r"] * s, "layer": e["layer"]}
                      for e in ent["circles"]],
        "arcs":      [{"cx": tx(e["cx"]), "cy": ty(e["cy"]), "r": e["r"] * s,
                       "start_deg": e["a0"], "end_deg": e["a1"], "layer": e["layer"]}
                      for e in ent["arcs"]],
        "texts":     [{"x": tx(e["x"]), "y": ty(e["y"]), "height": e["h"] * s,
                       "rotation": e["rot"], "content": e["content"], "layer": e["layer"]}
                      for e in ent["texts"]],
        "review": data.get("review", []) if isinstance(data.get("review"), list) else [],
        "confidence": data.get("confidence", {}) if isinstance(data.get("confidence"), dict) else {},
    }
    return {"__data__": new_data, "__info__": info}

# ═══════════════════════════════════════════════════════════════
# 2) بناء ملف DXF — ezDxf إن توفّر، وإلا كاتب R12 مدمج
# ═══════════════════════════════════════════════════════════════

DEFAULT_LAYER_COLORS = {
    "A-WALL": 7, "A-DOOR": 3, "A-WINDOW": 4, "A-TEXT": 2, "A-DIMS": 6,
    "A-GRID": 8, "S-COLUMN": 1, "S-BEAM": 5, "C-ROAD": 9, "C-DRAINAGE": 5,
    "C-CONTOUR": 3, "C-BOUNDARY": 6, "C-UTILITIES": 4, "0": 7,
}

def _sanitize_layer(name: str) -> str:
    name = re.sub(r'[^A-Za-z0-9_\-]', '_', str(name))[:31]
    return name or "0"


def _f(v, default=0.0) -> float:
    """تحويل آمن لرقم عائم."""
    try:
        return float(v)
    except Exception:
        return default


def _ar(text: str) -> str:
    """Escape Arabic chars to backslash-U+XXXX for AutoCAD compatibility."""
    out = []
    for ch in str(text):
        if '\u0600' <= ch <= '\u06FF' or ch in '،؛؟ـ':
            out.append("\\U+%04X" % ord(ch))
        else:
            out.append(ch)
    return "".join(out)


def _norm_entities(data: Dict) -> Dict:
    # ★ FIX: لا نحصر الإحداثيات في 0-1000 — نسمح بأي قيمة (وحدات مم حقيقية)
    def clamp(v, lo=-1e12, hi=1e12):
        try:
            return max(lo, min(hi, float(v)))
        except Exception:
            return 0.0
    lines = []
    for e in data.get("lines", [])[:2000]:
        try:
            lines.append({"x1": clamp(e["x1"]), "y1": clamp(e["y1"]),
                          "x2": clamp(e["x2"]), "y2": clamp(e["y2"]),
                          "layer": _sanitize_layer(e.get("layer", "0"))})
        except Exception:
            continue
    polylines = []
    for e in data.get("polylines", [])[:500]:
        try:
            pts = [[clamp(p[0]), clamp(p[1])] for p in e["points"][:200] if len(p) >= 2]
            if len(pts) >= 2:
                polylines.append({"points": pts, "closed": bool(e.get("closed", False)),
                                  "layer": _sanitize_layer(e.get("layer", "0"))})
        except Exception:
            continue
    circles = []
    for e in data.get("circles", [])[:500]:
        try:
            circles.append({"cx": clamp(e["cx"]), "cy": clamp(e["cy"]),
                            "r": max(0.01, _f(e["r"], 1.0)),
                            "layer": _sanitize_layer(e.get("layer", "0"))})
        except Exception:
            continue
    arcs = []
    for e in data.get("arcs", [])[:300]:
        try:
            arcs.append({"cx": clamp(e["cx"]), "cy": clamp(e["cy"]),
                         "r": max(0.01, _f(e["r"], 1.0)),
                         "a0": _f(e.get("start_deg", 0)), "a1": _f(e.get("end_deg", 90)),
                         "layer": _sanitize_layer(e.get("layer", "0"))})
        except Exception:
            continue
    texts = []
    for e in data.get("texts", [])[:500]:
        try:
            content = str(e.get("content", "")).strip()
            if content:
                texts.append({"x": clamp(e["x"]), "y": clamp(e["y"]),
                              "h": max(0.5, _f(e.get("height", 15))),
                              "rot": _f(e.get("rotation", 0)),
                              "content": content[:200],
                              "layer": _sanitize_layer(e.get("layer", "A-TEXT"))})
        except Exception:
            continue
    all_layers = sorted({e["layer"] for grp in (lines, circles, arcs, texts) for e in grp} |
                        {p["layer"] for p in polylines} |
                        {_sanitize_layer(l) for l in data.get("layers", []) if l} |
                        set(DEFAULT_LAYER_COLORS.keys()))
    return {"lines": lines, "polylines": polylines, "circles": circles,
            "arcs": arcs, "texts": texts, "layers": all_layers,
            "units": str(data.get("units", "") or "")}


def build_dxf(data: Dict, scale: float = 1.0) -> bytes:
    ent = _norm_entities(data)
    try:
        import ezdxf
        return _build_with_ezdxf(ent, scale)
    except ImportError:
        return _build_r12_fallback(ent, scale)


def _build_with_ezdxf(ent: Dict, scale: float) -> bytes:
    import ezdxf
    doc = ezdxf.new("R2010")
    # ★ v25.22 — الوحدة تُعلن بصدق: mm فقط إن كانت الإحداثيات مليمترات فعلية
    _units = str(ent.get("units", "") or "").lower()
    doc.header["$INSUNITS"] = 6 if ("mm" in _units or "millim" in _units) else 0  # 0 = بلا وحدة
    msp = doc.modelspace()
    for lname in ent["layers"]:
        color = DEFAULT_LAYER_COLORS.get(lname, 7)
        if lname not in doc.layers:
            doc.layers.add(lname, color=color)
    for e in ent["lines"]:
        msp.add_line((e["x1"]*scale, e["y1"]*scale), (e["x2"]*scale, e["y2"]*scale),
                     dxfattribs={"layer": e["layer"]})
    for e in ent["polylines"]:
        pts = [(p[0]*scale, p[1]*scale) for p in e["points"]]
        msp.add_lwpolyline(pts, close=e["closed"], dxfattribs={"layer": e["layer"]})
    for e in ent["circles"]:
        msp.add_circle((e["cx"]*scale, e["cy"]*scale), e["r"]*scale, dxfattribs={"layer": e["layer"]})
    for e in ent["arcs"]:
        msp.add_arc((e["cx"]*scale, e["cy"]*scale), e["r"]*scale, e["a0"], e["a1"],
                    dxfattribs={"layer": e["layer"]})
    for e in ent["texts"]:
        # ★ v25.22 — كان النص يُكتب بلا insert ⇒ كل النصوص تتكدّس في (0,0).
        msp.add_text(_ar(e["content"]), dxfattribs={"layer": e["layer"],
                                                    "height": e["h"] * scale,
                                                    "rotation": e["rot"],
                                                    "insert": (e["x"] * scale, e["y"] * scale)})
    buf = io.StringIO()
    doc.write(buf)
    return buf.getvalue().encode("utf-8")


def _build_r12_fallback(ent: Dict, scale: float) -> bytes:
    out = io.StringIO()
    w = out.write

    def pair(code, val):
        w(f"{code}\n{val}\n")

    pair(0, "SECTION"); pair(2, "HEADER"); pair(9, "$ACADVER"); pair(1, "AC1009")
    pair(9, "$DWGCODEPAGE"); pair(3, "ANSI_1256"); pair(0, "ENDSEC")
    pair(0, "SECTION"); pair(2, "TABLES")
    pair(0, "TABLE"); pair(2, "LTYPE"); pair(70, 1)
    pair(0, "LTYPE"); pair(2, "CONTINUOUS"); pair(70, 0); pair(3, "Solid line")
    pair(72, 65); pair(73, 0); pair(40, 0.0)
    pair(0, "ENDTAB")
    pair(0, "TABLE"); pair(2, "STYLE"); pair(70, 1)
    pair(0, "STYLE"); pair(2, "STANDARD"); pair(70, 0); pair(40, 0.0)
    pair(41, 1.0); pair(50, 0.0)
    pair(71, 0); pair(42, 2.5); pair(3, "txt"); pair(4, "")
    pair(0, "ENDTAB")
    pair(0, "TABLE"); pair(2, "LAYER"); pair(70, len(ent["layers"]))
    for i, lname in enumerate(ent["layers"]):
        pair(0, "LAYER"); pair(2, lname); pair(70, 0)
        pair(62, DEFAULT_LAYER_COLORS.get(lname, 7 + i % 6)); pair(6, "CONTINUOUS")
    pair(0, "ENDTAB")
    pair(0, "ENDSEC")
    pair(0, "SECTION"); pair(2, "BLOCKS"); pair(0, "ENDSEC")
    pair(0, "SECTION"); pair(2, "ENTITIES")
    s = scale
    for e in ent["lines"]:
        pair(0, "LINE"); pair(8, e["layer"])
        pair(10, round(e["x1"]*s, 3)); pair(20, round(e["y1"]*s, 3)); pair(30, 0.0)
        pair(11, round(e["x2"]*s, 3)); pair(21, round(e["y2"]*s, 3)); pair(31, 0.0)
    for e in ent["polylines"]:
        pair(0, "POLYLINE"); pair(8, e["layer"]); pair(66, 1)
        pair(70, 1 if e["closed"] else 0)
        for p in e["points"]:
            pair(0, "VERTEX"); pair(8, e["layer"])
            pair(10, round(p[0]*s, 3)); pair(20, round(p[1]*s, 3)); pair(30, 0.0)
        pair(0, "SEQEND")
    for e in ent["circles"]:
        pair(0, "CIRCLE"); pair(8, e["layer"])
        pair(10, round(e["cx"]*s, 3)); pair(20, round(e["cy"]*s, 3))
        pair(30, 0.0); pair(40, round(e["r"]*s, 3))
    for e in ent["arcs"]:
        pair(0, "ARC"); pair(8, e["layer"])
        pair(10, round(e["cx"]*s, 3)); pair(20, round(e["cy"]*s, 3)); pair(30, 0.0)
        pair(40, round(e["r"]*s, 3)); pair(50, round(e["a0"], 2)); pair(51, round(e["a1"], 2))
    for e in ent["texts"]:
        pair(0, "TEXT"); pair(8, e["layer"]); pair(7, "STANDARD")
        pair(10, round(e["x"]*s, 3)); pair(20, round(e["y"]*s, 3)); pair(30, 0.0)
        pair(40, round(e["h"]*s, 3)); pair(1, _ar(e["content"])); pair(50, round(e["rot"], 2))
    pair(0, "ENDSEC"); pair(0, "EOF")
    return out.getvalue().encode("utf-8")

# ═══════════════════════════════════════════════════════════════
# 3) معاينة PNG للرسم الناتج
# ═══════════════════════════════════════════════════════════════

def render_preview_png(dxf_bytes: bytes) -> Optional[bytes]:
    try:
        import ezdxf
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from ezdxf.addons.drawing import RenderContext, Frontend
        from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
        doc = ezdxf.read(io.StringIO(dxf_bytes.decode("utf-8")))
        msp = doc.modelspace()
        fig = plt.figure(figsize=(10, 8), dpi=110, facecolor="#0A0C10")
        ax = fig.add_axes([0, 0, 1, 1])
        ax.set_facecolor("#0A0C10")
        ctx = RenderContext(doc)
        Frontend(ctx, MatplotlibBackend(ax)).draw_layout(msp, finalize=True)
        buf = io.BytesIO()
        fig.savefig(buf, format="png", facecolor="#0A0C10")
        plt.close(fig)
        return buf.getvalue()
    except Exception:
        return None

# ═══════════════════════════════════════════════════════════════
# 4) تقرير الاستخراج
# ═══════════════════════════════════════════════════════════════

def build_extraction_report(data: Dict, model_used: str) -> Dict:
    ent = _norm_entities(data)
    conf = data.get("confidence", {}) if isinstance(data.get("confidence"), dict) else {}
    return {
        "title": data.get("title", "رسم بدون عنوان"),
        "units": data.get("units", "mm"),
        "scale_note": data.get("scale_note", "Scale Unverified"),
        "scale_verified": bool(data.get("scale_verified", False)),
        "counts": {
            "lines": len(ent["lines"]), "polylines": len(ent["polylines"]),
            "circles": len(ent["circles"]), "arcs": len(ent["arcs"]),
            "texts": len(ent["texts"]), "layers": len(ent["layers"]),
        },
        "confidence": conf,
        "review": data.get("review", [])[:20] if isinstance(data.get("review"), list) else [],
        "model_used": model_used,
        "generated_at": datetime.now().isoformat()[:19],
    }


# ═══════════════════════════════════════════════════════════════
# ★ v25.8 — التتبع الدقيق بـ OpenCV (الهندسة من البكسلات، والذكاء للنصوص فقط)
# ═══════════════════════════════════════════════════════════════
def analyze_precise(image_bytes: bytes, mime: str, mode: str = "blueprint", specs: str = "",
                    detail: int = 2, use_ai_text: bool = False, snap_ortho: bool = True,
                    model_key: str = "gemini-flash") -> Dict:
    """نفس شكل analyze_drawing_image لكن بدقة البكسل: {"success","data","model_used",...,"overlay_png"}."""
    try:
        import cad_trace_cv_dz as tr
    except Exception:
        return {"success": False, "error": "ملف cad_trace_cv_dz.py غير موجود في مجلد المنصة"}
    if not tr.engine_available():
        return {"success": False, "error": "OpenCV غير مثبت — نفّذ: pip install opencv-python-headless numpy"}
    res = tr.trace_image(image_bytes, mode, detail, snap_ortho)
    if not res.get("success"):
        return res
    data, model_used = res["data"], "🎯 OpenCV تتبع دقيق"
    if specs and specs.strip():
        data["title"] = specs.strip()[:80]
    if use_ai_text and mode == "blueprint":
        ai = analyze_drawing_image(image_bytes, mime, model_key, "blueprint", specs, False)
        if ai.get("success"):
            added = tr.merge_ai_texts(data, ai["data"], res["info"])
            model_used += f" + {ai.get('model_used', 'AI')} للنصوص ({added})"
        else:
            data["review"].append("تعذّرت قراءة النصوص بالذكاء: " + str(ai.get("error", ""))[:160])
    return {"success": True, "data": data, "model_used": model_used, "info": res["info"],
            "stats": res["stats"], "overlay_png": res.get("overlay_png"), "mode": mode}
