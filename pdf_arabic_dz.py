# -*- coding: utf-8 -*-
# pdf_arabic_dz.py — DZ-RetroFit — دعم العربية داخل PDF (B4)
#
# المشكلة: خط PDF الافتراضي (Helvetica) لا يحتوي حروفاً عربية ⇒ كل نص عربي يظهر «؟».
# الحل: خط TrueType من النظام (Arial/Tahoma) + إعادة تشكيل الحروف (arabic_reshaper)
#        + ترتيب ثنائي الاتجاه (python-bidi) ⇒ نص عربي متصل ومقروء من اليمين.
#
# يعمل بتراجع آمن: إن غاب أي مكوّن يعود للسلوك القديم (استبدال) بدل الانهيار.
from __future__ import annotations

import os
from pathlib import Path
from typing import Optional, Tuple

# ── كشف النص العربي ──────────────────────────────────────────────
_AR_RANGES = (
    (0x0600, 0x06FF),  # Arabic
    (0x0750, 0x077F),  # Arabic Supplement
    (0x08A0, 0x08FF),  # Arabic Extended-A
    (0xFB50, 0xFDFF),  # Arabic Presentation Forms-A
    (0xFE70, 0xFEFF),  # Arabic Presentation Forms-B
)


def has_arabic(text: object) -> bool:
    """هل يحتوي النص حرفاً عربياً واحداً على الأقل؟"""
    if text is None:
        return False
    for ch in str(text):
        code = ord(ch)
        if any(lo <= code <= hi for lo, hi in _AR_RANGES):
            return True
    return False


# ── الخطوط ──────────────────────────────────────────────────────
_PROJECT_DIR = Path(__file__).resolve().parent
_WIN_FONTS = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"

_REGULAR_NAMES = ("arial.ttf", "tahoma.ttf", "segoeui.ttf", "times.ttf", "trado.ttf", "simpo.ttf")
_BOLD_NAMES = ("arialbd.ttf", "tahomabd.ttf", "segoeuib.ttf", "timesbd.ttf", "tradbdo.ttf")


def find_font(bold: bool = False) -> Optional[str]:
    """أول خط TrueType متاح يدعم العربية. يمكن فرضه بمتغيّر البيئة DZ_PDF_FONT."""
    env = os.environ.get("DZ_PDF_FONT")
    if env and Path(env).is_file():
        return env

    # خطوط المشروع (إن أراد كريم إضافة خط خاص لاحقاً)
    local = _PROJECT_DIR / "fonts"
    if local.is_dir():
        for p in sorted(local.glob("*.ttf")):
            return str(p)

    names = _BOLD_NAMES if bold else _REGULAR_NAMES
    for name in names:
        candidate = _WIN_FONTS / name
        if candidate.is_file():
            return str(candidate)
    return None


# ── مكتبات التشكيل ──────────────────────────────────────────────
def deps_ok() -> Tuple[bool, bool, bool]:
    """(arabic_reshaper, bidi, uharfbuzz) — كل عنصر True إن كان مثبتاً."""
    ok_reshaper = ok_bidi = ok_hb = False
    try:
        import arabic_reshaper  # noqa: F401
        ok_reshaper = True
    except Exception:
        pass
    try:
        import bidi  # noqa: F401
        ok_bidi = True
    except Exception:
        pass
    try:
        import uharfbuzz  # noqa: F401
        ok_hb = True
    except Exception:
        pass
    return ok_reshaper, ok_bidi, ok_hb


def shaping_ready() -> bool:
    """هل يمكن عرض العربية بشكل صحيح؟ (خط + مكتبتا التشكيل والاتجاه)"""
    reshaper, bidiok, _ = deps_ok()
    return bool(find_font()) and reshaper and bidiok


def shape(text: object) -> str:
    """يحوّل النص إلى صورته المتصلة والمرتّبة (RTL) الجاهزة للرسم بمحرف LTR.

    يُرجع النص كما هو إن كانت المكتبات غائبة (تراجع آمن).
    """
    raw = "" if text is None else str(text)
    if not raw or not has_arabic(raw):
        return raw
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display
    except Exception:
        return raw
    try:
        reshaper = arabic_reshaper.ArabicReshaper(configuration={"delete_harakat": False,
                                                                "support_ligatures": True})
        return get_display(reshaper.reshape(raw))
    except Exception:
        try:
            return get_display(arabic_reshaper.reshape(raw))
        except Exception:
            return raw


def prepare(text: object) -> str:
    """النص النهائي للرسم: صحيح للعربية، ومُنقّى للخطوط اللاتينية فقط عند الحاجة."""
    raw = "" if text is None else str(text)
    if shaping_ready():
        return shape(raw)
    return raw.replace("•", "-").encode("latin-1", "replace").decode("latin-1")


def register(pdf, bold_path: Optional[str] = None) -> Optional[str]:
    """يسجّل خطاً عربياً في مستند fpdf ويُرجع اسم العائلة، أو None عند الفشل."""
    regular = find_font(bold=False)
    if not regular:
        return None
    try:
        pdf.add_font("DZArabic", "", regular)
    except Exception:
        return None
    bold = bold_path or find_font(bold=True)
    # Arial/Tahoma لا تملك نمطاً مائلاً عربياً حقيقياً ⇒ نُسند المائل للنمط العادي
    # حتى لا تختفي العربية في الأسطر المائلة (التنبيه القانوني مثلاً).
    for style, path in (("B", bold), ("I", regular), ("BI", bold or regular)):
        if path:
            try:
                pdf.add_font("DZArabic", style, path)
            except Exception:
                pass
    return "DZArabic"


def status_line() -> str:
    """سطر تشخيصي صادق (يُطبع في الاختبارات/السجل)."""
    reshaper, bidiok, hb = deps_ok()
    font = find_font()
    return (f"font={os.path.basename(font) if font else 'NONE'} | "
            f"reshaper={reshaper} | bidi={bidiok} | harfbuzz={hb} | ready={shaping_ready()}")
