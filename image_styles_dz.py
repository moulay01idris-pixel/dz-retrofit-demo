# image_styles_dz.py — DZ-RetroFit v25.17 — أنماط وأبعاد استوديو الصور (على نمط Playground)
# أنماط جاهزة بنقرة واحدة + نسب أبعاد. لا يعتمد على أي ملف آخر.

from typing import Dict, List, Tuple

# كل نمط: أيقونة + اسم عربي + لاحقة إنجليزية تُضاف للبرومت + وضع فحص الجودة
STYLES: Dict[str, Dict] = {
    "none":         {"icon": "✨", "label": "بلا نمط", "suffix": "", "mode": "auto"},
    "photo":        {"icon": "📷", "label": "صورة واقعية",
                     "suffix": "photorealistic photograph, natural lighting, sharp focus, 35mm lens, fine detail",
                     "mode": "auto"},
    "cinematic":    {"icon": "🎬", "label": "سينمائي",
                     "suffix": "cinematic still, dramatic lighting, shallow depth of field, color graded, anamorphic look",
                     "mode": "auto"},
    "arch":         {"icon": "🏢", "label": "عمارة",
                     "suffix": "architectural photography, clean lines, golden hour light, wide angle, magazine quality",
                     "mode": "architecture"},
    "interior":     {"icon": "🛋️", "label": "تصميم داخلي",
                     "suffix": "interior design photography, soft natural window light, styled space, warm tones",
                     "mode": "interior"},
    "render3d":     {"icon": "🧊", "label": "3D Render",
                     "suffix": "high quality 3D render, global illumination, soft shadows, physically based materials",
                     "mode": "product"},
    "product":      {"icon": "📦", "label": "منتج",
                     "suffix": "studio product shot, seamless background, softbox lighting, crisp detail",
                     "mode": "product"},
    "illustration": {"icon": "🖌️", "label": "رسم توضيحي",
                     "suffix": "digital illustration, clean shapes, rich color palette, detailed",
                     "mode": "auto"},
    "anime":        {"icon": "🎌", "label": "أنمي",
                     "suffix": "anime style illustration, vibrant colors, clean line art, detailed background",
                     "mode": "auto"},
    "watercolor":   {"icon": "🎨", "label": "ألوان مائية",
                     "suffix": "watercolor painting, soft washes, paper texture, delicate brush strokes",
                     "mode": "auto"},
    "logo":         {"icon": "🏷️", "label": "شعار",
                     "suffix": "minimal flat vector logo, bold simple shapes, centered, plain white background",
                     "mode": "marketing"},
    "blueprint":    {"icon": "📐", "label": "مخطط هندسي",
                     "suffix": "technical blueprint drawing, orthogonal lines, crisp white lines on blue, no noise",
                     "mode": "blueprint"},
}

# نسب الأبعاد (الأبعاد مضاعفات 16 كما تتوقع محركات FLUX)
ASPECTS: List[Tuple[str, str, Tuple[int, int]]] = [
    ("1:1",  "1:1 مربع",        (1024, 1024)),
    ("4:5",  "4:5 منشور",       (896, 1120)),
    ("9:16", "9:16 ستوري",      (720, 1280)),
    ("16:9", "16:9 عرض",        (1280, 720)),
    ("4:3",  "4:3 صورة",        (1024, 768)),
    ("3:2",  "3:2 كاميرا",      (1152, 768)),
    ("2:3",  "2:3 عمودي",       (768, 1152)),
    ("3:1",  "3:1 غلاف",        (1536, 512)),
]

ASPECT_KEYS: List[str] = [a[0] for a in ASPECTS]
_ASPECT_MAP: Dict[str, Tuple[int, int]] = {a[0]: a[2] for a in ASPECTS}
_ASPECT_LABEL: Dict[str, str] = {a[0]: a[1] for a in ASPECTS}


def aspect_size(key: str) -> Tuple[int, int]:
    return _ASPECT_MAP.get(key, (1024, 1024))


def aspect_label(key: str) -> str:
    return _ASPECT_LABEL.get(key, key)


def style_label(key: str) -> str:
    s = STYLES.get(key) or STYLES["none"]
    return f"{s['icon']} {s['label']}"


def style_mode(key: str) -> str:
    return (STYLES.get(key) or STYLES["none"])["mode"]


def apply_style(prompt: str, key: str) -> str:
    """يضيف لاحقة النمط للبرومت (إن لم تكن موجودة أصلاً)."""
    s = (STYLES.get(key) or STYLES["none"])["suffix"]
    p = str(prompt or "").strip()
    if not s or s.lower() in p.lower():
        return p
    return f"{p}, {s}" if p else s
