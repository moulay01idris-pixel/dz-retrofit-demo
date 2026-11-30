# -*- coding: utf-8 -*-
# ui_major_studies_dz.py — DZ-RetroFit v25.17 — مركز دراسات المشاريع الكبرى (7 مراحل)
#
# سير العمل مفروض في النواة (`dz_consultancy_dz.advance_study`):
#   submitted → reviewed → priced → paid → assigned → in_progress → delivered
# لا قفز مراحل، ولا إسناد قبل دفع مؤكَّد.
from __future__ import annotations

from typing import Any, Dict, Optional

import streamlit as st

import billing_dz as B
import dz_consultancy_dz as C
import study_pdf_dz as SP


def _inv_state(invoice_id: Optional[int]) -> str:
    if not invoice_id:
        return "— لا فاتورة —"
    inv = B.get_invoice(int(invoice_id))
    if not inv:
        return "فاتورة غير موجودة"
    state = "مدفوعة ✅" if inv.get("status") == "paid" else "غير مدفوعة ⏳"
    return f"{inv['number']} · {inv['total_dzd']} دج · {state}"


def _progress(stage: str) -> None:
    order = ["submitted", "reviewed", "priced", "paid", "assigned", "in_progress", "delivered"]
    if stage == "cancelled":
        st.error("هذه الدراسة ملغاة.")
        return
    idx = order.index(stage) if stage in order else 0
    pct = int(round((idx + 1) / len(order) * 100))
    st.progress(pct / 100.0, text=f"{C.STUDY_STATUS.get(stage, stage)} — {pct}%")


def _experts_map() -> Dict[int, str]:
    return {
        int(e["id"]): f"{e['full_name']} — {C.SPECIALTIES.get(e['specialty'], e['specialty'])}"
        for e in C.list_experts()
    }


def _upload_block(study_id: int, user: Dict[str, Any], key_prefix: str) -> None:
    with st.expander("📎 إرفاق ملف (حد 8 ميغابايت · 20 ملفاً)"):
        up = st.file_uploader(
            "اختر ملفاً (PDF · صور · جداول)", key=f"up_{key_prefix}_{study_id}",
            accept_multiple_files=False,
        )
        if up is not None and st.button("⬆️ رفع", key=f"upb_{key_prefix}_{study_id}"):
            ok, msg = C.save_study_file(study_id, up.name, up.getvalue(), int(user["id"]))
            (st.success if ok else st.error)(msg)
            if ok:
                st.rerun()
        files = C.study_files(study_id)
        if files:
            st.table([
                {
                    "الملف": f["filename"],
                    "الحجم": f"{int(f['size_bytes'] or 0) / 1024:.0f} KB",
                    "البصمة": (f["sha256"] or "")[:12],
                }
                for f in files
            ])
        else:
            st.caption("لا ملفات بعد.")


