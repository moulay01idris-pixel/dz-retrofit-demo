# DZ-RetroFit v25.16 — ui_auth.py — A1: واجهة المصادقة (تسجيل / دخول / خروج / حماية الأدوار)
# تُستدعى من app_main.py بعد set_page_config وبعد حقن الثيم.
#
# الاستعمال في app_main.py:
#     import ui_auth
#     USER = ui_auth.require_auth()          # يعرض شاشة الدخول ويتوقّف إن لم يكن مسجّلاً
#     ui_auth.render_sidebar_user(USER)      # بطاقة المستخدم + زر الخروج في الشريط الجانبي
#     ui_auth.require_roles(USER, "admin")   # حماية تبويب إداري

from __future__ import annotations

from typing import Any, Dict, Optional

import streamlit as st

import auth_dz

_TOKEN_KEY = "_dz_auth_token"
_USER_KEY = "_dz_auth_user"
_QP_KEY = "s"  # مفتاح رمز الجلسة في رابط الصفحة عند تفعيل «تذكّرني»

try:  # نسخة الشروط السارية — تُعرض في مربّع الموافقة
    from legal_content_dz import TERMS_VERSION as _TERMS_VERSION
except Exception:  # pragma: no cover
    _TERMS_VERSION = "2026-10-23"

PRIMARY = "#FFD700"
MUTED = "#8B949E"
ERROR = "#F85149"
OK = "#3FB950"


# ─────────────────────────── أدوات جلسة ───────────────────────────

def _qp_get() -> Optional[str]:
    try:
        if hasattr(st, "query_params"):
            value = st.query_params.get(_QP_KEY)
            return value if isinstance(value, str) else None
        params = st.experimental_get_query_params()
        values = params.get(_QP_KEY)
        return values[0] if values else None
    except Exception:
        return None


def _qp_set(token: str) -> None:
    try:
        if hasattr(st, "query_params"):
            st.query_params[_QP_KEY] = token
            return
        params = st.experimental_get_query_params()
        params[_QP_KEY] = [token]
        st.experimental_set_query_params(**params)
    except Exception:
        pass  # بيئة قديمة أو قيد — الجلسة تُحفظ في session_state على الأقل


def _qp_clear() -> None:
    try:
        if hasattr(st, "query_params") and _QP_KEY in st.query_params:
            del st.query_params[_QP_KEY]
            return
        params = st.experimental_get_query_params()
        if _QP_KEY in params:
            params.pop(_QP_KEY, None)
            st.experimental_set_query_params(**params)
    except Exception:
        pass


def _store_session(token: str, user: Dict[str, Any], remember: bool = False) -> None:
    st.session_state[_TOKEN_KEY] = token
    st.session_state[_USER_KEY] = user
    if remember:
        _qp_set(token)


def _clear_session() -> None:
    for key in (_TOKEN_KEY, _USER_KEY):
        st.session_state.pop(key, None)
    _qp_clear()


def current_user() -> Optional[Dict[str, Any]]:
    """المستخدم الحالي أو None — يتحقّق من الرمز في كل إعادة تشغيل."""
    cached = st.session_state.get(_USER_KEY)
    token = st.session_state.get(_TOKEN_KEY)

    if not token:
        token = _qp_get()
        if token:
            st.session_state[_TOKEN_KEY] = token

    if token:
        user = auth_dz.get_user_by_token(token)
        if user:
            st.session_state[_USER_KEY] = user
            return user
        # رمز مُنتهٍ أو مُبطَل — تنظيف هادئ
        _clear_session()
        return None

    return cached if cached and user_is_valid(cached) else None


def user_is_valid(user: Dict[str, Any]) -> bool:
    fresh = auth_dz.get_user(int(user.get("id", 0) or 0))
    return bool(fresh and fresh.get("is_active"))


def has_permission(user: Optional[Dict[str, Any]], permission: str) -> bool:
    return auth_dz.has_permission(user, permission)


def logout() -> None:
    token = st.session_state.get(_TOKEN_KEY)
    if token:
        auth_dz.revoke_session(token)
    _clear_session()
    st.rerun()


# ─────────────────────────── الواجهة ───────────────────────────

