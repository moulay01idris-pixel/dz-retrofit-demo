# -*- coding: utf-8 -*-
# modules_3d_primitives_dz.py — DZ-RetroFit v25.7 — 3D Primitives Engine (COLORED + TRUE 3D)
# ★ v25.7: مقاسات حقيقية (scale_spec_to_dimensions) | تعديل بالمحادثة (edit_spec_with_ai) | عدة صور من زوايا مختلفة
#          | إصلاح طبقات DXF للأجزاء المتكررة (الأرجل/الترسان كانت تفقد لونها) | معاينة PNG مظلَّلة
# صورة أثاث/مجسم → مواصفات هندسية ملونة → كود بايثون قابل للتنفيذ → OBJ / STL / DXF (3D Mesh)
# ★ إصلاحات v25.5:
#    1) enforce_3d() — إجبار المجسم على أن يكون ثلاثي الأبعاد حقاً (رفض المخرجات المسطحة)
#    2) "color" لكل جزء — ألوان واقعية مستخرجة من الصورة (أسود بلاستيك، فضي معدني...)
#    3) "axis" للأسطوانات — بكرات/أسطوانات أفقية (x/y) وليست عمودية فقط
#    4) DXF بألوان حقيقية TrueColor في AutoCAD + OBJ بألوان Vertex
#    5) معاينة PNG للمجسم الناتج
# Created for: Karami — Djelfa Business Incubator (Decision 1275)
#
# يحتاج:  trimesh (pip install trimesh) | ezdxf (pip install ezdxf)
# الرؤية (اختياري): OPENROUTER_API_KEY في .env — وإلا يعمل بالتخمين القياسي فقط

import os
import io
import re
import json
import base64
import requests
from typing import Dict, List, Optional, Tuple

# ═══════════════════════════════════════════════════════════════
# 0) تحميل مفاتيح .env
# ═══════════════════════════════════════════════════════════════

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


# ═══════════════════════════════════════════════════════════════
# 1) قاعدة المقاسات القياسية + الألوان الافتراضية (بالمليمتر)
# ═══════════════════════════════════════════════════════════════

STANDARD_DIMENSIONS: Dict[str, Dict] = {
    "chair": {
        "overall": {"width": 500, "depth": 500, "height": 900},
        "seat_height": 450, "seat_size": [450, 450, 40],
        "back_size": [450, 40, 450], "leg_radius": 20,
    },
    "table": {
        "overall": {"width": 1600, "depth": 900, "height": 750},
        "top_size": [1600, 900, 40], "leg_radius": 30,
    },
    "desk": {
        "overall": {"width": 1400, "depth": 700, "height": 750},
        "top_size": [1400, 700, 35], "leg_radius": 25,
    },
    "stool": {
        "overall": {"width": 400, "depth": 400, "height": 450},
        "seat_size": [400, 400, 40], "leg_radius": 18,
    },
    "bed": {
        "overall": {"width": 1000, "depth": 2000, "height": 450},
        "frame_size": [1000, 2000, 250], "leg_radius": 40,
    },
    "shelf": {
        "overall": {"width": 900, "depth": 350, "height": 1800},
        "side_size": [40, 350, 1800], "shelf_count": 4,
    },
    "door": {
        "overall": {"width": 900, "depth": 50, "height": 2100},
        "panel_size": [900, 50, 2100],
    },
    "window": {
        "overall": {"width": 1200, "depth": 100, "height": 1200},
        "frame_size": [1200, 100, 1200],
    },
    "ladder": {
        "overall": {"width": 500, "depth": 300, "height": 2000},
        "rail_radius": 20, "rung_count": 8,
    },
    "toner_cartridge": {   # ★ خرطوشة حبر طابعة ليزر (مثل Panasonic KX-MB1900)
        "overall": {"width": 340, "depth": 160, "height": 200},
        "body_color": "#1A1A1A", "lid_color": "#2E2E2E",
        "roller_color": "#C8C8C8", "gear_color": "#3A3A3A",
    },
}

# ألوان افتراضية حسب نوع العنصر (تُستخدم عند غياب اللون من الرؤية)
DEFAULT_COLORS = {
    "BODY": "#1A1A1A", "SEAT": "#8B5A2B", "LEGS": "#4A4A4A",
    "BACKREST": "#8B5A2B", "TOP": "#9C7A4A", "FRAME": "#5A5A5A",
    "PANEL": "#6B4F2A", "GLASS": "#AEE3F5", "SHELVES": "#9C7A4A",
    "RAILS": "#7A7A7A", "RUNGS": "#7A7A7A", "LID": "#2E2E2E",
    "ROLLER": "#C8C8C8", "GEAR": "#3A3A3A", "LABEL": "#E8E8E8",
}

_OBJECT_KEYWORDS = {
    "chair":   ["كرسي", "chair", "seat"],
    "table":   ["طاولة", "طاوله", "table", "dining"],
    "desk":    ["مكتب", "desk", "bureau"],
    "stool":   ["مقعد", "stool", "bench"],
    "bed":     ["سرير", "bed"],
    "shelf":   ["رف", "خزانة", "خزانه", "shelf", "cabinet", "rack"],
    "door":    ["باب", "door", "gate"],
    "window":  ["نافذة", "شباك", "window"],
    "ladder":  ["سلم", "سلالم", "ladder", "stairs"],
    "toner_cartridge": ["خرطوشة", "حبر", "طابعة", "toner", "cartridge", "printer"],
}


def guess_object_type(description: str) -> str:
    """يخمّن نوع العنصر من النص (عربي/إنجليزي). الافتراضي: كرسي."""
    text = (description or "").lower()
    for obj_type, keywords in _OBJECT_KEYWORDS.items():
        for kw in keywords:
            if kw.lower() in text:
                return obj_type
    return "chair"


def get_standard_dimensions(object_type: str) -> Dict:
    return STANDARD_DIMENSIONS.get(object_type, STANDARD_DIMENSIONS["chair"])


# ═══════════════════════════════════════════════════════════════
# 2) برومبت الرؤية — مواصفات ثلاثية الأبعاد ملونة (SPEC_PROMPT v2)
# ═══════════════════════════════════════════════════════════════

