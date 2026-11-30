# image_export_dz.py — DZ-RetroFit v25.18 — تصدير الصور: PNG / JPG / PDF + الحجم الدقيق
import io
from typing import Optional, Tuple

from PIL import Image, ImageOps

PAGES_MM = {"a4": (210, 297), "a3": (297, 420)}
FORMATS = {
    "png": "PNG — أعلى جودة",
    "jpg": "JPG — حجم أصغر للمشاركة",
    "pdf_a4": "PDF — صفحة A4 (للطباعة)",
    "pdf_a3": "PDF — صفحة A3 (بوستر)",
    "pdf_fit": "PDF — بحجم الصورة نفسه",
}


def _open(raw: bytes) -> Optional[Image.Image]:
    try:
        im = Image.open(io.BytesIO(raw))
        im.load()
        return im.convert("RGB")
    except Exception:
        return None


def resize_exact(im: Image.Image, size: Optional[Tuple[int, int]], fit: str = "cover") -> Image.Image:
    """يضبط الحجم الدقيق: cover يقصّ الزوائد، contain يضيف هوامش بيضاء."""
    if not size:
        return im
    w, h = int(size[0]), int(size[1])
    if fit == "contain":
        out = ImageOps.contain(im, (w, h), Image.LANCZOS)
        canvas = Image.new("RGB", (w, h), (255, 255, 255))
        canvas.paste(out, ((w - out.width) // 2, (h - out.height) // 2))
        return canvas
    return ImageOps.fit(im, (w, h), Image.LANCZOS)


def export(raw: bytes, fmt: str = "png", size: Optional[Tuple[int, int]] = None, fit: str = "cover",
           dpi: int = 200, margin_mm: float = 8.0, jpg_quality: int = 92) -> Optional[Tuple[bytes, str, str]]:
    """يعيد (bytes, mime, امتداد) أو None إن كانت الصورة غير صالحة."""
    im = _open(raw)
    if im is None:
        return None
    im = resize_exact(im, size, fit)
    buf = io.BytesIO()
    if fmt == "jpg":
        im.save(buf, format="JPEG", quality=int(jpg_quality), optimize=True)
        return buf.getvalue(), "image/jpeg", "jpg"
    if fmt in ("pdf_a4", "pdf_a3", "pdf_fit"):
        if fmt == "pdf_fit":
            page = im
        else:
            pw_mm, ph_mm = PAGES_MM["a4" if fmt == "pdf_a4" else "a3"]
            if im.width > im.height:          # صورة أفقية ⇒ صفحة أفقية
                pw_mm, ph_mm = ph_mm, pw_mm
            pw, ph = int(pw_mm / 25.4 * dpi), int(ph_mm / 25.4 * dpi)
            m = int(margin_mm / 25.4 * dpi)
            inner = ImageOps.contain(im, (pw - 2 * m, ph - 2 * m), Image.LANCZOS)
            page = Image.new("RGB", (pw, ph), (255, 255, 255))
            page.paste(inner, ((pw - inner.width) // 2, (ph - inner.height) // 2))
        page.save(buf, format="PDF", resolution=float(dpi))
        return buf.getvalue(), "application/pdf", "pdf"
    im.save(buf, format="PNG")
    return buf.getvalue(), "image/png", "png"
