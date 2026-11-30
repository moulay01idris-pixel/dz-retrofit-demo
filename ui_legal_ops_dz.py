# -*- coding: utf-8 -*-
# ui_legal_ops_dz.py — DZ-RetroFit v25.17 — لوحة إشعارات الإزالة وسجل الحوادث (مشرف)
from __future__ import annotations

from typing import Any, Dict

import streamlit as st

import legal_ops_dz as L


def _tab_takedowns(user: Dict[str, Any]) -> None:
    s = L.stats()
    c1, c2 = st.columns(2)
    c1.metric("إشعارات مفتوحة", s["takedowns_open"])
    c2.metric("إجمالي الإشعارات", s["takedowns_total"])

    st.caption(
        "كل إشعار يُفحص بشرياً قبل أي إزالة — لا حذف آلي. "
        "القرار يحتاج تعليلاً مكتوباً يُحفظ في السجل."
    )
    rows = L.list_takedowns()
    if not rows:
        st.info("لا إشعارات إزالة بعد.")
        return

    for r in rows:
        tid = int(r["id"])
        label = L.TAKEDOWN_STATUS.get(r["status"], r["status"])
        with st.expander(f"#{tid} · {r['product_label'] or '—'} — {label}"):
            st.write(f"**مقدّم الإشعار:** {r['claimant_name']} · {r['contact']}")
            st.write(f"**سبب الإشعار:** {r['claim_text']}")
            st.caption(f"وصل: {str(r['created_at'])[:16].replace('T', ' ')}")
            if r.get("resolution"):
                st.info(f"القرار: {r['resolution']}")

            if r["status"] in ("open", "reviewing"):
                note = st.text_area("تعليل القرار *", key=f"td_n_{tid}", height=80)
                col1, col2, col3 = st.columns(3)
                if r["status"] == "open" and col1.button("🔍 بدء الفحص", key=f"td_rv_{tid}"):
                    ok, msg = L.set_takedown_status(tid, "reviewing", int(user["id"]))
                    (st.success if ok else st.error)(msg)
                    if ok:
                        st.rerun()
                if col2.button("🗑️ إزالة المحتوى", key=f"td_rm_{tid}"):
                    if len(note.strip()) < 10:
                        st.error("اكتب تعليلاً (10 أحرف على الأقل).")
                    else:
                        ok, msg = L.set_takedown_status(tid, "removed", int(user["id"]), note)
                        (st.success if ok else st.error)(msg)
                        if ok:
                            st.rerun()
                if col3.button("🚫 رفض الإشعار", key=f"td_rj_{tid}"):
                    if len(note.strip()) < 10:
                        st.error("اكتب تعليلاً (10 أحرف على الأقل).")
                    else:
                        ok, msg = L.set_takedown_status(tid, "rejected", int(user["id"]), note)
                        (st.success if ok else st.error)(msg)
                        if ok:
                            st.rerun()
            else:
                st.caption("مُقفل — لا إجراءات إضافية.")