def _study_card(study: Dict[str, Any], user: Dict[str, Any], ctx: str = "mine") -> None:
    sid = int(study["id"])
    k = f"{ctx}_{sid}"  # مفتاح فريد: البطاقة تُرسم في تبويبين
    is_admin = C.is_admin(user)
    exp = C.expert_for_user(int(user["id"]))
    can_act = is_admin or (bool(exp) and study.get("lead_expert_id") == exp["id"])

    st.markdown(f"#### #{sid} · {study['title']}")
    st.caption(
        f"{C.STUDY_TYPES.get(study['study_type'], study['study_type'])} · "
        f"القطاع: {study.get('sector') or '—'} · طلب: {str(study.get('created_at'))[:10]}"
    )
    _progress(study["stage"])

    meta = {
        "السعر": f"{int(study['price_dzd'])} دج" if study.get("price_dzd") else "لم يُسعَّر",
        "الفاتورة": _inv_state(study.get("invoice_id")),
        "الخبير المسند": "—" if not study.get("lead_expert_id") else
                          (_experts_map().get(int(study["lead_expert_id"])) or f"#{study['lead_expert_id']}"),
        "تاريخ التسليم": str(study.get("delivered_at") or "—")[:16].replace("T", " "),
    }
    st.table([{"البند": k, "القيمة": v} for k, v in meta.items()])
    with st.expander("📝 وصف الطلب"):
        st.markdown(study["description"])

    _upload_block(sid, user, ctx)

    if is_admin:
        stage = study["stage"]
        cols = st.columns(4)
        if stage == "submitted":
            if cols[0].button("1️⃣ اعتماد المراجعة الأولية", key=f"rv_{k}"):
                ok, msg = C.advance_study(sid, "reviewed", int(user["id"]), "مراجعة أولية")
                (st.success if ok else st.error)(msg)
                if ok:
                    st.rerun()
        if stage == "reviewed":
            price = cols[0].number_input(
                "تسعير الدراسة (دج)", min_value=1000, max_value=2000000, value=45000,
                step=1000, key=f"pr_{k}",
            )
            if cols[0].button("2️⃣ تسعير وإصدار فاتورة", key=f"prb_{k}"):
                ok, msg = C.price_study(sid, int(price), int(user["id"]))
                (st.success if ok else st.error)(msg)
                if ok:
                    st.rerun()
        if stage in ("priced", "paid") and study.get("invoice_id"):
            inv = B.get_invoice(int(study["invoice_id"])) or {}
            if inv.get("status") != "paid":
                with st.form(f"spay_{k}"):
                    c1, c2 = st.columns(2)
                    method = c1.selectbox(
                        "طريقة الدفع", list(B.PAY_METHODS.keys()),
                        format_func=lambda m: B.PAY_METHODS[m], key=f"sm_{k}",
                    )
                    ref = c2.text_input("مرجع الوصل", key=f"sr_{k}")
                    if st.form_submit_button("✅ تأكيد الدفع"):
                        ok, msg = B.pay_invoice(int(study["invoice_id"]), method, ref)
                        (st.success if ok else st.error)(msg)
                        if ok:
                            st.rerun()
            elif stage == "priced":
                if cols[1].button("3️⃣ تسجيل «مدفوعة»", key=f"pd_{k}"):
                    ok, msg = C.advance_study(sid, "paid", int(user["id"]), "دفع مؤكَّد")
                    (st.success if ok else st.error)(msg)
                    if ok:
                        st.rerun()

        if stage == "paid":
            experts = _experts_map()
            if experts:
                pick = cols[2].selectbox(
                    "إسناد إلى خبير", list(experts.keys()),
                    format_func=lambda k: experts[k], key=f"sa_{k}",
                )
                if cols[2].button("4️⃣ إسناد", key=f"sab_{k}"):
                    ok, msg = C.assign_study(sid, int(pick), int(user["id"]))
                    if ok:
                        # الإسناد ثم اعتماد المرحلة في خطوة واحدة (النواة تمنع «assigned» بلا خبير)
                        ok2, msg2 = C.advance_study(sid, "assigned", int(user["id"]), "إسناد معتمد")
                        msg = f"{msg} {msg2}" if ok2 else f"{msg} — تعذّر اعتماد المرحلة: {msg2}"
                    (st.success if ok else st.error)(msg)
                    if ok:
                        st.rerun()
            else:
                cols[2].warning("لا خبراء فعّالون — أضِفهم في مركز الاستشارات.")

        if stage == "assigned" and can_act:
            if st.button("5️⃣ بدء التنفيذ", key=f"sip_{k}"):
                ok, msg = C.advance_study(sid, "in_progress", int(user["id"]), "بدء العمل")
                (st.success if ok else st.error)(msg)
                if ok:
                    st.rerun()

        if stage == "in_progress" and can_act:
            note = st.text_area(
                "ملخّص التسليم *", key=f"sn_{k}", height=90,
                placeholder="ما الذي سُلِّم؟ النتائج الرئيسية والملفات…",
            )
            if st.button("6️⃣ تسليم الدراسة وإقفالها", key=f"sdb_{k}"):
                if len((note or "").strip()) < 20:
                    st.error("اكتب ملخّصاً واضحاً (20 حرفاً على الأقل).")
                else:
                    ok, msg = C.advance_study(sid, "delivered", int(user["id"]), note)
                    (st.success if ok else st.error)(msg)
                    if ok:
                        st.rerun()

        if stage in ("submitted", "reviewed", "priced", "paid", "assigned", "in_progress"):
            cnote = st.text_input("سبب الإلغاء", key=f"scn_{k}")
            if st.button("🚫 إلغاء الدراسة", key=f"scb_{k}"):
                if len((cnote or "").strip()) < 5:
                    st.error("اكتب سبباً واضحاً.")
                else:
                    ok, msg = C.advance_study(sid, "cancelled", int(user["id"]), cnote)
                    (st.success if ok else st.error)(msg)
                    if ok:
                        st.rerun()

    if study["stage"] == "delivered":
        if st.button("📄 توليد ملخّص التسليم (PDF)", key=f"pdf_{k}"):
            st.session_state[f"_study_pdf_{k}"] = SP.delivery_report(
                study, C.milestones(sid), C.study_files(sid),
                client_name=f"#{study['client_id']}",
                expert_name=_experts_map().get(int(study["lead_expert_id"] or 0), ""),
                invoice_label=_inv_state(study.get("invoice_id")),
            ) or b""
        blob = st.session_state.get(f"_study_pdf_{k}")
        if blob:
            st.download_button(
                "⬇️ تحميل ملخّص التسليم", blob,
                file_name=f"DZ_Study_{sid}_delivery.pdf", mime="application/pdf",
                key=f"dl_{k}",
            )
        elif blob == b"":
            st.error("تعذّر توليد الـPDF — تحقّق من مكتبة fpdf والخط العربي.")

    with st.expander("🧭 سجل المراحل"):
        ms = C.milestones(sid)
        if ms:
            st.table([
                {
                    "المرحلة": C.STUDY_STATUS.get(m["stage"], m["stage"]),
                    "التاريخ": str(m["created_at"])[:16].replace("T", " "),
                    "ملاحظة": (m["note"] or "")[:70],
                }
                for m in ms
            ])
        else:
            st.caption("لا مراحل بعد.")