SPEC_PROMPT = """You are an Expert 3D CAD Automation & Vision Engineer.
Analyze the uploaded image of a furniture piece, printer toner cartridge, machine part,
or any physical object and produce a PARAMETRIC COLORED 3D BUILD SPEC.

★★★ THE MODEL MUST BE TRULY 3-DIMENSIONAL — FLAT OUTPUT IS A FAILURE ★★★

RULES:
1. Decompose the object into primitives ONLY: "box" (cuboid), "cylinder" (legs/rollers/gears),
   "plane" (thin panels). Cylinders get an "axis": "x", "y" (horizontal rollers/gears) or "z" (vertical legs).
2. Estimate REAL dimensions in MILLIMETERS. Common types → STANDARD dimensions
   (chair: seat 450mm, total 900mm; table 750mm high; door 2100x900mm; toner cartridge ~340x160x200mm).
3. Keep the PROPORTIONS of the image (height vs width vs depth).
4. Coordinates: CENTER of each primitive in mm. Z=0 = BOTTOM of the object. X=width, Y=depth.
5. ★ 3D ENFORCEMENT: every part must have a real thickness/height ≥ 15mm.
   Stack visible layers vertically: main BODY first (full height), then LID/COVER on top,
   rollers/gears on the front/sides. NEVER return all parts at Z=0. NEVER return a flat outline.
6. ★ COLORS: every part MUST have "color": "#RRGGBB" estimated FROM THE PHOTO.
   Examples: black plastic body #1A1A1A, dark gray lid #2E2E2E, silver metal roller #C8C8C8,
   white label #E8E8E8, brown wood #8B5A2B, steel legs #7A7A7A.
7. Clear LAYER per part: BODY, LID, ROLLER, GEAR, SEAT, LEGS, BACKREST, TOP, FRAME, GLASS, LABEL...
8. Output ONLY raw JSON. No markdown, no explanations, no apologies. NEVER refuse.

REQUIRED JSON SCHEMA:
{
  "object_type": "toner_cartridge",
  "units": "mm",
  "overall": {"width": 340, "depth": 160, "height": 200},
  "parts": [
    {"name": "body", "primitive": "box", "layer": "BODY", "color": "#1A1A1A",
     "size": [340, 160, 170], "center": [0, 0, 85]},
    {"name": "lid", "primitive": "box", "layer": "LID", "color": "#2E2E2E",
     "size": [320, 150, 30], "center": [0, 0, 185]},
    {"name": "roller", "primitive": "cylinder", "layer": "ROLLER", "color": "#C8C8C8",
     "axis": "x", "radius": 25, "height": 300, "center": [0, -70, 60]},
    {"name": "gear_l", "primitive": "cylinder", "layer": "GEAR", "color": "#3A3A3A",
     "axis": "x", "radius": 45, "height": 15, "center": [-160, 0, 90]}
  ]
}

box     -> size [sx, sy, sz] + center + color
cylinder-> radius + height + axis("x"/"y"/"z") + center + color
plane   -> size [sx, sy] + thickness + center + color
"""


def _prepare_image_bytes(image_bytes: bytes, mime: str, max_side: int = 1200) -> Tuple[bytes, str]:
    try:
        from PIL import Image
        img = Image.open(io.BytesIO(image_bytes))
        if max(img.size) > max_side:
            r = max_side / max(img.size)
            img = img.resize((max(1, int(img.width * r)), max(1, int(img.height * r))), Image.LANCZOS)
        if img.mode not in ("RGB",):
            img = img.convert("RGB")
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=88)
        return buf.getvalue(), "image/jpeg"
    except Exception:
        return image_bytes, mime


def analyze_image_to_spec(image_bytes: bytes, mime: str, description: str = "") -> Dict:
    """تحليل صورة → مواصفات 3D ملونة (llm_hub أولاً: Gemini ثم OpenRouter، وإلا OpenRouter مباشرة)."""
    hub_res = _analyze_with_hub([(image_bytes, mime, "main")], description)
    if hub_res is not None:
        return hub_res
    api_key = _load_env_key("OPENROUTER_API_KEY")
    if not api_key:
        return {"success": False, "error": "مفتاح OPENROUTER_API_KEY غير موجود في .env"}
    prep, pmime = _prepare_image_bytes(image_bytes, mime)
    b64 = base64.b64encode(prep).decode("utf-8")
    system = SPEC_PROMPT
    if description.strip():
        system += f"\nUSER CONTEXT (object name / notes): {description.strip()}\n"
    payload = {
        "model": "google/gemini-3.5-flash",
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": [
                {"type": "text", "text": "Output ONLY the colored 3D build spec JSON for this object."},
                {"type": "image_url", "image_url": {"url": f"data:{pmime};base64,{b64}"}},
            ]},
        ],
        "temperature": 0.0,
        "max_tokens": 3000,
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://dz-retrofit.local",
        "X-Title": "DZ-RetroFit 3D Primitives",
    }
    try:
        resp = requests.post("https://openrouter.ai/api/v1/chat/completions",
                             headers=headers, json=payload, timeout=180)
        if resp.status_code != 200:
            return {"success": False, "error": f"OpenRouter {resp.status_code}: {resp.text[:200]}"}
        raw = resp.json()["choices"][0]["message"]["content"]
        m = re.search(r"\{.*\}", raw, re.DOTALL)
        if not m:
            return {"success": False, "error": "النموذج لم يُرجع JSON صالحاً"}
        spec = json.loads(m.group(0))
        spec["vision_used"] = True
        return {"success": True, "spec": spec}
    except Exception as e:
        return {"success": False, "error": str(e)}


# ═══════════════════════════════════════════════════════════════
# 3) مواصفات قياسية ملونة + التطبيع + ★ الإجبار على 3D
# ═══════════════════════════════════════════════════════════════

