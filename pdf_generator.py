# -*- coding: utf-8 -*-
# pdf_generator.py — DZ-RetroFit v25.16 — تقرير بحث أولي (غير رسمي) بصيغة PDF
#
# v25.16 (B4): العربية تظهر الآن متصلة ومقروءة (TrueType + إعادة تشكيل + اتجاه RTL)
#              بدل علامة «؟» التي كان يفرضها خط Helvetica الأساسي.
#              عند غياب الخط/المكتبات: تراجع آمن للسلوك القديم + سطر توضيحي في التقرير.
# v25.16 (B1): العنوان صار «تقرير بحث أولي (غير رسمي)» بدل «شهادة» — لا صفة رسمية ولا ربط بـINAPI.
from datetime import datetime
from typing import Dict

import pdf_arabic_dz as ar

# ── حالة الدعم العربي لهذه الوثيقة (تُضبط عند التوليد) ──
_AR_OK = False
_FAMILY = "Helvetica"


def _safe(text) -> str:
    """تنقية للنص عند العمل بخط لاتيني فقط (خط Helvetica لا يقبل العربية)."""
    return str(text if text is not None else "").replace("•", "-").encode("latin-1", "replace").decode("latin-1")


def _txt(text) -> str:
    """النص الجاهز للرسم: عربي متصل ومرتّب إن توفر الدعم، وإلا لاتيني مُنقّى."""
    return ar.prepare(text) if _AR_OK else _safe(text)


def _font(pdf, style: str = "", size: float = 10) -> None:
    """يضبط الخط الحالي: الخط العربي إن توفّر، وإلا Helvetica (للاتيني فقط)."""
    if _AR_OK:
        try:
            pdf.set_font(_FAMILY, style, size)
            return
        except Exception:
            try:
                pdf.set_font(_FAMILY, "", size)
                return
            except Exception:
                pass
    try:
        pdf.set_font("Helvetica", style, size)
    except Exception:
        pdf.set_font("Helvetica", "", size)


def _cell(pdf, w, h, txt="", align="", newline=True):
    """cell متوافقة مع كل إصدارات fpdf2 (الجديدة والقديمة)."""
    out = _txt(txt)
    try:
        if newline:
            pdf.cell(w, h, out, align=align, new_x="LMARGIN", new_y="NEXT")
        else:
            pdf.cell(w, h, out, align=align)
    except TypeError:
        pdf.cell(w, h, out, ln=1 if newline else 0, align=align)


def _multi(pdf, w, h, txt):
    out = _txt(txt)
    try:
        pdf.multi_cell(w, h, out, new_x="LMARGIN", new_y="NEXT", align="R")
    except TypeError:
        pdf.multi_cell(w, h, out)


