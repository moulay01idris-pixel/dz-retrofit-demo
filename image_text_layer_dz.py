# image_text_layer_dz.py — DZ-RetroFit v25.18 — طبقة نص عربي + شعار فوق أي صورة
# لماذا؟ نماذج توليد الصور تخطئ في الحروف العربية. الحل المحترف: ولّد الصورة بلا نص،
# ثم اكتب النص بخط عربي حقيقي (تشكيل الحروف + اتجاه RTL) — فوري ومجاني ولا يستهلك الحصة.
# الخطوط: Tajawal و Amiri (رخصة OFL المفتوحة) داخل مجلد fonts_dz/، وإلا خطوط ويندوز (Tahoma/Arial).

import io
import os
import unicodedata
from typing import Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, features

try:  # تشكيل الحروف العربية (مدرج في requirements.txt)
    import arabic_reshaper
    from bidi.algorithm import get_display
    _HAS_SHAPING = True
except Exception:  # pragma: no cover
    _HAS_SHAPING = False

# إن توفّر محرك Raqm في Pillow فهو يشكّل الحروف ويرتّب RTL بنفسه (لا نعيد التشكيل مرتين).
# وإلا نشكّل يدوياً بـ arabic-reshaper + python-bidi ونفرض المحرك الأساسي.
_RAQM = bool(features.check("raqm")) and not os.environ.get("DZ_FORCE_BASIC_TEXT")
if _HAS_SHAPING:
    _RESHAPER = arabic_reshaper.ArabicReshaper(configuration={"support_ligatures": False})

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.path.join(BASE_DIR, "fonts_dz")

FONTS: Dict[str, Dict] = {
    "tajawal": {"label": "Tajawal — عصري وواضح", "regular": "Tajawal-Regular.ttf", "bold": "Tajawal-ExtraBold.ttf"},
    "amiri":   {"label": "Amiri — نسخ كلاسيكي أنيق", "regular": "Amiri-Regular.ttf", "bold": "Amiri-Bold.ttf"},
    "system":  {"label": "خط النظام (Tahoma / Arial)", "regular": "", "bold": ""},
}