def standard_spec_from_description(description: str) -> Dict:
    """يبني مواصفات قياسية ملونة ثلاثية الأبعاد من النص فقط."""
    obj_type = guess_object_type(description)
    std = get_standard_dimensions(obj_type)
    W = std["overall"]["width"]

    if obj_type == "chair":
        sh = std["seat_height"]; sx, sy, sz = std["seat_size"]
        lr = std["leg_radius"]
        off = (sx / 2 - 40, sy / 2 - 40)
        parts = [{"name": "seat", "primitive": "box", "layer": "SEAT", "color": "#8B5A2B",
                  "size": [sx, sy, sz], "center": [0, 0, sh + sz / 2]}]
        for tag, (ox, oy) in {"fl": (-off[0], -off[1]), "fr": (off[0], -off[1]),
                              "bl": (-off[0], off[1]), "br": (off[0], off[1])}.items():
            parts.append({"name": f"leg_{tag}", "primitive": "cylinder", "layer": "LEGS",
                          "color": "#4A4A4A", "axis": "z", "radius": lr, "height": sh,
                          "center": [ox, oy, sh / 2]})
        bx, by, bz = std["back_size"]
        parts.append({"name": "backrest", "primitive": "box", "layer": "BACKREST", "color": "#8B5A2B",
                      "size": [bx, by, bz], "center": [0, sy / 2 - by / 2, sh + bz / 2]})

    elif obj_type in ("table", "desk"):
        tx, ty, tz = std["top_size"]; lr = std["leg_radius"]
        H = std["overall"]["height"]
        parts = [{"name": "top", "primitive": "box", "layer": "TOP", "color": "#9C7A4A",
                  "size": [tx, ty, tz], "center": [0, 0, H - tz / 2]}]
        off = (tx / 2 - 60, ty / 2 - 60)
        for tag, (ox, oy) in {"fl": (-off[0], -off[1]), "fr": (off[0], -off[1]),
                              "bl": (-off[0], off[1]), "br": (off[0], off[1])}.items():
            parts.append({"name": f"leg_{tag}", "primitive": "cylinder", "layer": "LEGS",
                          "color": "#7A7A7A", "axis": "z", "radius": lr, "height": H - tz,
                          "center": [ox, oy, (H - tz) / 2]})

    elif obj_type == "door":
        px, py, pz = std["panel_size"]
        parts = [{"name": "panel", "primitive": "box", "layer": "PANEL", "color": "#6B4F2A",
                  "size": [px, py, pz], "center": [0, 0, pz / 2]},
                 {"name": "handle", "primitive": "cylinder", "layer": "GEAR", "color": "#B8B8B8",
                  "axis": "x", "radius": 15, "height": 120, "center": [px / 2 - 30, 0, 1050]}]

    elif obj_type == "shelf":
        sxx, syy, szz = std["side_size"]; n = std.get("shelf_count", 4)
        gap = szz / n
        parts = [
            {"name": "side_l", "primitive": "box", "layer": "FRAME", "color": "#5A5A5A",
             "size": [sxx, syy, szz], "center": [-(W / 2 - sxx / 2), 0, szz / 2]},
            {"name": "side_r", "primitive": "box", "layer": "FRAME", "color": "#5A5A5A",
             "size": [sxx, syy, szz], "center": [(W / 2 - sxx / 2), 0, szz / 2]},
        ]
        for i in range(n):
            parts.append({"name": f"shelf_{i+1}", "primitive": "box", "layer": "SHELVES",
                          "color": "#9C7A4A", "size": [W - 2 * sxx, syy, 25],
                          "center": [0, 0, gap * i + gap / 2]})

    elif obj_type == "toner_cartridge":
        # ★ خرطوشة حبر واقعية: جسم أسود + غطاء داكن + بكرة فضية أفقية + ترسا جانبيان
        Wd, Dp, Hg = 340, 160, 200
        parts = [
            {"name": "body", "primitive": "box", "layer": "BODY", "color": std["body_color"],
             "size": [Wd, Dp, 150], "center": [0, 0, 75]},
            {"name": "lid", "primitive": "box", "layer": "LID", "color": std["lid_color"],
             "size": [Wd - 15, Dp - 10, 45], "center": [0, 0, 172]},
            {"name": "roller", "primitive": "cylinder", "layer": "ROLLER", "color": std["roller_color"],
             "axis": "x", "radius": 22, "height": Wd - 30, "center": [0, -Dp / 2 + 18, 55]},
            {"name": "gear_l", "primitive": "cylinder", "layer": "GEAR", "color": std["gear_color"],
             "axis": "x", "radius": 48, "height": 15, "center": [-Wd / 2 + 10, 0, 80]},
            {"name": "gear_r", "primitive": "cylinder", "layer": "GEAR", "color": std["gear_color"],
             "axis": "x", "radius": 48, "height": 15, "center": [Wd / 2 - 10, 0, 80]},
        ]

    else:
        fx, fy, fz = std.get("frame_size", std.get("seat_size", [W, W, 40]))
        parts = [{"name": "body", "primitive": "box", "layer": "BODY", "color": "#8B8B8B",
                  "size": [fx, fy, fz], "center": [0, 0, fz / 2]}]

    return {
        "object_type": obj_type, "units": "mm",
        "overall": dict(std["overall"]), "parts": parts,
        "vision_used": False,
        "source": "standard_dimensions",
    }


def _f(v, d=0.0) -> float:
    try:
        return float(v)
    except Exception:
        return d


def _hex_to_rgb(h) -> Optional[Tuple[int, int, int]]:
    try:
        h = str(h).strip().lstrip("#")
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        if len(h) != 6:
            return None
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    except Exception:
        return None


def _part_height(p: Dict) -> float:
    if p["primitive"] == "cylinder":
        return _f(p.get("height"), 0)
    return _f(p["size"][2], 0) if p.get("size") else 0


def enforce_3d(spec: Dict) -> Dict:
    """
    ★★★ حارس ثلاثي الأبعاد ★★★
    يفحص المواصفات ويرفض المخرجات المسطحة:
      - إن كانت كل الأجزاء رقيقة (≤15mm) أو كلها عند Z=0 → يحوّلها لطبقات مكدسة فوق جسم رئيسي
      - يضمن وجود جسم رئيسي بارتفاع حقيقي
    """
    parts = spec.get("parts") or []
    if not parts:
        return spec
    max_h = max(_part_height(p) for p in parts)
    all_flat_z = all(abs(_f(p["center"][2])) <= 5 for p in parts if p.get("center"))

    if max_h <= 15 or all_flat_z:
        ov = spec.get("overall") or {}
        W = _f(ov.get("width"), 300) or 300
        D = _f(ov.get("depth"), 200) or 200
        H = max(_f(ov.get("height"), 0), int(max(W, D) * 0.6))
        spec["overall"] = {"width": W, "depth": D, "height": H}
        # جسم رئيسي يشغل معظم الارتفاع
        if len(parts) <= 2:
            spec["parts"] = [
                {"name": "body", "primitive": "box", "layer": "BODY",
                 "color": parts[0].get("color", "#2B2B2B"),
                 "size": [W, D, int(H * 0.75)], "center": [0, 0, H * 0.375]},
            ] + parts
            parts = spec["parts"]
        # رصّ باقي الأجزاء كطبقات فوق الجسم
        z_cursor = H * 0.75
        for p in parts[1:]:
            thick = max(15, min(H * 0.15, 60))
            if p["primitive"] == "cylinder":
                p["height"] = max(15, min(_f(p.get("height"), thick), 60))
                p["center"][2] = z_cursor + p["height"] / 2
                z_cursor += p["height"]
            else:
                p["size"][2] = max(15, min(_f(p["size"][2], thick), 60))
                p["center"][2] = z_cursor + p["size"][2] / 2
                z_cursor += p["size"][2]
        spec["overall"]["height"] = max(H, z_cursor + 10)
    else:
        # أكمل الإجماليات من الأجزاء إن كانت ناقصة
        xs0 = [ _f(p["center"][0]) - (_f(p.get("radius"), 0) if p["primitive"] == "cylinder" else _f(p["size"][0]) / 2) for p in parts ]
        xs1 = [ _f(p["center"][0]) + (_f(p.get("radius"), 0) if p["primitive"] == "cylinder" else _f(p["size"][0]) / 2) for p in parts ]
        ys0 = [ _f(p["center"][1]) - (_f(p.get("radius"), 0) if p["primitive"] == "cylinder" else _f(p["size"][1]) / 2) for p in parts ]
        ys1 = [ _f(p["center"][1]) + (_f(p.get("radius"), 0) if p["primitive"] == "cylinder" else _f(p["size"][1]) / 2) for p in parts ]
        zs1 = [ _f(p["center"][2]) + _part_height(p) / 2 for p in parts ]
        ov = spec.setdefault("overall", {})
        ov.setdefault("width", round(max(xs1) - min(xs0), 1))
        ov.setdefault("depth", round(max(ys1) - min(ys0), 1))
        ov.setdefault("height", round(max(zs1), 1))
    return spec


