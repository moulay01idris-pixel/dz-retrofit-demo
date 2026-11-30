# -*- coding: utf-8 -*-
# study_pdf_dz.py — DZ-RetroFit v25.17 — ملخّص تسليم دراسة (غير رسمي) بصيغة PDF
#
# لماذا وحدة مستقلة؟ لأن `pdf_generator.py` مخصّص لتقرير البحث الأولي،
# ولا نريد خلط مستندين مختلفين في ملف واحد.
# العربية متصلة عبر `pdf_arabic_dz` (TrueType + تشكيل + RTL)، مع تراجع آمن.
#
# ملاحظة تقنية: fpdf2 يُبقي مؤشّر x عند الهامش الأيمن بعد multi_cell،
# فأي `multi_cell(0, …)` لاحق يفشل بـ«Not enough horizontal space».
# لذلك كل رسم يمرّ عبر `_mc()` الذي يعيد x إلى الهامش الأيسر أولاً.
import os
from datetime import datetime
from typing import Any, Dict, List, Optional

import pdf_arabic_dz as ar


def _make_pdf():
    from fpdf import FPDF

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    return pdf


def _setup(pdf):
    """يعيد (family, arabic_ok) بعد محاولة تسجيل خط عربي."""
    family = ar.register(pdf)
    if family:
        return family, True
    pdf.set_font("Helvetica", "", 10)
    return "Helvetica", False


def delivery_report(study: Dict[str, Any], milestones: List[Dict[str, Any]],
                    files: List[Dict[str, Any]], client_name: str = "",
                    expert_name: str = "", invoice_label: str = "") -> Optional[bytes]:
    """يبني PDF للتسليم. يُرجع bytes أو None عند الفشل (الواجهة تعرض السبب)."""
    try:
        pdf = _make_pdf()
        family, arabic_ok = _setup(pdf)

        def txt(value) -> str:
            if arabic_ok:
                return ar.prepare(value)
            return str(value or "").encode("latin-1", "replace").decode("latin-1")

        def font(style: str = "", size: int = 10) -> None:
            try:
                pdf.set_font(family, style, size)
            except Exception:
                pdf.set_font(family, "", size)

        def mc(height: float, text: str) -> None:
            """نص متعدّد الأسطر مع إعادة المؤشّر إلى الهامش الأيسر."""
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(0, height, txt(text))

        def line(label: str, value: str) -> None:
            font("", 10)
            mc(7, f"{label}: {value}")

        from dz_consultancy_dz import STUDY_STATUS, STUDY_TYPES

        font("B", 16)
        mc(10, "ملخّص تسليم دراسة مشروع (غير رسمي)")
        font("", 9)
        mc(
            6,
            "وثيقة عمل أُعدّت بطلب العميل — ليست وثيقة رسمية، ولا حكماً استثمارياً، "
            "ولا تُغني عن محاسب أو محامٍ أو مهندس مسؤول.",
        )
        pdf.ln(3)

        line("رقم الدراسة", f"#{study.get('id')}")
        line("النوع", STUDY_TYPES.get(study.get("study_type", ""), study.get("study_type", "")))
        line("العنوان", str(study.get("title", "")))
        line("القطاع", str(study.get("sector") or "—"))
        line("صاحب الطلب", client_name or f"#{study.get('client_id')}")
        line("الخبير المسند", expert_name or "—")
        line("السعر", f"{int(study.get('price_dzd') or 0)} دج")
        line("الفاتورة", invoice_label or "—")
        line("تاريخ التسليم", str(study.get("delivered_at") or "")[:19].replace("T", " "))
        pdf.ln(2)

        font("B", 12)
        mc(8, "مسار الدراسة")
        font("", 9)
        for m in milestones:
            stage = STUDY_STATUS.get(m.get("stage", ""), m.get("stage", ""))
            when = str(m.get("created_at") or "")[:10]
            note = (m.get("note") or "")[:110]
            mc(6, f"• {stage} — {when} {('- ' + note) if note else ''}")
        pdf.ln(2)

        font("B", 12)
        mc(8, "الملفات المرفقة")
        font("", 9)
        if files:
            for f in files:
                size_kb = int(f.get("size_bytes") or 0) / 1024.0
                mc(6, f"• {f.get('filename')} ({size_kb:.0f} KB)")
        else:
            mc(6, "لا ملفات مرفقة.")
        pdf.ln(2)

        font("B", 12)
        mc(8, "ملاحظة التسليم")
        font("", 9)
        mc(6, str(study.get("report_note") or "—"))
        pdf.ln(4)

        font("", 8)
        mc(
            5,
            f"أُصدر هذا الملخّص آلياً في {datetime.now().strftime('%Y-%m-%d %H:%M')} "
            "من منصة DZ-RetroFit — نسخة للعميل.",
        )
        out = pdf.output()
        return bytes(out)
    except Exception:
        # تشخيص اختياري: شغّل بـDZ_PDF_DEBUG=1 لرؤية السبب الحقيقي بدل فشل صامت
        if os.environ.get("DZ_PDF_DEBUG"):
            import traceback

            traceback.print_exc()
        return None