def _tab_new(user: Dict[str, Any]) -> None:
    st.markdown("### 📥 طلب دراسة جديدة")
    st.caption(
        "أربعة أنواع: جدوى أولية · تقنية وقابلية تصنيع · تكاليف ومالية · ملف جاهزية للممولين. "
        "الدراسة تُسعَّر بعد مراجعة أولية، وتُدفع يدوياً قبل الإسناد."
    )
    with st.form("dz_study_new"):
        stype = st.selectbox(
            "نوع الدراسة *", list(C.STUDY_TYPES.keys()),
            format_func=lambda k: C.STUDY_TYPES[k],
        )
        title = st.text_input("عنوان المشروع/الدراسة *", placeholder="مثال: مصنع بلوك إسمنتي — الجلفة")
        sector = st.text_input("القطاع (اختياري)", placeholder="مواد بناء · غذائي · خدمات…")
        description = st.text_area(
            "وصف المشروع *", height=160,
            placeholder="الفكرة، الطاقة الإنتاجية، السوق المستهدف، رأس المال المتاح، وما تحتاجه بدقة…",
        )
        submitted = st.form_submit_button("📤 إرسال الطلب", use_container_width=True)
    if submitted:
        ok, msg, sid = C.create_study(int(user["id"]), stype, title, description, sector)
        if ok:
            st.success(f"{msg} رقم الدراسة: **#{sid}** — أرفق ملفاتك من تبويب «📂 دراساتي».")
            st.rerun()
        else:
            st.error(msg)


def _tab_mine(user: Dict[str, Any]) -> None:
    rows = C.studies_for_user(int(user["id"]))
    st.markdown(f"### 📂 دراساتي ({len(rows)})")
    if not rows:
        st.info("لا دراسات بعد — ابدأ من «📥 طلب دراسة جديدة».")
        return
    for row in rows:
        with st.expander(
            f"#{row['id']} · {row['title'][:60]} — {C.STUDY_STATUS.get(row['stage'], row['stage'])}"
        ):
            _study_card(row, user, "mine")


def _tab_admin(user: Dict[str, Any]) -> None:
    if not C.is_admin(user):
        st.info("لوحة الإدارة للمشرف فقط.")
        return
    s = C.stats()
    c1, c2, c3 = st.columns(3)
    c1.metric("الدراسات", s["studies"])
    c2.metric("دراسات مفتوحة", s["studies_open"])
    c3.metric("فواتير غير مدفوعة", s["unpaid"])

    stage_filter = st.selectbox(
        "تصفية بالمرحلة", ["all"] + list(C.STUDY_STATUS.keys()),
        format_func=lambda k: "الكل" if k == "all" else C.STUDY_STATUS[k],
        key="_study_filter",
    )
    rows = C.all_studies(None if stage_filter == "all" else stage_filter)
    if not rows:
        st.info("لا دراسات في هذه المرحلة.")
    for row in rows:
        with st.expander(
            f"#{row['id']} · {row['title'][:60]} — {C.STUDY_STATUS.get(row['stage'], row['stage'])}"
        ):
            _study_card(row, user, "admin")


def render_major_studies(user: Dict[str, Any]) -> None:
    st.markdown("## 📊 مركز دراسات المشاريع الكبرى")
    st.caption(
        "دراسات الجدوى والتقنية والمالية وملفات الممولين — سير عمل من 7 مراحل، "
        "بمراجعة بشرية وتسعير معلن وتأكيد دفع قبل الإسناد."
    )
    t1, t2, t3 = st.tabs(["📥 طلب دراسة جديدة", "📂 دراساتي", "🛡️ لوحة الإدارة"])
    with t1:
        _tab_new(user)
    with t2:
        _tab_mine(user)
    with t3:
        _tab_admin(user)