def _brand_header() -> None:
    st.markdown(
        f"""
        <div style="text-align:center; padding:28px 0 10px 0;">
            <div style="font-size:3.2rem; line-height:1;">⚙️</div>
            <h1 style="font-size:2.6rem; margin:10px 0 6px 0; letter-spacing:-1px;
                       background:linear-gradient(90deg,#3B82F6 0%,#8B5CF6 50%,#EC4899 100%);
                       -webkit-background-clip:text; -webkit-text-fill-color:transparent;">DZ-RETROFIT</h1>
            <p style="color:{MUTED}; font-size:1rem; margin:0;">
                المنصة الصناعية الذكية للمخترعين والصناعيين — حاضنة أعمال جامعة الجلفة (قرار 1275)
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_setup_form() -> None:
    st.info("🔐 **أول تشغيل:** لا يوجد أي حساب بعد. أنشئ حساب **المشرف العام** الآن — سيكون لك وحدك.")
    with st.form("dz_setup_admin", clear_on_submit=False):
        full_name = st.text_input("الاسم الكامل *", placeholder="مثال: المهندس كرامي")
        email = st.text_input("البريد الإلكتروني *", placeholder="name@example.com")
        col1, col2 = st.columns(2)
        password = col1.text_input("كلمة المرور *", type="password")
        confirm = col2.text_input("تأكيد كلمة المرور *", type="password")
        st.caption(f"كلمة المرور: {auth_dz.MIN_PASSWORD_LEN} حرفاً على الأقل، تحتوي حرفاً ورقماً.")
        submitted = st.form_submit_button("✅ إنشاء حساب المشرف والدخول", use_container_width=True)

    if not submitted:
        return
    if password != confirm:
        st.error("كلمتا المرور غير متطابقتين.")
        return
    ok, msg, user = auth_dz.first_user_setup(email, password, full_name)
    if not ok or user is None:
        st.error(msg)
        return
    token = auth_dz.create_session(int(user["id"]))
    _store_session(token, user, remember=False)
    st.success(msg)
    st.rerun()


def _render_login_form() -> None:
    with st.form("dz_login", clear_on_submit=False):
        email = st.text_input("البريد الإلكتروني", placeholder="name@example.com")
        password = st.text_input("كلمة المرور", type="password")
        remember = st.checkbox("تذكّرني على هذا الجهاز (7 أيام)", value=False)
        submitted = st.form_submit_button("🔓 تسجيل الدخول", use_container_width=True)

    if submitted:
        ok, msg, user = auth_dz.authenticate(email, password)
        if not ok or user is None:
            st.error(msg)
            return
        token = auth_dz.create_session(int(user["id"]))
        _store_session(token, user, remember=remember)
        st.rerun()


def _render_register_form() -> None:
    with st.form("dz_register", clear_on_submit=False):
        full_name = st.text_input("الاسم الكامل *", placeholder="مثال: أحمد بن علي")
        email = st.text_input("البريد الإلكتروني *", placeholder="name@example.com")
        phone = st.text_input("الهاتف (اختياري)", placeholder="0X XX XX XX XX")
        role = st.selectbox(
            "نوع الحساب *",
            options=list(auth_dz.PUBLIC_ROLES),
            format_func=lambda r: auth_dz.role_label(r),
        )
        col1, col2 = st.columns(2)
        password = col1.text_input("كلمة المرور *", type="password")
        confirm = col2.text_input("تأكيد كلمة المرور *", type="password")
        agree = st.checkbox(
            f"أوافق على شروط الاستخدام وشروط البيع وسياسة الخصوصية (نسخة {_TERMS_VERSION})",
            value=False,
        )
        submitted = st.form_submit_button("📝 إنشاء الحساب", use_container_width=True)

    if not submitted:
        return
    if not agree:
        st.error("يجب الموافقة على شروط الاستخدام وسياسة الخصوصية.")
        return
    if password != confirm:
        st.error("كلمتا المرور غير متطابقتين.")
        return
    ok, msg, user = auth_dz.create_user(email, password, full_name, phone, role)
    if not ok or user is None:
        st.error(msg)
        return
    # P0: تسجيل قبول الشروط بالنسخة والتاريخ (قاعدة مستقلة — لا تلمس جدول users)
    try:
        import terms_acceptance_dz as _terms
        _terms.record_acceptance(int(user["id"]), source="register")
    except Exception:
        pass
    token = auth_dz.create_session(int(user["id"]))
    _store_session(token, user, remember=False)
    st.success(f"{msg} مرحباً {user['full_name']} 👋")
    st.rerun()


def _render_login_screen() -> None:
    _brand_header()
    auth_dz.purge_expired_sessions()

    if auth_dz.count_users() == 0:
        _render_setup_form()
        return

    left, mid, right = st.columns([1, 1.4, 1])
    with mid:
        tab_login, tab_register, tab_legal = st.tabs(
            ["🔓 تسجيل الدخول", "📝 حساب جديد", "⚖️ الشروط والخصوصية"]
        )
        with tab_login:
            _render_login_form()
        with tab_register:
            _render_register_form()
        with tab_legal:
            try:
                from ui_legal_pages import render_legal_hub
                render_legal_hub(None, show_intro=False)
            except Exception as exc:
                st.error(f"تعذّر عرض الوثائق القانونية: {type(exc).__name__}")

    st.markdown(
        f"""
        <div style="text-align:center; color:{MUTED}; font-size:0.82rem; padding:18px 0 4px 0;">
            🛡️ كلمات المرور تُخزَّن مُشفَّرة (PBKDF2-SHA256) — لا تُحفظ كنصّ صريح.
            الحساب يُقفل مؤقتاً بعد {auth_dz.MAX_FAILED_ATTEMPTS} محاولات فاشلة.
        </div>
        """,
        unsafe_allow_html=True,
    )


def require_auth() -> Dict[str, Any]:
    """يعيد المستخدم الحالي، أو يعرض شاشة الدخول ويوقف التنفيذ."""
    user = current_user()
    if user:
        return user
    _render_login_screen()
    st.stop()
    raise RuntimeError("unreachable")  # تنبيه للمدقّق: st.stop لا يعيد قيمة


def require_roles(user: Optional[Dict[str, Any]], *roles: str) -> Dict[str, Any]:
    """حماية تبويب: يوقف التنفيذ إن لم يكن دور المستخدم ضمن الأدوار المسموحة."""
    if user and auth_dz.has_role(user, *roles):
        return user
    st.error("⛔ لا تملك صلاحية الوصول إلى هذا القسم.")
    st.caption("إن كنت تعتقد أنه خطأ، تواصل مع مشرف المنصة لترقية دور حسابك.")
    st.stop()
    raise RuntimeError("unreachable")


def render_sidebar_user(user: Dict[str, Any]) -> None:
    """بطاقة المستخدم + زر الخروج في الشريط الجانبي."""
    role = auth_dz.role_label(user.get("role", ""))
    name = user.get("full_name") or user.get("email", "")
    initial = (name or "?").strip()[:1]
    email = user.get("email", "")

    st.sidebar.markdown(
        f"""
        <div style="display:flex; align-items:center; gap:10px; padding:10px 12px; margin:6px 0 10px 0;
                    background:rgba(255,215,0,0.08); border:1px solid rgba(255,215,0,0.35); border-radius:12px;">
            <div style="width:38px; height:38px; border-radius:50%; flex:0 0 38px;
                        background:linear-gradient(135deg,#FFD700,#D4A017); color:#0B1026;
                        font-weight:900; font-size:1.1rem; display:flex; align-items:center;
                        justify-content:center;">{initial}</div>
            <div style="min-width:0;">
                <div style="color:#F8FAFC; font-weight:800; font-size:0.95rem; white-space:nowrap;
                            overflow:hidden; text-overflow:ellipsis;">{name}</div>
                <div style="color:{PRIMARY}; font-size:0.78rem; font-weight:700;">{role}</div>
                <div style="color:{MUTED}; font-size:0.7rem; white-space:nowrap; overflow:hidden;
                            text-overflow:ellipsis;">{email}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.sidebar.button("🚪 تسجيل الخروج", key="_dz_logout_btn", use_container_width=True):
        logout()


def render_account_panel(user: Dict[str, Any]) -> None:
    """لوحة «حسابي»: بيانات الحساب + تغيير كلمة المرور. صالحة لتبويب مستقل لاحقاً."""
    st.markdown(f"### 👤 حسابي — {auth_dz.role_label(user.get('role', ''))}")
    col1, col2 = st.columns(2)
    col1.text_input("الاسم", value=user.get("full_name", ""), disabled=True)
    col1.text_input("البريد", value=user.get("email", ""), disabled=True)
    col2.text_input("الهاتف", value=user.get("phone") or "—", disabled=True)
    col2.text_input("تاريخ الإنشاء", value=(user.get("created_at") or "")[:16], disabled=True)

    st.markdown("---")
    st.markdown("#### 🔑 تغيير كلمة المرور")
    with st.form("dz_change_pwd"):
        old = st.text_input("كلمة المرور الحالية", type="password")
        new1 = st.text_input("كلمة المرور الجديدة", type="password")
        new2 = st.text_input("تأكيد الجديدة", type="password")
        ok_btn = st.form_submit_button("تغيير كلمة المرور")
    if ok_btn:
        if new1 != new2:
            st.error("كلمتا المرور غير متطابقتين.")
        else:
            ok, msg = auth_dz.change_password(int(user["id"]), old, new1)
            if ok:
                _clear_session()
                st.success(msg)
                st.rerun()
            else:
                st.error(msg)