def normalize_spec(spec: Dict, description: str = "") -> Dict:
    """تطبيع + تلوين + إجبار 3D."""
    if not spec.get("object_type"):
        spec["object_type"] = guess_object_type(description)
    std = get_standard_dimensions(spec["object_type"])
    spec.setdefault("units", "mm")
    spec.setdefault("overall", dict(std["overall"]))
    parts = spec.get("parts") or []
    clean = []
    for p in parts:
        try:
            prim = str(p.get("primitive", "box")).lower()
            if prim not in ("box", "cylinder", "plane"):
                prim = "box"
            p["primitive"] = prim
            p["name"] = re.sub(r'[^A-Za-z0-9_\-]', '_', str(p.get("name", "part")))[:40]
            p["layer"] = re.sub(r'[^A-Za-z0-9_\-]', '_', str(p.get("layer", "0")))[:31] or "0"
            p.setdefault("color", DEFAULT_COLORS.get(p["layer"], "#808080"))
            if not _hex_to_rgb(p.get("color")):
                p["color"] = DEFAULT_COLORS.get(p["layer"], "#808080")
            p["center"] = [_f(p["center"][0]), _f(p["center"][1]), _f(p["center"][2])]
            if prim == "cylinder":
                p["radius"] = max(0.5, _f(p.get("radius"), 20))
                p["height"] = max(0.5, _f(p.get("height"), 100))
                p["axis"] = str(p.get("axis", "z")).lower()
                if p["axis"] not in ("x", "y", "z"):
                    p["axis"] = "z"
            else:
                size = p.get("size", [100, 100, 10])
                if prim == "plane" and len(size) == 2:
                    size = [size[0], size[1], _f(p.get("thickness"), 5)]
                while len(size) < 3:
                    size.append(10)
                p["size"] = [max(0.1, _f(size[0])), max(0.1, _f(size[1])), max(0.1, _f(size[2]))]
            clean.append(p)
        except Exception:
            continue
    seen_names: Dict[str, int] = {}
    for p in clean:                      # اسم فريد لكل جزء (يُستعمل كاسم هندسة في المشهد)
        base = p["name"] or "part"
        seen_names[base] = seen_names.get(base, 0) + 1
        if seen_names[base] > 1:
            p["name"] = f"{base}_{seen_names[base]}"[:40]
    spec["parts"] = clean
    return enforce_3d(spec)


# ═══════════════════════════════════════════════════════════════
# 4) بناء المجسم ثلاثي الأبعاد الملوّن (trimesh) — Origin Center
# ═══════════════════════════════════════════════════════════════

def _part_mesh(part: Dict):
    import trimesh
    if part["primitive"] == "cylinder":
        m = trimesh.creation.cylinder(radius=part["radius"], height=part["height"], sections=48)
        axis = part.get("axis", "z")
        if axis == "x":   # تدوير المحور Z → X (بكرة أفقية)
            m.apply_transform(trimesh.transformations.rotation_matrix(1.5707963, [0, 1, 0]))
        elif axis == "y":  # تدوير المحور Z → Y
            m.apply_transform(trimesh.transformations.rotation_matrix(1.5707963, [1, 0, 0]))
    else:
        sx, sy, sz = part["size"]
        m = trimesh.creation.box(extents=[sx, sy, sz])
    m.apply_translation(part["center"])
    # ★ تلوين المجسم (يظهر في OBJ وفي المعاينة)
    rgb = _hex_to_rgb(part.get("color")) or (128, 128, 128)
    m.visual.vertex_colors = [rgb[0], rgb[1], rgb[2], 255]
    return m


def build_model_from_spec(spec: Dict):
    """يبني trimesh.Scene ملوّناً، متمركزاً: XY في المنتصف، القاعدة عند Z=0."""
    try:
        import trimesh
    except ImportError:
        return {"success": False, "error": "ثبّت trimesh: pip install trimesh"}
    try:
        scene = trimesh.Scene()
        for part in spec["parts"]:
            scene.add_geometry(_part_mesh(part), node_name=part["name"], geom_name=part["name"])
        bounds = scene.bounds
        if bounds is not None and len(bounds) == 2:
            mn, mx = bounds
            shift = [-(mn[0] + mx[0]) / 2, -(mn[1] + mx[1]) / 2, -mn[2]]
            scene.apply_translation(shift)
        return {"success": True, "scene": scene, "spec": spec}
    except Exception as e:
        return {"success": False, "error": str(e)}


# ═══════════════════════════════════════════════════════════════
# 5) التصدير: OBJ (ملوّن) / STL / DXF (TrueColor 3D) / PNG Preview
# ═══════════════════════════════════════════════════════════════

def export_files(scene, spec: Dict, out_dir: str, base_name: str = "dz_model3d") -> Dict:
    os.makedirs(out_dir, exist_ok=True)
    paths = {}
    try:
        obj_path = os.path.join(out_dir, f"{base_name}.obj")
        scene.export(obj_path)   # يحمل ألوان Vertex تلقائياً
        paths["obj"] = obj_path
    except Exception as e:
        return {"success": False, "error": f"OBJ export failed: {e}"}
    try:
        stl_path = os.path.join(out_dir, f"{base_name}.stl")
        scene.export(stl_path)
        paths["stl"] = stl_path
    except Exception:
        pass
    # ★ DXF 3D بألوان حقيقية TrueColor
    try:
        import ezdxf
        from ezdxf import colors as ecolors
        doc = ezdxf.new("R2010")
        doc.header["$INSUNITS"] = 6
        msp = doc.modelspace()
        layer_rgb = {}
        for part in spec["parts"]:
            ln = part["layer"]
            if ln not in doc.layers:
                rgb = _hex_to_rgb(part.get("color")) or (128, 128, 128)
                layer_rgb[ln] = rgb
                try:
                    doc.layers.add(ln, true_color=ecolors.rgb2int(rgb))
                except Exception:
                    doc.layers.add(ln, color=(len(layer_rgb) % 6) + 1)
        name2layer = {p["name"]: p["layer"] for p in spec["parts"]}
        shift = _center_shift(spec)
        for geom_name, mesh in scene.geometry.items():
            layer = _layer_for_geometry(geom_name, name2layer, doc)
            v = mesh.vertices
            for tri in mesh.faces:
                pts = [(float(v[i][0]) + shift[0], float(v[i][1]) + shift[1], float(v[i][2]) + shift[2])
                       for i in tri]
                msp.add_3dface(pts, dxfattribs={"layer": layer})
        dxf_path = os.path.join(out_dir, f"{base_name}.dxf")
        doc.saveas(dxf_path)
        paths["dxf"] = dxf_path
    except Exception as e:
        paths["dxf_error"] = str(e)
    # ★ معاينة PNG
    prev = render_preview_png(scene, spec)
    if prev:
        prev_path = os.path.join(out_dir, f"{base_name}_preview.png")
        with open(prev_path, "wb") as f:
            f.write(prev)
        paths["preview"] = prev_path
    return {"success": True, "paths": paths}