def _tab_incidents(user: Dict[str, Any]) -> None:
    s = L.stats()
    c1, c2, c3 = st.columns(3)
    c1.metric("حوادث غير مقفلة", s["incidents_open"])
    c2.metric("تجاوزت المهلة", s["incidents_overdue"])
    c3.metric("إجمالي الحوادث", s["incidents_total"])

    with st.expander("📋 الإجراء المعتمد (اقرأه قبل التسجيل)", expanded=False):
        st.markdown(L.BREACH_PROCEDURE)

    with st.form("dz_log_incident"):
        st.markdown("#### ➕ تسجيل حادث جديد")
        col1, col2 = st.columns(2)
        kind = col1.selectbox(
            "نوع الحادث", list(L.INCIDENT_KINDS.keys()),
            format_func=lambda k: L.INCIDENT_KINDS[k],
        )
        severity = col2.selectbox(
            "الخطورة", list(L.SEVERITIES.keys()),
            format_func=lambda k: L.SEVERITIES[k],
        )
        description = st.text_area(
            "الوصف *", height=120,
            placeholder="ماذا حدث؟ ما البيانات/الحسابات المعنية؟ كيف عُلم به؟",
        )
        if st.form_submit_button("🚨 تسجيل الحادث", use_container_width=True):
            ok, msg, _ = L.log_incident(kind, severity, description, int(user["id"]))
            (st.success if ok else st.error)(msg)
            if ok:
                st.rerun()

    rows = L.list_incidents()
    if not rows:
        st.info("لا حوادث مسجّلة — وهذا هو الوضع المطلوب.")
        return

    for r in rows:
        iid = int(r["id"])
        state = L.INCIDENT_STATUS.get(r["status"], r["status"])
        overdue = L.is_overdue(r)
        head = (f"#{iid} · {L.INCIDENT_KINDS.get(r['kind'], r['kind'])} — {state}"
                + ("  ⏰ تجاوزت المهلة" if overdue else ""))
        with st.expander(head):
            if overdue:
                st.error(
                    f"تجاوزت مهلة الإبلاغ الداخلية ({L.NOTIFY_DAYS} أيام). "
                    f"الاستحقاق كان {str(r['due_at'])[:16].replace('T', ' ')}."
                )
            st.write(r["description"])
            meta = {
                "الخطورة": L.SEVERITIES.get(r["severity"], r["severity"]),
                "زمن العلم": str(r["discovered_at"])[:16].replace("T", " "),
                "الاستحقاق الداخلي": str(r["due_at"])[:16].replace("T", " "),
                "الاحتواء": str(r["contained_at"] or "—")[:16].replace("T", " "),
                "الإبلاغ": str(r["notified_at"] or "—")[:16].replace("T", " "),
                "الإقفال": str(r["closed_at"] or "—")[:16].replace("T", " "),
            }
            st.table([{"البند": k, "القيمة": v} for k, v in meta.items()])
            if r.get("action_taken"):
                st.info(f"ما جرى: {r['action_taken']}")

            if r["status"] != "closed":
                action = st.text_area("ما جرى فعلياً *", key=f"in_a_{iid}", height=80)
                cols = st.columns(3)
                if r["status"] == "open" and cols[0].button("🛑 احتواء الحادث", key=f"in_c_{iid}"):
                    ok, msg = L.set_incident_status(iid, "contained", int(user["id"]), action or "احتواء أولي")
                    (st.success if ok else st.error)(msg)
                    if ok:
                        st.rerun()
                if r["status"] == "contained" and cols[1].button("📣 تسجيل الإبلاغ", key=f"in_n_{iid}"):
                    if len(action.strip()) < 10:
                        st.error("اكتب كيف أُبلغ ومن أُبلغ (10 أحرف على الأقل).")
                    else:
                        ok, msg = L.set_incident_status(iid, "notified", int(user["id"]), action)
                        (st.success if ok else st.error)(msg)
                        if ok:
                            st.rerun()
                if cols[2].button("🔒 إقفال الحادث", key=f"in_x_{iid}"):
                    if len(action.strip()) < 10:
                        st.error("اكتب الدرس المستفاد/الإجراء الوقائي (10 أحرف على الأقل).")
                    else:
                        ok, msg = L.set_incident_status(iid, "closed", int(user["id"]), action)
                        (st.success if ok else st.error)(msg)
                        if ok:
                            st.rerun()


def render_legal_ops(user: Dict[str, Any]) -> None:
    st.markdown("## 🚨 إشعارات الإزالة وسجل الحوادث")
    st.caption(
        "مساحة إدارية: إشعارات حقوق المحتوى (P1-4) وحوادث البيانات (P1-8). "
        "كل قرار يُسجَّل بفاعله وتعليله. هذه سجلات داخلية ولا تُغني عن الإبلاغ الرسمي."
    )
    if not L or user.get("role") != "admin":
        st.info("هذه الصفحة للمشرف فقط.")
        return
    t1, t2 = st.tabs(["🗑️ إشعارات إزالة المحتوى", "🚨 سجل الحوادث"])
    with t1:
        _tab_takedowns(user)
    with t2:
        _tab_incidents(user)
