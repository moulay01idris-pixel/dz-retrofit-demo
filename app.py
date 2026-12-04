# -*- coding: utf-8 -*-
"""
DZ-RetroFit — نسخة العرض العامة على Hugging Face Spaces.
نقطة الدخول: app.py (الاسم المطلوب من Streamlit Spaces).

قاعدتان لا تُكسران:
  1) الزائر يرى الأقسام الـ12 المسموحة فقط، ولا تظهر له أي أداة تحكم.
  2) وضع المطور مشروط بـ Space Secret باسم ADMIN_PASS؛ إن غاب ⇒ لا مسار أدمن أصلاً.
لا توجد كلمة مرور داخل هذا الملف أو أي ملف آخر في هذا المجلد.
"""
from __future__ import annotations

import hmac
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import streamlit as st

st.set_page_config(
    page_title="DZ-RetroFit | نسخة العرض — حاضنة أعمال جامعة الجلفة",
    page_icon="⚙️",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _bridge_streamlit_secrets() -> int:
    """Streamlit Cloud يضع الأسرار في st.secrets ولا يحوّلها إلى متغيرات بيئة.

    كل وحدات المشروع (llm_hub_dz · image_engines_dz · modules_3d_engine_dz …)
    تقرأ بـ os.getenv ⇒ بدون هذا الجسر لا يرى التطبيق المنشور أي مفتاح.
    يعيد عدد المفاتيح التي مُرّرت (للإحصاء فقط، ولا يطبع أي قيمة).
    """
    try:
        items = dict(st.secrets)
    except Exception:
        return 0
    passed = 0
    for key, value in items.items():
        if isinstance(value, str) and value.strip() and not os.environ.get(key):
            os.environ[key] = value.strip()
            passed += 1
    return passed


_BRIDGED_KEYS = _bridge_streamlit_secrets()

# الشريط الجانبي على اليمين في الواجهة العربية (Streamlit يضعه يساراً افتراضياً)
st.markdown(
    """
    <style>
      section[data-testid="stSidebar"] { order: 2 !important; direction: rtl !important; }
      section[data-testid="stSidebar"] + div { order: 1 !important; }

      /* اتجاه عربي للمتن كله — كان dir=ltr فيُقلب ترتيب العناصر والأرقام.
         لا نضع rtl على stAppViewContainer لأنه يحمل الشريط الجانبي فيقلبه لليسار. */
      [data-testid="stMain"],
      [data-testid="stMainBlockContainer"] { direction: rtl !important; }
      [data-testid="stMainBlockContainer"] p,
      [data-testid="stMainBlockContainer"] li,
      [data-testid="stMainBlockContainer"] h1,
      [data-testid="stMainBlockContainer"] h2,
      [data-testid="stMainBlockContainer"] h3,
      [data-testid="stMainBlockContainer"] h4,
      [data-testid="stMainBlockContainer"] label { text-align: right !important; }
      /* الكود والأرقام الإنجليزية تبقى LTR كما هي */
      [data-testid="stMainBlockContainer"] code,
      [data-testid="stMainBlockContainer"] pre { direction: ltr !important; text-align: left !important; }

      /* تسميات الحقول في المتن كانت سوداء على خلفية داكنة ⇒ غير مقروءة في كل الأقسام */
      [data-testid="stMainBlockContainer"] label,
      [data-testid="stMainBlockContainer"] label p,
      [data-testid="stMainBlockContainer"] [data-testid="stWidgetLabel"],
      [data-testid="stMainBlockContainer"] [data-testid="stWidgetLabel"] p,
      [data-testid="stMainBlockContainer"] .stRadio label p,
      [data-testid="stMainBlockContainer"] .stCheckbox label p,
      [data-testid="stMainBlockContainer"] .stToggle label p { color: #E8EDF5 !important; }

      /* نصوص الشريط الجانبي كانت سوداء على خلفية داكنة ⇒ غير مقروءة */
      section[data-testid="stSidebar"] label,
      section[data-testid="stSidebar"] label p,
      section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
      section[data-testid="stSidebar"] .stRadio p { color: #E8EDF5 !important; }
      section[data-testid="stSidebar"] label p { font-size: 0.95rem !important; }
      section[data-testid="stSidebar"] [data-testid="stCaptionContainer"],
      section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p { color: #A8B3C4 !important; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ── بيانات مؤقتة داخل الـSpace: لا مسار Desktop، لا ملفات حقيقية ──
DATA_DIR = BASE_DIR / ".data"
try:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
except Exception:
    DATA_DIR = Path(os.path.expanduser("~")) / ".dz_demo_data"
    DATA_DIR.mkdir(parents=True, exist_ok=True)

os.environ.setdefault("DZ_BILLING_DB", str(DATA_DIR / "dz_billing.db"))
os.environ.setdefault("DZ_CONSULTANCY_DB", str(DATA_DIR / "dz_consultancy.db"))
os.environ.setdefault("DZ_AUTH_DB", str(DATA_DIR / "dz_auth.db"))

try:
    import database_dz_v3 as _db

    _db.DB_PATH = str(DATA_DIR / "dz_retrofit.db")
    _db.init_db()
except Exception:
    pass  # الأقسام تعرض حالة فارغة بدل أن تنهار عند أول زيارة

try:
    import ui_investors_hub as _invhub

    _invhub.DB_PATH = str(DATA_DIR / "investors.db")
except Exception:
    pass

try:
    import billing_dz as _billing

    _billing.init_billing_db()
except Exception:
    pass

try:
    import dz_consultancy_dz as _consult

    _consult.init_db()
except Exception:
    pass

try:
    import style_dz_v3 as _theme

    _theme.inject_premium_sovereign_theme()
except Exception:
    pass

# ── بوابة المطور (fail closed) ────────────────────────────────
try:
    _SECRET_FROM_STREAMLIT = str(st.secrets.get("ADMIN_PASS", "") or "")
except Exception:
    _SECRET_FROM_STREAMLIT = ""
_ADMIN_SECRET = (os.environ.get("ADMIN_PASS", "") or _SECRET_FROM_STREAMLIT).strip()

if "_demo_admin" not in st.session_state:
    st.session_state["_demo_admin"] = False

def _admin_entry_visible() -> bool:
    """بوابة المطور مخفية عن الزوار: لا تظهر إلا على رابط خاص ينتهي بـ ?m=1."""
    try:
        value = st.query_params.get("m", "")
        if isinstance(value, list):
            value = value[0] if value else ""
        if str(value).strip() == "1":
            return True
    except Exception:
        pass
    try:
        return str(st.experimental_get_query_params().get("m", [""])[0]).strip() == "1"
    except Exception:
        return False


if not _ADMIN_SECRET:
    # لا يوجد سر ⇒ لا يوجد مسار أدمن حتى لو حاول الزائر التلاعب بالجلسة
    st.session_state["_demo_admin"] = False
elif _admin_entry_visible():
    with st.sidebar.expander("🔐 دخول المطور", expanded=bool(st.session_state["_demo_admin"])):
        if st.session_state["_demo_admin"]:
            st.caption("أنت في وضع المطور لهذه الجلسة.")
            if st.button("🚪 خروج من وضع المطور", key="dz_admin_logout"):
                st.session_state["_demo_admin"] = False
                st.rerun()
        else:
            _pw = st.text_input("كلمة المرور", type="password", key="dz_admin_pw")
            if st.button("دخول", key="dz_admin_login"):
                if _pw and hmac.compare_digest(_pw.encode("utf-8"), _ADMIN_SECRET.encode("utf-8")):
                    st.session_state["_demo_admin"] = True
                    st.rerun()
                else:
                    st.error("كلمة المرور غير صحيحة.")

IS_ADMIN = bool(st.session_state.get("_demo_admin") and _ADMIN_SECRET)

# الشريط قد يكون مُمرَّراً للأسفل بعد الدخول؛ نُظهر الحالة في متن الصفحة أيضاً
if IS_ADMIN:
    st.success("أنت في وضع المطور لهذه الجلسة. الأقسام الإدارية متاحة الآن.", icon="🔓")

# ── قائمة الأقسام ─────────────────────────────────────────────
LANDING = "🏠 الصفحة الرئيسية"
PUBLIC_PAGES = [
    "🎨 DZ-Image Studio",
    "🎨 3D Telepathy",
    "👤 بوابة الزبون",
    "🛒 DZ-Marketplace",
    "🤖 مركز الذكاء الاصطناعي",
    "💡 منصة المخترعين",
    "🤝 قسم الشركاء والممولين",
    "💬 المنتدى العام للمنصة",
    "🧑‍💼 مركز الاستشارات والخبراء",
    "📊 دراسات المشاريع الكبرى",
    "📐 تحويل صورة → AutoCAD",
    "📐 CAD Viewer",
]
ADMIN_PAGES = [
    "🔒 لوحة التحكم السيادية",
    "⚖️ الوثائق القانونية",
    "💳 الاشتراك والفوترة",
    "🔧 AI Self-Modification",
    "🚨 إشعارات الإزالة والحوادث",
]
NAV = [LANDING] + PUBLIC_PAGES + (ADMIN_PAGES if IS_ADMIN else [])

if st.session_state.get("nav") not in NAV:
    st.session_state["nav"] = NAV[0]

st.sidebar.markdown(
    """
<div style="text-align:center; padding:14px 0;">
  <div style="font-size:3.4rem;">⚙️</div>
  <h2 style="color:#FFD700; margin:6px 0; font-size:1.7rem; font-weight:900;">DZ-RetroFit</h2>
  <p style="color:#FFFFFF; font-size:0.95rem;">نسخة العرض العامة · حاضنة أعمال جامعة الجلفة</p>
</div>
""",
    unsafe_allow_html=True,
)
st.sidebar.markdown("---")
st.sidebar.caption("ℹ️ بيانات هذه النسخة تجريبية ومؤقتة، وتُصفَّر عند إعادة تشغيل الـSpace.")
choice = st.sidebar.radio("🧭 اختر القسم:", NAV, key="nav")

# ── ترويسة (تُخفى في الصفحة الرئيسية لأن لها بطلها الخاص) ─────
if choice != LANDING:
    st.markdown(
        """
<div style="text-align:center; padding:18px 0 22px 0;">
  <h1 style="font-size:3rem; margin-bottom:8px; background:linear-gradient(90deg,#3B82F6 0%,#8B5CF6 50%,#EC4899 100%); -webkit-background-clip:text; -webkit-text-fill-color:transparent;">DZ-RETROFIT</h1>
  <p style="color:#9CA3AF; font-size:1.05rem;">
    المنصة الصناعية الذكية للمخترعين والصناعيين | حاضنة أعمال جامعة الجلفة — القرار 1275
  </p>
</div>
    """,
        unsafe_allow_html=True,
    )

DEMO_USER = {
    "id": 1,
    "username": "زائر",
    "role": "admin" if IS_ADMIN else "user",
    "is_active": True,
}
CATS = [
    "كل الفئات السيادية",
    "ديكورات ومواد إنشائية حديثة",
    "قوالب وعتاد صناعي ميكانيكي",
    "قطع غيار وعتاد منزلي وهياكل",
]


def _render(label: str, fn, *args) -> None:
    """عرض آمن: أي فشل في قسم لا يُسقط بقية الصفحة."""
    try:
        fn(*args)
    except Exception as exc:  # noqa: BLE001
        st.error(f"تعذّر عرض قسم «{label}»: {type(exc).__name__}: {exc}")
        st.caption(
            "هذه نسخة عرض عامة: بعض الأقسام تحتاج خدمات خارجية أو بيانات محلية غير مفعّلة هنا."
        )


# ── التوجيه ──────────────────────────────────────────────────
if choice == LANDING:
    from ui_landing import render_landing

    _render(choice, render_landing, PUBLIC_PAGES)
elif choice == "🎨 DZ-Image Studio":
    from ui_image_studio import render_image_studio

    _render(choice, render_image_studio, DATA_DIR)
elif choice == "🎨 3D Telepathy":
    from ui_3d_telepathy import render_3d_telepathy

    _render(choice, render_3d_telepathy, DATA_DIR)
elif choice == "👤 بوابة الزبون":
    from ui_client_auth import render_client_gate

    _render(choice, render_client_gate, DATA_DIR)
elif choice == "🛒 DZ-Marketplace":
    from ui_marketplace import render_marketplace

    _render(choice, render_marketplace, DATA_DIR, CATS)
elif choice == "🤖 مركز الذكاء الاصطناعي":
    from ui_ai_chat import render_ai_chat

    _render(choice, render_ai_chat)
elif choice == "💡 منصة المخترعين":
    from ui_inventors import render_inventors

    _render(choice, render_inventors)
elif choice == "🤝 قسم الشركاء والممولين":
    from ui_investors_hub import render_investors_hub

    _render(choice, render_investors_hub)
elif choice == "💬 المنتدى العام للمنصة":
    from ui_community_forum import render_community_forum

    _render(choice, render_community_forum)
elif choice == "🧑‍💼 مركز الاستشارات والخبراء":
    from ui_consultants_dz import render_consultants

    _render(choice, render_consultants, DEMO_USER)
elif choice == "📊 دراسات المشاريع الكبرى":
    from ui_major_studies_dz import render_major_studies

    _render(choice, render_major_studies, DEMO_USER)
elif choice == "📐 تحويل صورة → AutoCAD":
    from ui_cad_converter import render_cad_converter

    _render(choice, render_cad_converter, DATA_DIR)
elif choice == "📐 CAD Viewer":
    from ui_cad_viewer import render_cad_viewer

    _render(choice, render_cad_viewer, DATA_DIR)
elif choice == "🔒 لوحة التحكم السيادية" and IS_ADMIN:
    import modules_dz_v3 as _dz

    from ui_admin_dashboard import render_admin_dashboard

    _render(choice, render_admin_dashboard, DATA_DIR, CATS, _dz)
elif choice == "⚖️ الوثائق القانونية" and IS_ADMIN:
    from ui_legal_pages import render_legal_hub

    _render(choice, render_legal_hub, DEMO_USER)
elif choice == "💳 الاشتراك والفوترة" and IS_ADMIN:
    from ui_billing import render_billing

    _render(choice, render_billing, DEMO_USER)
elif choice == "🔧 AI Self-Modification" and IS_ADMIN:
    from ui_ai_self_mod import render_ai_self_mod

    _render(choice, render_ai_self_mod, DATA_DIR)
elif choice == "🚨 إشعارات الإزالة والحوادث" and IS_ADMIN:
    from ui_legal_ops_dz import render_legal_ops

    _render(choice, render_legal_ops, DEMO_USER)

st.markdown("---")
st.markdown(
    """
<div style="text-align:center; padding:14px 0; color:#8B949E; font-size:0.8rem;">
  <p>⚙️ DZ-RetroFit — نسخة عرض عامة | حاضنة أعمال جامعة الجلفة — القرار 1275</p>
  <p>المهندس كرامي | إبراهيم بنعوم | الدكتور بشار محمد</p>
  <p style="margin-top:8px; color:#D29922;">
    ⚖️ منصة تقنية — ليست مكتب محاماة ولا جهة رسمية، ولا يوجد أي ربط أو اعتماد من INAPI.
    كل التقارير الآلية استرشادية وتحتاج مراجعة محامٍ معتمد.
  </p>
</div>
""",
    unsafe_allow_html=True,
)