# ═══════════════════════════════════════════════════════════════
# 6) مولّد الكود التنفيذي الجاهز (ملوّن + 3D)
# ═══════════════════════════════════════════════════════════════

_GEN_HEADER = '# -*- coding: utf-8 -*-\n# DZ-RetroFit v25.5 — Auto-generated 3D COLORED CAD builder\n# Object: {object_type} | Units: mm | Origin: centered XY, base at Z=0\n# Requirements: pip install trimesh ezdxf\nimport os, json\nimport trimesh\n\nSPEC = json.loads(r"""\n'

_GEN_FOOTER = '""")\n\ndef _rgb(hexc):\n    h = str(hexc).strip().lstrip("#")\n    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))\n\ndef build_box(size, center, color):\n    m = trimesh.creation.box(extents=size)\n    m.apply_translation(center)\n    r, g, b = _rgb(color)\n    m.visual.vertex_colors = [r, g, b, 255]\n    return m\n\ndef build_cylinder(radius, height, center, axis, color):\n    m = trimesh.creation.cylinder(radius=radius, height=height, sections=48)\n    if axis == "x":\n        m.apply_transform(trimesh.transformations.rotation_matrix(1.5707963, [0, 1, 0]))\n    elif axis == "y":\n        m.apply_transform(trimesh.transformations.rotation_matrix(1.5707963, [1, 0, 0]))\n    m.apply_translation(center)\n    r, g, b = _rgb(color)\n    m.visual.vertex_colors = [r, g, b, 255]\n    return m\n\ndef build_spec(spec):\n    scene = trimesh.Scene()\n    for p in spec["parts"]:\n        if p["primitive"] == "cylinder":\n            m = build_cylinder(p["radius"], p["height"], p["center"], p.get("axis", "z"), p.get("color", "#808080"))\n        else:\n            size = p["size"]\n            if len(size) == 2:\n                size = [size[0], size[1], p.get("thickness", 5)]\n            m = build_box(size, p["center"], p.get("color", "#808080"))\n        scene.add_geometry(m, node_name=p["name"], geom_name=p["name"])\n    mn, mx = scene.bounds\n    scene.apply_translation([-(mn[0]+mx[0])/2, -(mn[1]+mx[1])/2, -mn[2]])\n    return scene\n\ndef export_dxf_3d(scene, spec, path):\n    import ezdxf\n    from ezdxf import colors as ecolors\n    doc = ezdxf.new("R2010")\n    doc.header["$INSUNITS"] = 6\n    msp = doc.modelspace()\n    for p in spec["parts"]:\n        if p["layer"] not in doc.layers:\n            try:\n                doc.layers.add(p["layer"], true_color=ecolors.rgb2int(_rgb(p.get("color", "#808080"))))\n            except Exception:\n                doc.layers.add(p["layer"])\n    _LAYER_OF = {p["name"]: p["layer"] for p in spec["parts"]}\n    for geom_name, mesh in scene.geometry.items():\n        layer = _LAYER_OF.get(geom_name, "0")\n        v, f = mesh.vertices, mesh.faces\n        for tri in f:\n            msp.add_3dface([tuple(v[i]) for i in tri], dxfattribs={"layer": layer})\n    doc.saveas(path)\n\nif __name__ == "__main__":\n    scene = build_spec(SPEC)\n    out = os.path.dirname(os.path.abspath(__file__))\n    base = "dz_{object_type}_3d".format(object_type=SPEC.get("object_type", "model"))\n    scene.export(os.path.join(out, base + ".obj"))\n    scene.export(os.path.join(out, base + ".stl"))\n    export_dxf_3d(scene, SPEC, os.path.join(out, base + ".dxf"))\n    print("DONE:", os.path.join(out, base + ".obj"))'


def generate_executable_python(spec: Dict) -> str:
    """كود بايثون مستقل 100% — ملوّن ثلاثي الأبعاد، يصدّر OBJ/STL/DXF عند تشغيله."""
    import json as _j
    spec_clean = normalize_spec(dict(spec))
    return (_GEN_HEADER.format(object_type=spec_clean.get("object_type", "model"))
            + _j.dumps(spec_clean, ensure_ascii=False, indent=2)
            + _GEN_FOOTER)


# ═══════════════════════════════════════════════════════════════
# 7) الواجهة الموحدة: صورة/وصف → كود + ملفات
# ═══════════════════════════════════════════════════════════════

def image_to_3d_pipeline(image_path: str = "", description: str = "",
                         out_dir: str = "", base_name: str = "",
                         known_dims: Optional[Dict] = None) -> Dict:
    """
    المسار الكامل:
      1) صورة + OpenRouter → مواصفات 3D ملونة دقيقة بالنِّسب
      2) وإلا → مواصفات قياسية ملونة من الوصف
      3) normalize_spec → enforce_3d (رفض المسطّح)
      4) بناء trimesh ملوّن + تمركز المحاور
      5) تصدير OBJ(ملوّن)/STL/DXF(TrueColor)/PNG Preview
      6) كود بايثون تنفيذي مستقل
    """
    description = description or ""
    if not out_dir:
        out_dir = os.path.join(os.path.expanduser("~"), "Desktop", "karami_vault_files", "models_3d")
    os.makedirs(out_dir, exist_ok=True)
    if not base_name:
        from datetime import datetime
        base_name = "dz_3d_" + datetime.now().strftime("%Y%m%d_%H%M%S")

    vision_used = False
    spec = None
    warnings = []

    if image_path and os.path.exists(image_path):
        ext = image_path.split(".")[-1].lower()
        mime = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg",
                "webp": "image/webp"}.get(ext, "image/png")
        with open(image_path, "rb") as f:
            img_bytes = f.read()
        vres = analyze_image_to_spec(img_bytes, mime, description)
        if vres["success"] and vres["spec"].get("parts"):
            spec = vres["spec"]
            vision_used = True
            warnings.append(None) if False else None
        else:
            warnings.append(f"تعذّر تحليل الرؤية ({vres.get('error','unknown')}) — تم استخدام المقاسات القياسية.")

    if spec is None:
        spec = standard_spec_from_description(description)

    return finish_pipeline(spec, description, out_dir, base_name, vision_used, warnings, known_dims)