_SYSTEM_REGULAR = [
    r"C:\Windows\Fonts\tahoma.ttf", r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\segoeui.ttf",
    "/Library/Fonts/Arial Unicode.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]
_SYSTEM_BOLD = [
    r"C:\Windows\Fonts\tahomabd.ttf", r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\segoeuib.ttf",
    "/Library/Fonts/Arial Unicode.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]

# مواضع الطبقات الجاهزة
LAYOUTS: Dict[str, Dict] = {
    "ad": {
        "label": "📣 إعلان (عنوان أعلى + تواصل أسفل)",
        "bands": [{"pos": "top", "h": 0.36, "mode": "grad"}, {"pos": "bottom", "h": 0.26, "mode": "grad"}],
        "stacks": [{"anchor": "top", "y": 0.045, "keys": ["title", "subtitle"]},
                   {"anchor": "bottom", "y": 0.045, "keys": ["brand", "contact"]}],
    },
    "caption": {
        "label": "🏷️ عنوان أسفل الصورة",
        "bands": [{"pos": "bottom", "h": 0.42, "mode": "grad"}],
        "stacks": [{"anchor": "bottom", "y": 0.05, "keys": ["title", "subtitle", "brand", "contact"]}],
    },
    "center": {
        "label": "🎯 عنوان في المنتصف (بوستر)",
        "bands": [{"pos": "full", "h": 1.0, "mode": "flat", "k": 0.55}],
        "stacks": [{"anchor": "middle", "y": 0.5, "keys": ["title", "subtitle"]},
                   {"anchor": "bottom", "y": 0.05, "keys": ["brand", "contact"]}],
    },
    "bar": {
        "label": "📐 شريط سفلي كامل (غلاف / كتيّب)",
        "bands": [{"pos": "bottom", "h": 0.30, "mode": "solid", "auto": True}],
        "stacks": [{"anchor": "bottom", "y": 0.04, "keys": ["title", "subtitle", "brand", "contact"]}],
    },
}

# حجم الخط نسبةً إلى (العرض+الارتفاع)/2، اللون، سميك؟، أقصى عدد أسطر
BLOCK_STYLE: Dict[str, Tuple[float, str, bool, int]] = {
    "title": (0.085, "main", True, 2),
    "subtitle": (0.043, "accent", False, 2),
    "brand": (0.050, "accent", True, 1),
    "contact": (0.036, "main", False, 2),
}
TEXT_KEYS = ["title", "subtitle", "brand", "contact"]


# ───────────────────────── الخطوط والتشكيل ─────────────────────────
def font_path(font_key: str, bold: bool) -> Optional[str]:
    meta = FONTS.get(font_key) or FONTS["tajawal"]
    name = meta["bold" if bold else "regular"]
    if name:
        p = os.path.join(FONT_DIR, name)
        if os.path.exists(p):
            return p
    for p in (_SYSTEM_BOLD if bold else _SYSTEM_REGULAR):
        if os.path.exists(p):
            return p
    return None


def _load_font(path: Optional[str], size: int):
    size = max(8, int(size))
    if path:
        try:
            eng = ImageFont.Layout.RAQM if _RAQM else ImageFont.Layout.BASIC
            return ImageFont.truetype(path, size, layout_engine=eng)
        except Exception:
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    try:
        return ImageFont.load_default(size)
    except Exception:
        return ImageFont.load_default()


def has_arabic(s: str) -> bool:
    for c in str(s or ""):
        o = ord(c)
        if 0x0600 <= o <= 0x06FF or 0x0750 <= o <= 0x077F or 0xFB50 <= o <= 0xFDFF or 0xFE70 <= o <= 0xFEFF:
            return True
    return False


def shape(s: str) -> str:
    """يحوّل النص المنطقي إلى نص جاهز للرسم. مع Raqm يُترك كما هو (المحرك يتكفّل بكل شيء)."""
    s = str(s or "")
    if _RAQM or not _HAS_SHAPING or not has_arabic(s):
        return s
    try:
        shaped = _RESHAPER.reshape(s)
        # بعض الخطوط (Tajawal/Almarai) تفتقد أشكال «المنفصل» ضمن Presentation Forms ⇒ نستبدلها بالحرف الأساسي
        shaped = "".join(
            unicodedata.normalize("NFKC", c) if unicodedata.decomposition(c).startswith("<isolated>") else c
            for c in shaped)
        return get_display(shaped)
    except Exception:
        return s


def _hex(c: str, default=(255, 255, 255)) -> Tuple[int, int, int]:
    try:
        c = str(c).lstrip("#")
        if len(c) == 3:
            c = "".join(ch * 2 for ch in c)
        return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
    except Exception:
        return default


def _wrap(text: str, font, max_w: float, max_lines: int) -> Optional[List[str]]:
    """يلفّ النص على الكلمات (بالترتيب المنطقي). None إن لم يتّسع."""
    out: List[str] = []
    for para in str(text).split("\n"):
        words = para.split()
        cur = ""
        for wd in words:
            trial = (cur + " " + wd).strip()
            if font.getlength(shape(trial)) <= max_w or not cur:
                cur = trial
            else:
                out.append(cur)
                cur = wd
        if cur:
            out.append(cur)
    if not out or len(out) > max_lines:
        return None
    if any(font.getlength(shape(ln)) > max_w for ln in out):
        return None
    return out


def _fit(text: str, path: Optional[str], start: int, max_w: float, max_lines: int, min_size: int):
    size = int(start)
    while size >= min_size:
        font = _load_font(path, size)
        lines = _wrap(text, font, max_w, max_lines)
        if lines:
            return font, lines, size
        size = int(size * 0.94)
    font = _load_font(path, min_size)
    lines = _wrap(text, font, 10 ** 9, 99) or [text]
    return font, lines, min_size


# ───────────────────────── الأشرطة والشعار ─────────────────────────
def _band_layer(W: int, H: int, band: Dict, color, opacity: float) -> Image.Image:
    alpha = np.zeros((H, W), dtype=np.float32)
    bh = max(1, int(H * float(band.get("h", 0.3))))
    mode = band.get("mode", "grad")
    pos = band.get("pos", "bottom")
    if mode == "flat":
        alpha[:, :] = opacity * float(band.get("k", 0.5))
    elif mode == "solid":
        a = np.full((bh,), min(1.0, opacity + 0.25), dtype=np.float32)
        if pos == "top":
            alpha[:bh, :] = a[:, None]
        else:
            alpha[H - bh:, :] = a[:, None]
    else:
        ramp = np.linspace(1.0, 0.0, bh, dtype=np.float32) ** 1.3 * opacity
        if pos == "top":
            alpha[:bh, :] = ramp[:, None]
        else:
            alpha[H - bh:, :] = ramp[::-1][:, None]
    layer = Image.new("RGBA", (W, H), color + (0,))
    layer.putalpha(Image.fromarray((alpha * 255).astype(np.uint8), "L"))
    return layer


def _prep_logo(logo_bytes: Optional[bytes], W: int, scale: float) -> Optional[Image.Image]:
    if not logo_bytes:
        return None
    try:
        logo = Image.open(io.BytesIO(logo_bytes))
        logo.load()
        logo = logo.convert("RGBA")
    except Exception:
        return None
    side = max(24, int(W * float(scale)))
    logo.thumbnail((side, side), Image.LANCZOS)
    return logo


def _paste_logo(base: Image.Image, logo: Image.Image, pos: str) -> Image.Image:
    W, H = base.size
    m = int(W * 0.03)
    x = m if pos in ("tl", "bl") else W - logo.width - m
    y = m if pos in ("tl", "tr") else H - logo.height - m
    base.alpha_composite(logo, (max(0, x), max(0, y)))
    return base


# ───────────────────────── التركيب الرئيسي ─────────────────────────
def compose(image_bytes: bytes, layout: str = "ad", texts: Optional[Dict[str, str]] = None,
            font_key: str = "tajawal", color_main: str = "#FFFFFF", color_accent: str = "#FFD700",
            band_color: str = "#000000", band_opacity: float = 0.65, stroke: bool = True,
            align: str = "center", logo_bytes: Optional[bytes] = None, logo_pos: str = "tr",
            logo_scale: float = 0.16) -> Optional[bytes]:
    """يرسم النص والشعار فوق الصورة ويعيد PNG (أو None إن كانت الصورة غير صالحة)."""
    try:
        base = Image.open(io.BytesIO(image_bytes))
        base.load()
    except Exception:
        return None
    base = base.convert("RGBA")
    W, H = base.size
    spec = LAYOUTS.get(layout) or LAYOUTS["ad"]
    texts = {k: str((texts or {}).get(k, "") or "").strip() for k in TEXT_KEYS}
    cols = {"main": _hex(color_main), "accent": _hex(color_accent, (255, 215, 0))}
    bcol = _hex(band_color, (0, 0, 0))
    unit = (W + H) / 2.0
    margin = int(W * 0.06)
    max_w = W - 2 * margin
    gap = int(unit * 0.012)

    logo_img = _prep_logo(logo_bytes, W, logo_scale)
    logo_zone = (logo_img.height + int(W * 0.045)) if logo_img is not None else 0
    anchor_x = {"center": W // 2, "right": W - margin, "left": margin}.get(align, W // 2)
    pil_anchor = {"center": "ma", "right": "ra", "left": "la"}.get(align, "ma")

    # 1) نقيس كل كتلة نص ونحدّد موضعها
    plans = []   # (blocks, heights, y_top, total, anchor)
    for st in spec["stacks"]:
        blocks = []
        for key in st["keys"]:
            txt = texts.get(key, "")
            if not txt:
                continue
            factor, ckey, bold, max_lines = BLOCK_STYLE[key]
            path = font_path(font_key, bold)
            start = int(unit * factor)
            font, lines, size = _fit(txt, path, start, max_w, max_lines, max(14, int(start * 0.45)))
            blocks.append((font, lines, cols[ckey], size))
        if not blocks:
            continue
        heights = [int(len(b[1]) * b[3] * 1.28) for b in blocks]
        total = sum(heights) + gap * (len(blocks) - 1)
        if st["anchor"] == "top":
            y0 = int(H * st["y"])
            if logo_zone and logo_pos in ("tl", "tr"):
                y0 = max(y0, logo_zone)
        elif st["anchor"] == "bottom":
            y0 = H - int(H * st["y"]) - total
            if logo_zone and logo_pos in ("bl", "br"):
                y0 = min(y0, H - logo_zone - total)
        else:
            y0 = int(H * st["y"] - total / 2)
        plans.append((blocks, heights, max(0, y0), total, st["anchor"]))

    # 2) أشرطة التعتيم (فقط إن وُجد نص). الشريط الصلب التلقائي يتّسع لمحتواه.
    if plans:
        for band in spec["bands"]:
            band = dict(band)
            if band.get("auto"):
                bottoms = [p for p in plans if p[4] == "bottom"]
                if bottoms:
                    need = H - min(p[2] for p in bottoms) + int(unit * 0.03)
                    band["h"] = min(0.85, max(float(band["h"]), need / float(H)))
            base.alpha_composite(_band_layer(W, H, band, bcol, float(band_opacity)))

    # 3) نرسم الظل ثم النص
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    top = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    td = ImageDraw.Draw(top)
    for blocks, heights, y, _total, _anchor in plans:
        for (font, lines, color, size), hh in zip(blocks, heights):
            ly = y
            for ln in lines:
                shaped = shape(ln)
                off = max(2, int(size * 0.045))
                sd.text((anchor_x + off, ly + off), shaped, font=font, fill=(0, 0, 0, 170), anchor=pil_anchor)
                if stroke:
                    td.text((anchor_x, ly), shaped, font=font, fill=color + (255,), anchor=pil_anchor,
                            stroke_width=max(1, int(size * 0.045)), stroke_fill=(0, 0, 0, 200))
                else:
                    td.text((anchor_x, ly), shaped, font=font, fill=color + (255,), anchor=pil_anchor)
                ly += int(size * 1.28)
            y += hh + gap

    shadow = shadow.filter(ImageFilter.GaussianBlur(max(2, int(unit * 0.006))))
    base.alpha_composite(shadow)
    base.alpha_composite(top)
    if logo_img is not None:
        base = _paste_logo(base, logo_img, logo_pos)
    buf = io.BytesIO()
    base.convert("RGB").save(buf, format="PNG")
    return buf.getvalue()
