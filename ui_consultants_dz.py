# -*- coding: utf-8 -*-
# ui_consultants_dz.py — DZ-RetroFit v25.17 — واجهة مركز الاستشارات والخبراء
#
# القاعدة: الواجهة لا تنفّذ انتقال حالة بنفسها — كل شيء عبر `dz_consultancy_dz`
# الذي يفرض الترتيب وشرط الدفع. هنا عرض وإدخال فقط.
from __future__ import annotations

from typing import Any, Dict, Optional

import streamlit as st

import billing_dz as B
import dz_consultancy_dz as C


def _inv_label(invoice_id: Optional[int]) -> str:
    if not invoice_id:
        return "— لا فاتورة —"
    inv = B.get_invoice(int(invoice_id))
    if not inv:
        return "فاتورة غير موجودة"
    state = "مدفوعة ✅" if inv.get("status") == "paid" else "غير مدفوعة ⏳"
    return f"{inv['number']} · {inv['total_dzd']} دج · {state}"


def _status_badge(status: str) -> str:
    return C.CONSULT_STATUS.get(status, status)


def _expert_options() -> Dict[int, str]:
    return {
        int(e["id"]): f"{e['full_name']} — {C.SPECIALTIES.get(e['specialty'], e['specialty'])} "
                       f"({int(e['hourly_rate_dzd'])} دج/ساعة)"
        for e in C.list_experts()
    }


def _confirm_payment(invoice_id: int, key: str) -> None:
    """تأكيد دفع يدوي — للمشرف فقط، عبر محرّك الفوترة نفسه (لا جدول موازٍ)."""
    with st.form(f"pay_{key}"):
        method = st.selectbox(
            "طريقة الدفع", list(B.PAY_METHODS.keys()),
            format_func=lambda m: B.PAY_METHODS[m], key=f"m_{key}",
        )
        reference = st.text_input("مرجع الوصل (رقم التحويل/الوصل)", key=f"r_{key}")
        if st.form_submit_button("✅ تأكيد استلام المبلغ", use_container_width=True):
            ok, msg = B.pay_invoice(int(invoice_id), method, reference)
            if ok:
                st.success(msg)
                st.rerun()
            else:
                st.error(msg)


def _tab_new_request(user: Dict[str, Any]) -> None:
    st.markdown("### 📝 طلب استشارة جديدة")
    st.caption(
        "الأسعار **تقديرية** بالدينار، والدفع **يدوي** (نقداً أو تحويل بنكي) ويؤكّده المشرف. "
        "لا تُقبل أي استشارة قبل تأكيد الدفع."
    )
    experts = _expert_options()
    with st.form("dz_consult_new"):
        title = st.text_input("عنوان الطلب *", placeholder="مثال: تدعيم جدار حامل في مبنى قديم")
        description = st.text_area(
            "وصف مفصّل *", height=140,
            placeholder="اكتب المشكلة، الأبعاد، والمعطيات التي تريد رأياً فيها…",
        )
        col1, col2 = st.columns(2)
        ctype = col1.selectbox(
            "نوع الاستشارة", list(C.CONSULT_TYPES.keys()),
            format_func=lambda k: C.CONSULT_TYPES[k],
        )
        preferred = col2.text_input("الموعد المفضّل (اختياري)", placeholder="2026-11-05 صباحاً")
        budget = st.number_input(
            "ميزانيتك التقديرية (دج) — اختياري", min_value=0, max_value=500000,
            value=0, step=500, help="اتركها صفراً إن لم تحدّد.",
        )
        exp_choice = st.selectbox(
            "تخصيص خبير (اختياري)",
            [0] + list(experts.keys()),
            format_func=lambda k: "بدون تخصيص — تختار الإدارة" if k == 0 else experts[k],
        )
        submitted = st.form_submit_button("📤 إرسال الطلب", use_container_width=True)

    if submitted:
        ok, msg, rid = C.create_request(
            int(user["id"]), title, description, ctype, preferred,
            float(budget) if budget else None, exp_choice or None,
        )
        if ok:
            st.success(f"{msg} رقم الطلب: **#{rid}**")
            st.rerun()
        else:
            st.error(msg)