def get_primitives_engine_report() -> Dict:
    try:
        import trimesh
        has_trimesh = True
    except ImportError:
        has_trimesh = False
    try:
        import ezdxf
        has_ezdxf = True
    except ImportError:
        has_ezdxf = False
    try:
        import matplotlib
        has_mpl = True
    except ImportError:
        has_mpl = False
    return {
        "trimesh": has_trimesh,
        "ezdxf": has_ezdxf,
        "matplotlib": has_mpl,
        "openrouter": bool(_load_env_key("OPENROUTER_API_KEY")),
        "standard_types": list(STANDARD_DIMENSIONS.keys()),
        "version": "v25.7",
    }


# ═══════════════════════════════════════════════════════════════
# 8) ★ v25.7 — مقاسات حقيقية + معاينة مظلَّلة + تعديل بالمحادثة + عدة صور
# ═══════════════════════════════════════════════════════════════
import copy
import math

MULTI_VIEW_NOTE = """
MULTI-VIEW INPUT: you receive SEVERAL photos of the SAME object from different angles
(each labeled front/back/left/right/top...). Combine them into ONE consistent spec:
use the front view for width×height, the side view for depth×height, the top view for width×depth.
Resolve conflicts by trusting the view that shows the feature most clearly. Output ONE JSON only.
"""

_PRIVATE_KEYS = ("_vision_engine", "source", "vision_used", "scaled_to")


def _analyze_with_hub(images, description: str = ""):
    """تحليل صورة أو عدة صور عبر llm_hub (Gemini ثم OpenRouter). يعيد None إن لم يتوفر المحور."""
    try:
        import llm_hub_dz as hub
    except Exception:
        return None
    try:
        if not hub.available(vision=True):
            return None
    except Exception:
        return None
    system = SPEC_PROMPT + (MULTI_VIEW_NOTE if len(images) > 1 else "")
    if (description or "").strip():
        system += f"\nUSER CONTEXT (object name / notes / known real dimensions): {description.strip()}\n"
    preps = []
    for data, mime, label in images:
        pb, pm = _prepare_image_bytes(data, mime)
        preps.append((pb, pm, label))
    user_text = "Output ONLY the colored 3D build spec JSON for this object."
    try:
        if len(preps) == 1:
            text, source, _ = hub.vision(system, user_text, preps[0][0], preps[0][1])
        else:
            text, source, _ = hub.vision_multi(system, user_text, preps)
    except Exception as e:
        return {"success": False, "error": str(e)}
    spec = hub.extract_json(text)
    if not spec or not isinstance(spec.get("parts"), list) or not spec["parts"]:
        return {"success": False, "error": f"النموذج ({source}) لم يُرجع مواصفات صالحة"}
    spec["vision_used"] = True
    spec["_vision_engine"] = source
    return {"success": True, "spec": spec}


def analyze_images_to_spec(images, description: str = ""):
    """images = [(bytes, mime, label), ...] — صورة واحدة أو عدة زوايا لنفس الشيء."""
    res = _analyze_with_hub(images, description)
    if res is not None:
        return res
    # لا يوجد llm_hub: نستعمل الطريقة القديمة بأول صورة فقط
    data, mime, _ = images[0]
    return analyze_image_to_spec(data, mime, description)


# ───────── الهندسة: الحدود والتحجيم ─────────
def _part_extents(p: Dict) -> List[float]:
    if p["primitive"] == "cylinder":
        r, h = _f(p.get("radius")), _f(p.get("height"))
        ax = p.get("axis", "z")
        return [h, 2 * r, 2 * r] if ax == "x" else ([2 * r, h, 2 * r] if ax == "y" else [2 * r, 2 * r, h])
    s = p.get("size") or [0, 0, 0]
    return [_f(s[0]), _f(s[1]), _f(s[2]) if len(s) > 2 else 0.0]


def spec_bounds(spec: Dict):
    """(min[3], max[3]) لكل أجزاء المجسم بالمم."""
    mn = [float("inf")] * 3
    mx = [float("-inf")] * 3
    for p in spec.get("parts") or []:
        ext = _part_extents(p)
        for i in range(3):
            c = _f(p["center"][i])
            mn[i] = min(mn[i], c - ext[i] / 2)
            mx[i] = max(mx[i], c + ext[i] / 2)
    if mn[0] == float("inf"):
        return [0, 0, 0], [0, 0, 0]
    return mn, mx


def _center_shift(spec: Dict) -> List[float]:
    mn, mx = spec_bounds(spec)
    return [-(mn[0] + mx[0]) / 2, -(mn[1] + mx[1]) / 2, -mn[2]]


def _layer_for_geometry(geom_name: str, name2layer: Dict, doc) -> str:
    layer = name2layer.get(geom_name)
    if layer is None:   # trimesh قد يضيف لاحقة _1 عند تكرار الاسم
        layer = name2layer.get(re.sub(r"_\d+$", "", geom_name))
    return layer if layer and layer in doc.layers else "0"