def generate_preliminary_search_report(query: str, inapi_results: Dict, order_id: int = None):
    """يولّد **تقرير بحث أولي (غير رسمي)** ويعيد bytes، أو b"ERROR: ..." عند الفشل.

    الاسم يعكس الحقيقة: تقرير استرشادي، لا شهادة ولا وثيقة رسمية (B1 + B-2).
    """
    global _AR_OK, _FAMILY
    try:
        from fpdf import FPDF
    except ImportError:
        return b"ERROR: pip install fpdf2"

    inapi_results = inapi_results or {}

    class DZPDF(FPDF):
        def header(self):
            _font(self, "B", 15)
            self.set_text_color(160, 120, 0)
            _cell(self, 0, 9, "DZ-RetroFit | تقرير بحث أولي (غير رسمي) — Preliminary Search Report", "C")
            _font(self, "", 9)
            self.set_text_color(90, 90, 90)
            _cell(self, 0, 6, "وثيقة استرشادية غير صادرة عن INAPI — يلزم مراجعة محامي ملكية صناعية معتمد", "C")
            self.set_draw_color(160, 120, 0)
            self.line(10, 26, 200, 26)
            self.ln(4)

        def footer(self):
            self.set_y(-15)
            _font(self, "I", 8)
            self.set_text_color(128, 128, 128)
            _cell(self, 0, 8, f"Page {self.page_no()} | DZ-RetroFit v25.16 | {datetime.now().strftime('%Y-%m-%d')}",
                  "C", newline=False)

    similar = int(inapi_results.get("similar_found", 0) or 0)
    pdf = DZPDF()
    try:
        pdf.set_margins(12, 12, 12)
    except Exception:
        pass
    family = ar.register(pdf)
    _AR_OK = bool(family)
    _FAMILY = family or "Helvetica"
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=18)

    def line(txt, h=7):
        _cell(pdf, 0, h, txt)

    # ── بيانات البحث ──
    _font(pdf, "B", 12)
    pdf.set_text_color(30, 30, 30)
    line("بيانات البحث — Search Details")
    _font(pdf, "", 11)
    pdf.set_text_color(0, 0, 0)
    line(f"الاستعلام: {query}")
    line(f"تاريخ البحث: {inapi_results.get('search_date', datetime.now().strftime('%Y-%m-%d'))}")
    line(f"رقم الطلب: {order_id if order_id else 'غير مرتبط بطلب'}")
    pdf.ln(3)

    # ── النتيجة ──
    _font(pdf, "B", 12)
    line("النتيجة — Results")
    _font(pdf, "B", 11)
    if similar > 0:
        pdf.set_text_color(200, 0, 0)
    else:
        pdf.set_text_color(0, 150, 0)
    line(f"مستوى الخطر: {inapi_results.get('risk_level', 'غير محدد')}")
    pdf.set_text_color(0, 0, 0)
    _font(pdf, "", 11)
    line(f"تشابهات محتملة: {similar} — إجمالي النتائج: {inapi_results.get('results_count', 0)}")
    pdf.ln(3)

    # ── التعديلات المقترحة ──
    mods = inapi_results.get("modifications") or []
    if mods:
        _font(pdf, "B", 12)
        pdf.set_text_color(0, 100, 200)
        line("تعديلات مقترحة للامتثال — Smart Modifications")
        _font(pdf, "", 10)
        pdf.set_text_color(0, 0, 0)
        for mod in list(mods)[:3]:
            title = mod.get("title", "") if isinstance(mod, dict) else str(mod)
            score = mod.get("compliance_score", "?") if isinstance(mod, dict) else "?"
            _cell(pdf, 0, 6, f"• {title} — نسبة الامتثال {score} بالمئة")
        pdf.ln(2)

    # ── التوصية ──
    reco = inapi_results.get("recommendation", "")
    if reco:
        _font(pdf, "B", 12)
        pdf.set_text_color(0, 100, 200)
        line("التوصية — Recommendation")
        _font(pdf, "", 10)
        pdf.set_text_color(0, 0, 0)
        _multi(pdf, 0, 6, str(reco)[:800])
        pdf.ln(2)

    # ── تنبيه قانوني ──
    _font(pdf, "I", 9)
    pdf.set_text_color(110, 110, 110)
    _multi(pdf, 0, 5,
           "هذا التقرير مُولَّد آلياً من منصة DZ-RetroFit كمسودة استرشادية فقط، وليس شهادة ولا وثيقة رسمية، "
           "وليس صادراً عن المعهد الوطني الجزائري للملكية الصناعية (INAPI) ولا معتمداً منه. "
           "النتائج مؤشرات أولية بلا حجية قانونية، والفحص الرسمي وحده يُجرى لدى INAPI.")

    if not _AR_OK:
        pdf.ln(2)
        _font(pdf, "I", 8)
        pdf.set_text_color(160, 0, 0)
        _cell(pdf, 0, 5, "Arabic text is shown as '?' here: no Arabic font/shaping available on this machine.")

    out = pdf.output()
    return bytes(out) if not isinstance(out, str) else out.encode("latin-1")


# ── توافق خلفي (B-2): الاسم القديم يبقى يعمل لكنه غير مفضّل ──
def generate_patent_search_certificate(query: str, inapi_results: Dict, order_id: int = None):
    """اسم قديم (Deprecated) — استعمل `generate_preliminary_search_report`.

    يُبقي الكود الخارجي/الواجهات القديمة تعمل بلا كسر، ويُنبّه في وضع التطوير فقط.
    """
    import warnings

    warnings.warn(
        "generate_patent_search_certificate اسم قديم؛ استعمل generate_preliminary_search_report",
        DeprecationWarning,
        stacklevel=2,
    )
    return generate_preliminary_search_report(query, inapi_results, order_id)