def _request_card(req: Dict[str, Any], user: Dict[str, Any], is_admin: bool,
                  can_act: bool, ctx: str = "mine") -> None:
    rid = int(req["id"])
    k = f"{ctx}_{rid}"  # مفتاح فريد: البطاقة تُرسم في تبويبين
    with st.expander(
        f"#{rid} · {req['title'][:70]} — {_status_badge(req['status'])}", expanded=False
    ):
        st.markdown(req["description"])
        meta = {
            "النوع": C.CONSULT_TYPES.get(req["consultation_type"], req["consultation_type"]),
            "الموعد المفضّل": req.get("preferred_date") or "—",
            "الميزانية المعلنة": f"{int(req['budget_dzd'])} دج" if req.get("budget_dzd") else "—",
            "السعر": f"{int(req['price_dzd'])} دج" if req.get("price_dzd") else "لم يُسعَّر بعد",
            "الفاتورة": _inv_label(req.get("invoice_id")),
            "تاريخ الطلب": str(req.get("created_at", ""))[:16].replace("T", " "),
        }
        if req.get("admin_note"):
            meta["ملاحظة الإدارة"] = req["admin_note"]
        st.table([{"البند": k, "القيمة": v} for k, v in meta.items()])

        if not can_act:
            return

        inv_id = req.get("invoice_id")
        if inv_id and (B.get_invoice(int(inv_id)) or {}).get("status") != "paid" and is_admin:
            st.warning("الفاتورة غير مدفوعة — لن تُقبل الاستشارة قبل تأكيد الدفع.")
            _confirm_payment(int(inv_id), f"{ctx}req{rid}")

        cols = st.columns(3)
        if is_admin and req["status"] == "pending":
            price = cols[0].number_input(
                "السعر (دج)", min_value=500, max_value=500000, value=3000, step=500,
                key=f"pp_{k}",
            )
            if cols[0].button("💰 تسعير وإصدار فاتورة", key=f"pb_{k}"):
                ok, msg = C.set_request_price(rid, int(price), actor_id=int(user["id"]))
                (st.success if ok else st.error)(msg)
                if ok:
                    st.rerun()

        if is_admin and req["status"] in ("pending", "quoted"):
            experts = _expert_options()
            if experts:
                pick = cols[1].selectbox(
                    "إسناد إلى", list(experts.keys()),
                    format_func=lambda k: experts[k], key=f"ex_{k}",
                )
                if cols[1].button("👤 إسناد", key=f"xb_{k}"):
                    ok, msg = C.assign_request(rid, int(pick), actor_id=int(user["id"]))
                    (st.success if ok else st.error)(msg)
                    if ok:
                        st.rerun()

        if req["status"] == "quoted" and is_admin:
            if cols[2].button("✅ قبول الاستشارة", key=f"ab_{k}",
                              help="يتطلب فاتورة مدفوعة"):
                ok, msg = C.set_request_status(rid, "accepted", actor_id=int(user["id"]))
                (st.success if ok else st.error)(msg)
                if ok:
                    st.rerun()

        if req["status"] == "accepted" and can_act:
            if cols[2].button("🏁 تسجيل الإنجاز", key=f"cb_{k}"):
                ok, msg = C.set_request_status(rid, "completed", actor_id=int(user["id"]))
                (st.success if ok else st.error)(msg)
                if ok:
                    st.rerun()

        if req["status"] in ("pending", "quoted", "accepted") and is_admin:
            note = st.text_input("سبب الإلغاء", key=f"cn_{k}")
            if st.button("🚫 إلغاء الطلب", key=f"cxb_{k}"):
                if len(note.strip()) < 5:
                    st.error("اكتب سبباً واضحاً (5 أحرف على الأقل).")
                else:
                    ok, msg = C.set_request_status(
                        rid, "cancelled", actor_id=int(user["id"]), note=note
                    )
                    (st.success if ok else st.error)(msg)
                    if ok:
                        st.rerun()


def _tab_my_requests(user: Dict[str, Any]) -> None:
    is_admin = C.is_admin(user)
    rows = C.requests_for_user(int(user["id"]))
    st.markdown(f"### 📋 استشاراتي ({len(rows)})")
    if not rows:
        st.info("لا توجد طلبات بعد — ابدأ من تبويب «📝 طلب استشارة جديدة».")
        return
    exp = C.expert_for_user(int(user["id"]))
    for req in rows:
        can_act = is_admin or (bool(exp) and req.get("expert_id") == exp["id"])
        _request_card(req, user, is_admin, can_act, "mine")