def scale_spec_to_dimensions(spec: Dict, width: float = 0, depth: float = 0, height: float = 0) -> Dict:
    """
    يحجّم المجسم كله ليطابق المقاسات الحقيقية (مم): العرض X، العمق Y، الارتفاع Z.
    أي قيمة ≤ 0 تُترك كما هي. النسب الداخلية بين الأجزاء تُحفظ.
    """
    new = copy.deepcopy(spec)
    parts = new.get("parts") or []
    if not parts:
        return new
    target = [_f(width), _f(depth), _f(height)]
    # الأسطوانة مقطعها دائري فلا يُحجَّم بنسبتين مختلفتين، لذلك نكرّر التحجيم حتى يطابق الناتج المطلوب
    for _ in range(12):
        mn, mx = spec_bounds(new)
        cur = [mx[i] - mn[i] for i in range(3)]
        k = [(t / c) if (t > 0 and c > 0) else 1.0 for t, c in zip(target, cur)]
        if all(abs(x - 1.0) < 0.001 for x in k):
            break
        cx, cy, cz = (mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2, mn[2]
        for p in parts:
            c = p["center"]
            p["center"] = [cx + (c[0] - cx) * k[0], cy + (c[1] - cy) * k[1], cz + (c[2] - cz) * k[2]]
            if p["primitive"] == "cylinder":
                idx = {"x": 0, "y": 1, "z": 2}.get(p.get("axis", "z"), 2)
                perp = [i for i in range(3) if i != idx]
                p["height"] = _f(p["height"]) * k[idx]
                p["radius"] = _f(p["radius"]) * math.sqrt(k[perp[0]] * k[perp[1]])
            else:
                sz = p["size"]
                p["size"] = [_f(sz[0]) * k[0], _f(sz[1]) * k[1], _f(sz[2]) * k[2]]
    mn, mx = spec_bounds(new)
    new["overall"] = {"width": round(mx[0] - mn[0], 1), "depth": round(mx[1] - mn[1], 1),
                      "height": round(mx[2] - mn[2], 1)}
    new["scaled_to"] = {"width": target[0], "depth": target[1], "height": target[2]}
    return new


# ───────── معاينة PNG مظلَّلة (تحل مشكلة الأجزاء السوداء على الخلفية الداكنة) ─────────
def _cyl_polys(c, r, h, axis, n=24):
    """مضلّعات أسطوانة (غطاءان + جانب) بإحداثيات العالم."""
    ring = [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n)) for i in range(n)]

    def to_world(u, v, w):
        if axis == "x":
            return (c[0] + w, c[1] + u, c[2] + v)
        if axis == "y":
            return (c[0] + u, c[1] + w, c[2] + v)
        return (c[0] + u, c[1] + v, c[2] + w)

    top = [to_world(u, v, h / 2) for u, v in ring]
    bot = [to_world(u, v, -h / 2) for u, v in ring]
    polys = [top, bot]
    for i in range(n):
        j = (i + 1) % n
        polys.append([bot[i], bot[j], top[j], top[i]])
    return polys


def _box_polys(c, ext):
    dx, dy, dz = ext[0] / 2, ext[1] / 2, ext[2] / 2
    x0, x1, y0, y1, z0, z1 = c[0] - dx, c[0] + dx, c[1] - dy, c[1] + dy, c[2] - dz, c[2] + dz
    return [[(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)],
            [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)],
            [(x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1)],
            [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)],
            [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)],
            [(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)]]


def _shade(rgb, poly):
    """لون الوجه حسب زاويته مع الضوء — الأسود يبقى رمادياً داكناً مرئياً."""
    (x0, y0, z0), (x1, y1, z1), (x2, y2, z2) = poly[0], poly[1], poly[2]
    ux, uy, uz = x1 - x0, y1 - y0, z1 - z0
    vx, vy, vz = x2 - x0, y2 - y0, z2 - z0
    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    ln = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
    lx, ly, lz = 0.45, -0.55, 0.70
    ll = math.sqrt(lx * lx + ly * ly + lz * lz)
    dot = abs(nx * lx + ny * ly + nz * lz) / (ln * ll)
    f = 0.45 + 0.55 * dot
    return tuple(min(1.0, max(0.16, (ch / 255.0) * f + 0.10)) for ch in rgb)


def render_preview_png(scene, spec: Dict) -> Optional[bytes]:
    """معاينة ملوّنة ومظلَّلة للمجسم (matplotlib 3D) — أسطوانات حقيقية وخلفية متوسطة لا تُخفي الأسود."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from mpl_toolkits.mplot3d.art3d import Poly3DCollection
        bg = "#2B303B"
        fig = plt.figure(figsize=(8, 6), dpi=110, facecolor=bg)
        ax = fig.add_subplot(111, projection="3d")
        ax.set_facecolor(bg)
        for part in spec["parts"]:
            c = part["center"]
            rgb = _hex_to_rgb(part.get("color")) or (128, 128, 128)
            if part["primitive"] == "cylinder":
                polys = _cyl_polys(c, part["radius"], part["height"], part.get("axis", "z"))
            else:
                polys = _box_polys(c, _part_extents(part))
            cols = [_shade(rgb, pl) for pl in polys]
            ax.add_collection3d(Poly3DCollection(polys, facecolors=cols, edgecolors="#9AA4B2",
                                                 linewidths=0.25, alpha=1.0))
        mn, mx = spec_bounds(spec)
        span = max(mx[i] - mn[i] for i in range(3)) or 1.0
        mid = [(mn[i] + mx[i]) / 2 for i in range(3)]
        ax.set_xlim(mid[0] - span / 2, mid[0] + span / 2)
        ax.set_ylim(mid[1] - span / 2, mid[1] + span / 2)
        ax.set_zlim(mid[2] - span / 2, mid[2] + span / 2)
        ax.set_xlabel("X (mm)", color="#C9D1D9")
        ax.set_ylabel("Y (mm)", color="#C9D1D9")
        ax.set_zlabel("Z (mm)", color="#C9D1D9")
        ax.tick_params(colors="#9AA4B2", labelsize=7)
        ov = spec.get("overall") or {}
        ax.set_title(f"DZ-RetroFit 3D — {spec.get('object_type', 'model')} "
                     f"({ov.get('width', '?')}×{ov.get('depth', '?')}×{ov.get('height', '?')} mm)",
                     color="#FFD700", fontsize=10)
        fig.tight_layout()
        buf = io.BytesIO()
        fig.savefig(buf, format="png", facecolor=bg)
        plt.close(fig)
        return buf.getvalue()
    except Exception:
        return None


# ───────── تعديل المجسم بالمحادثة ─────────
EDIT_PROMPT = """You are a 3D CAD spec editor for the DZ-RetroFit platform.
You receive the CURRENT build spec (JSON, millimeters) and a USER INSTRUCTION (Arabic or English).
Apply EXACTLY what the user asks (add / remove / resize / move / recolor parts, change proportions,
add details such as buttons, handles, holes-as-dark-boxes, rollers, feet...). Keep everything else UNCHANGED.

