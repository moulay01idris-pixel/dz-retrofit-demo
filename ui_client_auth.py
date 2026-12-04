# -*- coding: utf-8 -*-
"""بوابة دخول الزبائن — طبقة واجهة فوق auth_dz.py.

قاعدة صارمة: هذا الملف لا يلمس منطق بوابة الزبون الأصلية.
يعرض شاشة دخول/تسجيل، ثم يمرّر إلى render_client_portal كما هي.
إن تعذّر تحميل وحدة الحسابات لأي سبب، يعمل كزائر بلا تعطيل القسم.
"""
from __future__ import annotations

import streamlit as st

SESSION_KEY = "_dz_client_user"


def _auth_module():
    try:
        import auth_dz as _auth

        _auth.init_auth_db()
        return _auth
    except Exception:
        return None


def _current_user(auth):
    if auth is None:
        return None
    token = st.session_state.get("_dz_client_token", "")
    if not token:
        return None
    try:
        return auth.get_user_by_token(token)
    except Exception:
        return None


def _login_tab(auth) -> None:
    st.markdown("#### تسجيل الدخول")
    with st.form("dz_client_login"):
        email = st.text_input("البريد الإلكتروني", placeholder="email@example.com", key="dz_login_email")
        password = st.text_input("كلمة المرور", type="password", key="dz_login_pass")
        ok = st.form_submit_button("دخول", use_container_width=True)
    if ok:
        success, message, user = auth.authenticate(email, password)
        if success and user:
            st.session_state["_dz_client_token"] = auth.create_session(int(user["id"]))
            st.session_state[SESSION_KEY] = user
            st.success(f"مرحباً {user.get('full_name') or user.get('email')}")
            st.rerun()
        else:
            st.error(message or "تعذّر تسجيل الدخول.")


def _register_tab(auth) -> None:
    st.markdown("#### حساب جديد")
    with st.form("dz_client_register"):
        full_name = st.text_input("الاسم الكامل", key="dz_reg_name")
        email = st.text_input("البريد الإلكتروني", key="dz_reg_email")
        phone = st.text_input("الهاتف (اختياري)", key="dz_reg_phone")
        password = st.text_input("كلمة المرور", type="password", key="dz_reg_pass")
        confirm = st.text_input("تأكيد كلمة المرور", type="password", key="dz_reg_pass2")
        role_labels = {
            "زبون / صاحب طلب": "client",
            "مخترع": "inventor",
            "شريك صناعي": "partner",
            "ممول / مستثمر": "investor",
        }
        role_label = st.selectbox("نوع الحساب", list(role_labels), key="dz_reg_role")
        ok = st.form_submit_button("إنشاء الحساب", use_container_width=True)
    if ok:
        if password != confirm:
            st.error("كلمتا المرور غير متطابقتين.")
            return
        success, message, user = auth.create_user(
            email, password, full_name, phone, role_labels[role_label]
        )
        if success and user:
            st.session_state["_dz_client_token"] = auth.create_session(int(user["id"]))
            st.session_state[SESSION_KEY] = user
            st.success("تم إنشاء الحساب — أنت الآن مسجّل الدخول.")
            st.rerun()
        else:
            st.error(message or "تعذّر إنشاء الحساب.")


def render_client_gate(vault_dir) -> None:
    """يعرض بوابة الزبون. يتطلب حساباً — أو يوضّح صراحةً لماذا لا يتطلب."""
    auth = _auth_module()
    user = _current_user(auth)

    if user is None and auth is not None:
        st.markdown(
            """
<div style="text-align:center; padding:8px 0 16px 0;">
  <h2 style="margin:0 0 6px 0;">👤 بوابة الزبون</h2>
  <p style="color:#94A3B8; margin:0;">سجّل حسابك لمتابعة طلباتك وعروض الأسعار في مكان واحد.</p>
</div>
            """,
            unsafe_allow_html=True,
        )
        tab_login, tab_register, tab_guest = st.tabs(
            ["🔑 تسجيل الدخول", "🆕 حساب جديد", "👋 متابعة كزائر"]
        )
        with tab_login:
            _login_tab(auth)
        with tab_register:
            _register_tab(auth)
        with tab_guest:
            st.caption(
                "الزائر يستطيع رفع طلب وتتبّعه برقم الطلب والهاتف، لكنه لا يرى سجل طلباته السابقة."
            )
            if st.button("متابعة كزائر ←", key="dz_guest_go", use_container_width=True):
                st.session_state[SESSION_KEY] = None
                st.session_state["_dz_client_guest"] = True
                st.rerun()
        if not st.session_state.get("_dz_client_guest"):
            return
    elif auth is None:
        st.warning(
            "وحدة الحسابات غير متاحة في هذه النسخة — تعمل البوابة بوضع الزائر.",
            icon="ℹ️",
        )

    if user:
        col_a, col_b = st.columns([3, 1])
        with col_a:
            st.success(
                f"مسجّل الدخول: **{user.get('full_name') or user.get('email')}** · "
                f"{auth.role_label(user.get('role', 'client')) if auth else ''}",
                icon="✅",
            )
        with col_b:
            if st.button("🚪 خروج", key="dz_client_logout", use_container_width=True):
                try:
                    auth.revoke_session(st.session_state.get("_dz_client_token", ""))
                except Exception:
                    pass
                for key in ("_dz_client_token", SESSION_KEY, "_dz_client_guest"):
                    st.session_state.pop(key, None)
                st.rerun()

    from ui_client_view import render_client_portal

    render_client_portal(vault_dir)