def _tab_admin(user: Dict[str, Any]) -> None:
    if not C.is_admin(user):
        st.info("هذه اللوحة للمشرف فقط. تستطيع متابعة طلباتك من تبويب «📋 استشاراتي».")
        return

    s = C.stats()
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("الطلبات", s["consults"])
    c2.metric("طلبات مفتوحة", s["consults_open"])
    c3.metric("خبراء فعّالون", s["experts"])
    c4.metric("فواتير غير مدفوعة", s["unpaid"])

    st.divider()
    st.markdown("### 🗂️ كل الطلبات")
    status_filter = st.selectbox(
        "تصفية بالحالة", ["all"] + list(C.CONSULT_STATUS.keys()),
        format_func=lambda k: "الكل" if k == "all" else C.CONSULT_STATUS[k],
        key="_consult_filter",
    )
    rows = C.all_requests(None if status_filter == "all" else status_filter)
    if not rows:
        st.info("لا طلبات في هذه الحالة.")
    for req in rows:
        _request_card(req, user, True, True, "admin")

    st.divider()
    st.markdown("### 👥 الخبراء")
    with st.form("dz_add_expert"):
        st.caption("الخبير يجب أن يكون **حساباً مسجّلاً** في المنصة؛ أدخل رقم حسابه (id).")
        col1, col2, col3 = st.columns(3)
        uid = col1.number_input("رقم الحساب (id)", min_value=1, value=1, step=1)
        name = col2.text_input("الاسم المعروض")
        spec = col3.selectbox(
            "التخصص", list(C.SPECIALTIES.keys()),
            format_func=lambda k: C.SPECIALTIES[k],
        )
        col4, col5 = st.columns(2)
        rate = col4.number_input("الأجر التقديري للساعة (دج)", min_value=0, max_value=100000,
                                 value=1500, step=100)
        bio = col5.text_input("نبذة قصيرة (اختياري)")
        if st.form_submit_button("➕ إضافة خبير", use_container_width=True):
            ok, msg, _ = C.add_expert(int(uid), name, spec, bio, float(rate), int(user["id"]))
            (st.success if ok else st.error)(msg)
            if ok:
                st.rerun()

    experts = C.list_experts(active_only=False)
    if experts:
        for e in experts:
            col1, col2, col3, col4 = st.columns([3, 2, 1, 1])
            col1.write(f"**{e['full_name']}**")
            col2.write(C.SPECIALTIES.get(e["specialty"], e["specialty"]))
            col3.write(f"{int(e['hourly_rate_dzd'])} دج/س")
            state = "فعّال ✅" if e["is_active"] else "موقوف ⛔"
            if col4.button("إيقاف" if e["is_active"] else "تفعيل",
                           key=f"exp_t_{e['id']}"):
                ok, msg = C.set_expert_active(int(e["id"]), not bool(e["is_active"]),
                                              int(user["id"]))
                (st.success if ok else st.error)(msg)
                if ok:
                    st.rerun()

    with st.expander("🧾 آخر أحداث التدقيق"):
        tail = C.audit_tail(30)
        if tail:
            st.table([
                {
                    "الوقت": str(r["created_at"])[:16].replace("T", " "),
                    "الكيان": r["entity"],
                    "المرجع": r["entity_id"],
                    "الإجراء": r["action"],
                    "الفاعل": r["actor_id"],
                    "تفصيل": (r["detail"] or "")[:60],
                }
                for r in tail
            ])
        else:
            st.caption("لا أحداث بعد.")


def render_consultants(user: Dict[str, Any]) -> None:
    """نقطة الدخول من `app_main`."""
    st.markdown("## 🧑‍💼 مركز الاستشارات والخبراء")
    st.caption(
        "جلسات استشارية مع خبراء في الهندسة والترميم والملكية الصناعية والقانون التجاري والاقتصاد. "
        "الطلب يُراجع، يُسعَّر، ثم يُدفع يدوياً ويُؤكَّد من المشرف قبل الإسناد."
    )
    tab1, tab2, tab3 = st.tabs(["📝 طلب استشارة جديدة", "📋 استشاراتي", "🛡️ لوحة الإدارة"])
    with tab1:
        _tab_new_request(user)
    with tab2:
        _tab_my_requests(user)
    with tab3:
        _tab_admin(user)