RULES:
- Units mm. X=width, Y=depth, Z=height; Z=0 is the BOTTOM of the object. center = middle of each primitive.
- Primitives only: "box" (size [sx,sy,sz]), "cylinder" (radius, height, axis x|y|z), "plane" (size + thickness).
- Every part needs: name (unique, letters/digits/_), primitive, layer (UPPERCASE word), color "#RRGGBB", and its geometry + center.
- Parts must not float: a new part must touch or overlap the part it attaches to.
- Keep object_type, units, and all untouched parts exactly as they are.
- Output ONLY raw JSON, no markdown:
{"explanation_ar": "جملة عربية قصيرة تصف ما غيّرته", "spec": { ...FULL updated spec... }}
"""


def _strip_private(spec: Dict) -> Dict:
    return {k: v for k, v in spec.items() if k not in _PRIVATE_KEYS}


def diff_specs(old: Dict, new: Dict) -> Dict:
    """ملخص الفرق بين نسختين: أجزاء مضافة/محذوفة/معدّلة."""
    o = {p["name"]: p for p in old.get("parts", [])}
    n = {p["name"]: p for p in new.get("parts", [])}
    keys = ("center", "size", "radius", "height", "axis", "color", "primitive")
    changed = [nm for nm in n if nm in o and any(o[nm].get(k) != n[nm].get(k) for k in keys)]
    return {"added": [nm for nm in n if nm not in o], "removed": [nm for nm in o if nm not in n],
            "changed": changed}


def edit_spec_with_ai(spec: Dict, instruction: str, recent: Optional[List[str]] = None,
                      provider: Optional[str] = None, model: Optional[str] = None) -> Dict:
    """يعدّل المواصفات حسب طلب المستخدم. يعيد {success, spec, explanation, source, diff, error}."""
    instruction = (instruction or "").strip()
    if len(instruction) < 3:
        return {"success": False, "error": "اكتب التعديل المطلوب"}
    try:
        import llm_hub_dz as hub
    except Exception:
        return {"success": False, "error": "ملف llm_hub_dz.py غير موجود"}
    user = "CURRENT SPEC:\n" + json.dumps(_strip_private(spec), ensure_ascii=False, separators=(",", ":"))
    if recent:
        user += "\n\nPREVIOUS INSTRUCTIONS (already applied, for context):\n" + \
                "\n".join(f"- {r}" for r in recent[-3:])
    user += f"\n\nINSTRUCTION:\n{instruction}"
    try:
        text, source, _ = hub.chat_auto([{"role": "system", "content": EDIT_PROMPT},
                                         {"role": "user", "content": user}],
                                        provider, model, True, 0.1)
    except Exception as e:
        return {"success": False, "error": str(e)}
    data = hub.extract_json(text)
    if not data:
        return {"success": False, "error": f"النموذج ({source}) لم يُرجع JSON صالحاً — أعد صياغة الطلب"}
    new = data.get("spec") if isinstance(data.get("spec"), dict) else (data if "parts" in data else None)
    if not new or not isinstance(new.get("parts"), list) or not new["parts"]:
        return {"success": False, "error": f"النموذج ({source}) لم يُرجع قائمة أجزاء صالحة"}
    for key in ("object_type", "units"):
        new.setdefault(key, spec.get(key))
    new["vision_used"] = spec.get("vision_used", False)
    if spec.get("_vision_engine"):
        new["_vision_engine"] = spec["_vision_engine"]
    new = normalize_spec(new, spec.get("object_type", ""))
    if not new["parts"]:
        return {"success": False, "error": "لا توجد أجزاء صالحة بعد التعديل"}
    return {"success": True, "spec": new, "source": source,
            "explanation": str(data.get("explanation_ar") or "").strip(),
            "diff": diff_specs(spec, new)}


# ───────── خط الأنابيب الموحّد (يُستعمل بعد التحليل أو بعد كل تعديل) ─────────
def finish_pipeline(spec: Dict, description: str = "", out_dir: str = "", base_name: str = "",
                    vision_used: bool = False, warnings: Optional[List[str]] = None,
                    known_dims: Optional[Dict] = None) -> Dict:
    """normalize → (تحجيم للمقاسات الحقيقية) → بناء → تصدير → كود. يعيد نفس شكل image_to_3d_pipeline."""
    warnings = list(warnings or [])
    if not out_dir:
        out_dir = os.path.join(os.path.expanduser("~"), "Desktop", "karami_vault_files", "models_3d")
    os.makedirs(out_dir, exist_ok=True)
    if not base_name:
        from datetime import datetime
        base_name = "dz_3d_" + datetime.now().strftime("%Y%m%d_%H%M%S")
    spec = normalize_spec(spec, description)
    if not spec["parts"]:
        return {"success": False, "error": "لا توجد أجزاء صالحة في المواصفات", "warnings": warnings}
    kd = known_dims or {}
    if any(_f(kd.get(k)) > 0 for k in ("width", "depth", "height")):
        spec = scale_spec_to_dimensions(spec, kd.get("width", 0), kd.get("depth", 0), kd.get("height", 0))
    mn, mx = spec_bounds(spec)
    spec["overall"] = {"width": round(mx[0] - mn[0], 1), "depth": round(mx[1] - mn[1], 1),
                       "height": round(mx[2] - mn[2], 1)}

    built = build_model_from_spec(spec)
    if not built["success"]:
        return {"success": False, "error": built["error"], "warnings": warnings}
    exp = export_files(built["scene"], spec, out_dir, base_name)
    if not exp["success"]:
        return {"success": False, "error": exp["error"], "warnings": warnings}

    code = generate_executable_python(spec)
    code_path = os.path.join(out_dir, f"{base_name}_builder.py")
    with open(code_path, "w", encoding="utf-8") as f:
        f.write(code)
    return {
        "success": True,
        "object_type": spec.get("object_type"),
        "vision_used": vision_used or bool(spec.get("vision_used")),
        "parts_count": len(spec["parts"]),
        "layers": sorted({p["layer"] for p in spec["parts"]}),
        "colors": {p["name"]: p.get("color") for p in spec["parts"]},
        "overall": spec.get("overall"),
        "paths": exp["paths"],
        "code_path": code_path,
        "spec": spec,
        "python_code": code,
        "warnings": warnings,
    }


def multi_image_to_3d_pipeline(images, description: str = "", out_dir: str = "", base_name: str = "",
                               known_dims: Optional[Dict] = None) -> Dict:
    """
    عدة صور (أمام/جانب/أعلى...) لنفس الشيء → مجسم واحد.
    known_dims = {"width":..,"depth":..,"height":..} بالمم (من البحث في الويب أو من القياس اليدوي).
    """
    desc = description or ""
    kd = known_dims or {}
    if any(_f(kd.get(k)) > 0 for k in ("width", "depth", "height")):
        desc += (f" | KNOWN REAL DIMENSIONS (mm): width={_f(kd.get('width')) or '?'}, "
                 f"depth={_f(kd.get('depth')) or '?'}, height={_f(kd.get('height')) or '?'}")
    warnings: List[str] = []
    spec, vision_used = None, False
    if images:
        res = analyze_images_to_spec(images, desc)
        if res.get("success") and res["spec"].get("parts"):
            spec, vision_used = res["spec"], True
        else:
            warnings.append(f"تعذّر تحليل الصور ({res.get('error', 'unknown')}) — تم استخدام المقاسات القياسية.")
    if spec is None:
        spec = standard_spec_from_description(desc)
    return finish_pipeline(spec, desc, out_dir, base_name, vision_used, warnings, known_dims)
