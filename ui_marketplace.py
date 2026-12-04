# ui_marketplace.py — DZ-RetroFit v25.68 — Marketplace Module
# v25.68: مطابقة أعمق لـFacebook Marketplace — أزرار 36px باستدارة 6px وضغط scale(0.98)،
#         حلقة تركيز زرقاء، حركة على سلّم موحّد (100/150/200/300ms)، ظهور خفيف للبطاقات،
#         شريط تنقل جانبي أبيض بنقطة زرقاء، عناوين بلون صلب، واحترام prefers-reduced-motion.
# v25.67: واجهة DZ-Marketplace بثيم مستوحى من ألوان Facebook Marketplace
#         (خلفية رمادية فاتحة #F0F2F5 · بطاقات بيضاء · أزرق #1877F2 · نص #050505)
#         محصور داخل قسم السوق فقط — بقية المنصة تبقى على الثيم الداكن.
# السابق: زر الحجز يحفظ الحجز فعلاً + ينقص المخزون + يرسل إشعاراً + عرض الصورة والسعر بشكل سليم
import os
import re
import html
import streamlit as st
from database_dz_v3 import get_products, reserve_product
from modules_dz_v3 import generate_marketplace_ad
import notifications_dz as notif

# ── ألوان Facebook Marketplace (مرجع الألوان الرسمي للواجهة الفاتحة) ──
FB_PAGE = "#F0F2F5"      # خلفية الصفحة
FB_SURFACE = "#FFFFFF"   # البطاقات والأشرطة
FB_BLUE = "#1877F2"      # الأزرق الأساسي
FB_BLUE_DARK = "#166FE5"  # الأزرق عند المرور
FB_TEXT = "#050505"      # النص الأساسي
FB_MUTED = "#65676B"     # النص الثانوي
FB_BORDER = "#D8DADF"    # حدود البطاقات
FB_DIVIDER = "#CED0D4"   # الفواصل
FB_CHIP = "#E4E6EB"      # خلفية الشارات
FB_GREEN = "#00A400"     # متوفّر
FB_RED = "#FA383E"       # نفدت


def _inject_market_theme():
    """ثيم السوق: يُحقن مرة واحدة عند فتح قسم DZ-Marketplace فقط.

    النطاق: كل قواعد Streamlit محصورة تحت `.st-key-dz_fb_market`
    (الحاوية المفتاحية في render_marketplace)، وبطاقات `.fb-card` تُنسَّق
    بأنماطها الخاصة كي تعمل أيضاً داخل كتالوج لوحة التحكم.
    """
    st.markdown("""
    <style>
    /* ═════════ DZ-Marketplace — ألوان مستوحاة من Facebook Marketplace ═════════ */

    /* ═══ 1) هيكل الصفحة كاملاً (لا يُحقن إلا وصفحة السوق مفتوحة) ═══
       هذا الـ<style> يُدرج من render_marketplace فقط ⇒ عند الانتقال إلى قسم آخر
       يزول العنصر وتزول معه هذه القواعد، فتبقى بقية الأقسام على الثيم الداكن. */
    html, body, .stApp {
        background: #F0F2F5 !important;
        background-image: none !important;
        color: #050505 !important;
    }
    [data-testid="stAppViewContainer"],
    [data-testid="stMain"],
    [data-testid="stMainBlockContainer"] {
        background: #F0F2F5 !important;
        color: #050505 !important;
    }
    /* الشريط العلوي: أبيض بحدّ رمادي كرأس فيسبوك */
    [data-testid="stHeader"] {
        background: #FFFFFF !important;
        border-bottom: 1px solid #D8DADF !important;
        backdrop-filter: none !important;
    }
    [data-testid="stToolbar"] { background: transparent !important; }
    [data-testid="stHeader"] button, [data-testid="stHeader"] svg { color: #050505 !important; fill: #050505 !important; }

    /* الشريط الجانبي: أبيض بنص داكن */
    [data-testid="stSidebar"] {
        background: #FFFFFF !important;
        background-image: none !important;
        border-left: 1px solid #D8DADF !important;
        border-right: 1px solid #D8DADF !important;
        box-shadow: 1px 0 2px rgba(0, 0, 0, 0.06) !important;
        backdrop-filter: none !important;
    }
    [data-testid="stSidebar"] h1,
    [data-testid="stSidebar"] h3,
    [data-testid="stSidebar"] h4,
    [data-testid="stSidebar"] p,
    [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] label p,
    [data-testid="stSidebar"] span {
        color: #050505 !important;
        -webkit-text-fill-color: #050505 !important;
    }
    [data-testid="stSidebar"] h2,
    [data-testid="stSidebar"] h2 span {
        color: #1877F2 !important;
        -webkit-text-fill-color: #1877F2 !important;
        border: none !important;
        padding: 0 !important;
    }
    [data-testid="stSidebar"] [data-testid="stCaptionContainer"] p,
    [data-testid="stSidebar"] small {
        color: #65676B !important; -webkit-text-fill-color: #65676B !important;
    }
    [data-testid="stSidebar"] hr { border-top: 1px solid #D8DADF !important; }
    /* الثيم العام يضع صندوقاً رمادياً داكنًا على كل صف تنقّل (.stRadio [role="radiogroup"] > div)
       ⇒ يُلغى كاملاً هنا، ويبقى التلوين على الـlabel وحدها كما في فيسبوك */
    [data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] > div {
        background: transparent !important;
        background-image: none !important;
        border-color: transparent !important;
        border-radius: 0 !important;
        padding: 0 !important;
        margin: 2px 0 !important;
        box-shadow: none !important;
    }
    [data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] > div:hover {
        background: transparent !important;
        border-color: transparent !important;
    }
    [data-testid="stSidebar"] [data-testid="stRadio"] label:hover { background: #F0F2F5 !important; border-radius: 8px !important; }
    [data-testid="stSidebar"] [data-testid="stRadio"] [aria-checked="true"] ~ div p,
    [data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) p {
        color: #1877F2 !important; -webkit-text-fill-color: #1877F2 !important; font-weight: 700 !important;
    }

    /* نصوص المتن خارج البطاقات (هيرو المنصة + التذييل) */
    [data-testid="stMain"] [data-testid="stMarkdownContainer"] p,
    [data-testid="stMain"] [data-testid="stMarkdownContainer"] li,
    [data-testid="stMain"] [data-testid="stMarkdownContainer"] strong,
    [data-testid="stMain"] [data-testid="stMarkdownContainer"] em,
    [data-testid="stMain"] [data-testid="stCaptionContainer"] p,
    [data-testid="stMain"] [data-testid="stWidgetLabel"] p,
    [data-testid="stMain"] [data-testid="stMarkdownContainer"] span {
        color: #050505 !important;
    }
    [data-testid="stMain"] [data-testid="stCaptionContainer"] p { color: #65676B !important; }
    [data-testid="stMain"] hr { border-top: 1px solid #CED0D4 !important; }

    /* حاوية السوق لم تعد «مربعاً»: المحتوى يجري على الصفحة الفاتحة */
    .st-key-dz_fb_market {
        background: transparent !important;
        border: none !important;
        border-radius: 0 !important;
        padding: 0 !important;
        box-shadow: none !important;
    }
    .st-key-dz_fb_market hr {
        border: none !important;
        border-top: 1px solid #CED0D4 !important;
        margin: 14px 0 !important;
    }

    /* الشريط العلوي */
    .st-key-dz_fb_market .fb-topbar {
        display: flex; align-items: center; gap: 12px;
        background: #FFFFFF; border: 1px solid #D8DADF; border-radius: 12px;
        padding: 14px 16px; box-shadow: 0 1px 2px rgba(0, 0, 0, 0.06);
        margin: 2px 0 4px 0;
    }
    .st-key-dz_fb_market .fb-topbar-logo {
        flex: 0 0 46px; width: 46px; height: 46px; border-radius: 50%;
        background: #1877F2; display: flex; align-items: center;
        justify-content: center; font-size: 1.45rem; line-height: 1;
    }
    .st-key-dz_fb_market .fb-topbar h2 {
        color: #050505 !important; background: none !important;
        -webkit-text-fill-color: #050505 !important;
        border: none !important; padding: 0 !important; margin: 0 !important;
        font-size: 1.4rem !important; font-weight: 800 !important;
        text-align: right; letter-spacing: 0 !important;
    }
    .st-key-dz_fb_market .fb-topbar-sub {
        color: #65676B !important; font-size: 0.84rem; margin: 3px 0 0 0;
    }

    /* النصوص الافتراضية داخل السوق (الفقرات والقوائم خارج البطاقات) */
    .st-key-dz_fb_market [data-testid="stWidgetLabel"] p,
    .st-key-dz_fb_market [data-testid="stWidgetLabel"] label {
        color: #050505 !important; font-weight: 600 !important; font-size: 0.9rem !important;
    }

    /* الأزرار: أزرق فيسبوك */
    .st-key-dz_fb_market .stButton > button {
        background: #1877F2 !important; color: #FFFFFF !important;
        border: none !important; border-radius: 8px !important;
        font-weight: 600 !important; font-size: 0.9rem !important;
        padding: 8px 16px !important; box-shadow: none !important;
        transition: background 0.15s ease !important;
    }
    .st-key-dz_fb_market .stButton > button:hover {
        background: #166FE5 !important; color: #FFFFFF !important;
        transform: none !important; filter: none !important;
        box-shadow: 0 2px 8px rgba(24, 119, 242, 0.35) !important;
    }
    .st-key-dz_fb_market .stButton > button p,
    .st-key-dz_fb_market .stButton > button span {
        color: #FFFFFF !important; font-weight: 600 !important;
    }
    .st-key-dz_fb_market .stFormSubmitButton > button {
        background: #1877F2 !important; color: #FFFFFF !important;
        border: none !important; border-radius: 8px !important;
        font-weight: 600 !important; font-size: 0.9rem !important;
        padding: 8px 16px !important; box-shadow: none !important;
    }
    .st-key-dz_fb_market .stFormSubmitButton > button:hover {
        background: #166FE5 !important; transform: none !important;
        filter: none !important;
    }
    .st-key-dz_fb_market .stFormSubmitButton > button p { color: #FFFFFF !important; }

    /* الحقول: بيضاء بحدود رمادية */
    .st-key-dz_fb_market .stTextInput input,
    .st-key-dz_fb_market .stNumberInput input,
    .st-key-dz_fb_market .stTextArea textarea,
    .st-key-dz_fb_market .stDateInput input {
        background: #FFFFFF !important; color: #050505 !important;
        border: 1px solid #CED0D4 !important; border-radius: 8px !important;
        font-size: 0.92rem !important; padding: 9px 12px !important;
        box-shadow: none !important;
    }
    .st-key-dz_fb_market .stTextInput input::placeholder,
    .st-key-dz_fb_market .stTextArea textarea::placeholder { color: #8A8D91 !important; }
    .st-key-dz_fb_market .stTextInput input:focus,
    .st-key-dz_fb_market .stNumberInput input:focus,
    .st-key-dz_fb_market .stTextArea textarea:focus {
        border-color: #1877F2 !important;
        box-shadow: 0 0 0 2px rgba(24, 119, 242, 0.18) !important;
    }
    .st-key-dz_fb_market .stNumberInput button {
        background: #E4E6EB !important; color: #050505 !important;
        border: 1px solid #CED0D4 !important;
    }
    .st-key-dz_fb_market .stSelectbox > div > div,
    .st-key-dz_fb_market [data-baseweb="select"] > div {
        background: #FFFFFF !important; color: #050505 !important;
        border: 1px solid #CED0D4 !important; border-radius: 8px !important;
        font-size: 0.92rem !important;
    }
    .st-key-dz_fb_market [data-baseweb="select"] svg { fill: #050505 !important; }
    /* القائمة المنسدلة تُرسم في نافذة منفصلة خارج الحاوية */
    div[data-baseweb="popover"] ul { background: #FFFFFF !important; }
    div[data-baseweb="popover"] li { color: #050505 !important; background: #FFFFFF !important; }
    div[data-baseweb="popover"] li:hover { background: #F2F2F2 !important; }

    /* البطاقات الإحصائية */
    .st-key-dz_fb_market [data-testid="stMetric"] {
        background: #FFFFFF !important; border: 1px solid #D8DADF !important;
        border-radius: 10px !important; padding: 10px 12px !important;
        box-shadow: 0 1px 2px rgba(0, 0, 0, 0.05) !important;
    }
    .st-key-dz_fb_market [data-testid="stMetricLabel"] p {
        color: #65676B !important; font-size: 0.78rem !important; font-weight: 600 !important;
    }
    .st-key-dz_fb_market [data-testid="stMetricValue"] {
        color: #050505 !important; font-size: 1.2rem !important; font-weight: 700 !important;
    }

    /* الأكورديون */
    .st-key-dz_fb_market [data-testid="stExpander"] {
        background: #FFFFFF !important; border: 1px solid #D8DADF !important;
        border-radius: 10px !important; box-shadow: 0 1px 2px rgba(0, 0, 0, 0.05) !important;
    }
    .st-key-dz_fb_market [data-testid="stExpander"] summary p,
    .st-key-dz_fb_market [data-testid="stExpander"] summary span,
    .st-key-dz_fb_market [data-testid="stExpander"] [data-testid="stMarkdownContainer"] p,
    .st-key-dz_fb_market [data-testid="stExpander"] [data-testid="stMarkdownContainer"] li,
    .st-key-dz_fb_market [data-testid="stExpander"] [data-testid="stMarkdownContainer"] strong {
        color: #050505 !important;
    }
    .st-key-dz_fb_market [data-testid="stExpander"] svg { fill: #050505 !important; }

    /* التنبيهات */
    .st-key-dz_fb_market .stAlert { border-radius: 10px !important; }
    .st-key-dz_fb_market .stAlert p { color: #050505 !important; }
    .st-key-dz_fb_market .stSuccess {
        background: #E7F6E8 !important; border: 1px solid #B7E1BA !important;
    }
    .st-key-dz_fb_market .stInfo {
        background: #E7F3FF !important; border: 1px solid #C7DFFB !important;
    }
    .st-key-dz_fb_market .stWarning {
        background: #FFF4E5 !important; border: 1px solid #F7D9A8 !important;
    }
    .st-key-dz_fb_market .stError {
        background: #FFEBEB !important; border: 1px solid #F5B5B8 !important;
    }

    /* الصور وكتل الكود */
    .st-key-dz_fb_market [data-testid="stImage"] img {
        border-radius: 10px !important; border: 1px solid #D8DADF !important;
        background: #FFFFFF !important;
    }
    .st-key-dz_fb_market pre {
        background: #F0F2F5 !important; border: 1px solid #CED0D4 !important;
        border-radius: 8px !important;
    }
    .st-key-dz_fb_market pre code { color: #050505 !important; }

    /* ═════════ بطاقة المنتج (تعمل أيضاً داخل كتالوج لوحة التحكم) ═════════ */
    .fb-card {
        background: #FFFFFF; border: 1px solid #D8DADF; border-radius: 10px;
        box-shadow: 0 1px 2px rgba(0, 0, 0, 0.08);
        transition: box-shadow 0.18s ease, transform 0.18s ease;
        overflow: hidden; margin-bottom: 8px;
    }
    .fb-card:hover {
        box-shadow: 0 2px 12px rgba(0, 0, 0, 0.16);
        transform: translateY(-2px);
    }
    .fb-card-media {
        height: 96px; display: flex; align-items: center; justify-content: center;
        font-size: 2.6rem; background: linear-gradient(135deg, #E7F3FF 0%, #F0F2F5 100%);
    }
    .fb-card-body { padding: 12px 14px 14px 14px; text-align: right; }
    .fb-card-price {
        color: #050505 !important; font-weight: 700; font-size: 1.15rem;
        margin: 0 0 2px 0; line-height: 1.4;
    }
    .fb-card-price small {
        color: #65676B !important; font-weight: 600; font-size: 0.76rem; margin-inline-start: 4px;
    }
    .fb-card-title {
        color: #050505 !important; font-weight: 600; font-size: 0.98rem;
        margin: 0 0 6px 0; line-height: 1.55;
    }
    .fb-card-meta { color: #65676B !important; font-size: 0.82rem; margin: 0 0 8px 0; }
    .fb-card-desc {
        color: #65676B !important; font-size: 0.8rem; margin: 0; line-height: 1.65;
        border-top: 1px solid #CED0D4; padding-top: 8px;
    }
    .fb-chip {
        display: inline-block; background: #E4E6EB !important; color: #050505 !important;
        border-radius: 999px; padding: 2px 10px; font-size: 0.76rem; font-weight: 600;
    }
    .fb-chip-ok { background: #E3F6E3 !important; color: #007A00 !important; }
    .fb-chip-off { background: #FFEBEB !important; color: #C1121A !important; }

    /* ═════════ 2) مطابقة أعمق لـFacebook Marketplace — الأزرار والحركة ═════════ */

    /* سلّم الحركة الموحّد (dz-design-refs): لا مدة خارج السلّم، ولا `transition: all` */
    :root {
        --fb-instant: 100ms;
        --fb-quick: 150ms;
        --fb-base: 200ms;
        --fb-slow: 300ms;
        --fb-ease-out: cubic-bezier(0.22, 1, 0.36, 1);
        --fb-ease-in: cubic-bezier(0.4, 0, 1, 1);
        --fb-ease-in-out: cubic-bezier(0.65, 0, 0.35, 1);
        --fb-ring: 0 0 0 2px rgba(24, 119, 242, 0.35);
    }

    /* العناوين: تدرّج الثيم الداكن لا يُقرأ على خلفية فاتحة ⇒ لون صلب */
    [data-testid="stMain"] h1,
    [data-testid="stMain"] h2,
    [data-testid="stMain"] h3 {
        background: none !important;
        background-image: none !important;
        -webkit-background-clip: border-box !important;
        background-clip: border-box !important;
        -webkit-text-fill-color: #050505 !important;
        color: #050505 !important;
        letter-spacing: -0.5px !important;
    }

    /* الروابط: أزرق فيسبوك + خط عند المرور */
    [data-testid="stMain"] a,
    .st-key-dz_fb_market a {
        color: #1877F2 !important;
        text-decoration: none !important;
        transition: color var(--fb-instant) var(--fb-ease-out),
                    text-decoration-color var(--fb-instant) var(--fb-ease-out) !important;
    }
    [data-testid="stMain"] a:hover { color: #166FE5 !important; text-decoration: underline !important; }

    /* ── الأزرار: شكل زر فيسبوك (36px · استدارة 6px · 600) + ضغط حقيقي ── */
    .st-key-dz_fb_market .stButton > button,
    .st-key-dz_fb_market .stFormSubmitButton > button,
    .st-key-dz_fb_market [data-testid="stBaseButton-secondary"],
    .st-key-dz_fb_market [data-testid="stBaseButton-primary"],
    .st-key-dz_fb_market [data-testid="stBaseButton-primaryFormSubmit"],
    .st-key-dz_fb_market [data-testid="stBaseButton-secondaryFormSubmit"] {
        background: #1877F2 !important;
        color: #FFFFFF !important;
        border: none !important;
        border-radius: 6px !important;
        min-height: 36px !important;
        padding: 0 14px !important;
        font-weight: 600 !important;
        font-size: 0.94rem !important;
        line-height: 1.34 !important;
        box-shadow: none !important;
        transition: background-color var(--fb-instant) var(--fb-ease-out),
                    transform var(--fb-instant) var(--fb-ease-out),
                    box-shadow var(--fb-instant) var(--fb-ease-out) !important;
    }
    .st-key-dz_fb_market .stButton > button:hover,
    .st-key-dz_fb_market .stFormSubmitButton > button:hover,
    .st-key-dz_fb_market [data-testid="stBaseButton-secondary"]:hover,
    .st-key-dz_fb_market [data-testid="stBaseButton-primary"]:hover,
    .st-key-dz_fb_market [data-testid="stBaseButton-primaryFormSubmit"]:hover,
    .st-key-dz_fb_market [data-testid="stBaseButton-secondaryFormSubmit"]:hover {
        background: #166FE5 !important;
        color: #FFFFFF !important;
        transform: none !important;
        filter: none !important;
        box-shadow: 0 2px 8px rgba(24, 119, 242, 0.32) !important;
    }
    /* الضغط: ينزل الزر قليلاً كما في فيسبوك */
    .st-key-dz_fb_market .stButton > button:active,
    .st-key-dz_fb_market .stFormSubmitButton > button:active,
    .st-key-dz_fb_market [data-testid="stBaseButton-secondary"]:active,
    .st-key-dz_fb_market [data-testid="stBaseButton-primaryFormSubmit"]:active {
        background: #0E5FCC !important;
        transform: scale(0.98) !important;
        box-shadow: none !important;
        transition-duration: var(--fb-instant) !important;
    }
    /* حلقة تركيز واضحة (وصولية + إحساس فيسبوك) */
    .st-key-dz_fb_market .stButton > button:focus-visible,
    .st-key-dz_fb_market .stFormSubmitButton > button:focus-visible {
        outline: none !important;
        box-shadow: var(--fb-ring) !important;
    }
    .st-key-dz_fb_market .stButton > button:disabled,
    .st-key-dz_fb_market .stFormSubmitButton > button:disabled {
        background: #E4E6EB !important; color: #BCC0C4 !important;
        box-shadow: none !important; transform: none !important;
    }
    .st-key-dz_fb_market .stButton > button:disabled p,
    .st-key-dz_fb_market .stFormSubmitButton > button:disabled p { color: #BCC0C4 !important; }

    /* ── الحقول: انتقال ناعم على الحدود والظل فقط ── */
    .st-key-dz_fb_market .stTextInput input,
    .st-key-dz_fb_market .stNumberInput input,
    .st-key-dz_fb_market .stTextArea textarea,
    .st-key-dz_fb_market .stDateInput input,
    .st-key-dz_fb_market [data-baseweb="select"] > div {
        transition: border-color var(--fb-instant) var(--fb-ease-out),
                    box-shadow var(--fb-instant) var(--fb-ease-out),
                    background-color var(--fb-instant) var(--fb-ease-out) !important;
    }
    .st-key-dz_fb_market .stTextInput input:hover,
    .st-key-dz_fb_market .stNumberInput input:hover,
    .st-key-dz_fb_market .stTextArea textarea:hover,
    .st-key-dz_fb_market [data-baseweb="select"]:hover > div {
        border-color: #BCC0C4 !important;
    }
    .st-key-dz_fb_market [data-baseweb="select"]:focus-within > div {
        border-color: #1877F2 !important;
        box-shadow: 0 0 0 2px rgba(24, 119, 242, 0.18) !important;
    }

    /* ── البطاقات: رفع + ظل بمدد السلّم، وظهور خفيف عند إعادة الرسم ── */
    @keyframes fbFade {
        from { opacity: 0; }
        to   { opacity: 1; }
    }
    .fb-card {
        transition: box-shadow var(--fb-quick) var(--fb-ease-out),
                    transform var(--fb-quick) var(--fb-ease-out),
                    border-color var(--fb-quick) var(--fb-ease-out);
        animation: fbFade var(--fb-base) var(--fb-ease-out) both;
    }
    .fb-card:hover {
        border-color: #CED0D4;
        box-shadow: 0 4px 14px rgba(0, 0, 0, 0.14);
        transform: translateY(-2px);
    }
    .fb-card:active { transform: translateY(0); box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1); }
    .fb-card-media {
        overflow: hidden;
        transition: filter var(--fb-slow) var(--fb-ease-out);
    }
    .fb-card:hover .fb-card-media { filter: saturate(1.15) brightness(1.03); }

    /* الشارات: تفاعل خفيف كما في فيسبوك */
    .fb-chip {
        transition: background-color var(--fb-instant) var(--fb-ease-out),
                    color var(--fb-instant) var(--fb-ease-out);
    }
    .fb-chip:hover { background: #D8DADF !important; }

    /* أزرار الروابط (لو وُجدت) بنفس شكل الأزرار الثانوية في فيسبوك */
    .st-key-dz_fb_market [data-testid="stLinkButton"] a {
        background: #E4E6EB !important; color: #050505 !important;
        border: none !important; border-radius: 6px !important;
        min-height: 36px !important; font-weight: 600 !important;
        transition: background-color var(--fb-instant) var(--fb-ease-out) !important;
    }
    .st-key-dz_fb_market [data-testid="stLinkButton"] a:hover { background: #D8DADF !important; }

    /* ── الأكورديون: رأس قابل للنقر بإحساس فيسبوك ── */
    .st-key-dz_fb_market [data-testid="stExpander"] summary {
        border-radius: 10px !important;
        transition: background-color var(--fb-instant) var(--fb-ease-out) !important;
    }
    .st-key-dz_fb_market [data-testid="stExpander"] summary:hover { background: #F2F2F2 !important; }
    .st-key-dz_fb_market [data-testid="stExpander"] summary svg {
        transition: transform var(--fb-quick) var(--fb-ease-out) !important;
    }

    /* ── شريط التنقل الجانبي: عناصر فيسبوك (hover رمادي · نشِط أزرق · نقطة زرقاء) ── */
    [data-testid="stSidebar"] [data-testid="stRadio"] label {
        border-radius: 8px !important;
        padding: 7px 10px !important;
        transition: background-color var(--fb-instant) var(--fb-ease-out) !important;
    }
    [data-testid="stSidebar"] [data-testid="stRadio"] label:hover { background: #F0F2F5 !important; }
    [data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) { background: #E7F3FF !important; }
    /* نص عناصر التنقل: القاعدة العامة في style_dz_v3 هي (0,1,3) ⇒ نرفع التخصيص */
    section[data-testid="stSidebar"] [data-testid="stRadio"] label p,
    section[data-testid="stSidebar"] [data-testid="stRadioOption"] p,
    section[data-testid="stSidebar"] [data-testid="stRadio"] label span,
    section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {
        color: #050505 !important; -webkit-text-fill-color: #050505 !important;
    }
    [data-testid="stSidebar"] [data-testid="stRadio"] label p {
        color: #050505 !important; -webkit-text-fill-color: #050505 !important;
        transition: color var(--fb-instant) var(--fb-ease-out) !important;
    }
    [data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) p {
        color: #1877F2 !important; -webkit-text-fill-color: #1877F2 !important; font-weight: 700 !important;
    }
    /* الحلقة كانت حمراء من لون الثيم الافتراضي ⇒ أزرق فيسبوك
       بنية Streamlit تختلف بين إصدار وآخر (label > div > [div] > div(الحلقة) > div(النقطة))
       ⇒ نستهدف الحلقة بعمقها المحتمل مع استثناء أي حاوية تحمل نصاً (:has(p)) حتى لا تُلوَّن الصفوف */
    [data-testid="stSidebar"] [data-testid="stRadioOption"]:has(input:checked) > div > div:not(:has(p)),
    [data-testid="stSidebar"] [data-testid="stRadioOption"]:has(input:checked) > div > div > div:not(:has(p)) {
        background: #1877F2 !important;
        border-color: #1877F2 !important;
        transition: background-color var(--fb-instant) var(--fb-ease-out) !important;
    }
    [data-testid="stSidebar"] [data-testid="stRadioOption"]:not(:has(input:checked)) > div > div:not(:has(p)),
    [data-testid="stSidebar"] [data-testid="stRadioOption"]:not(:has(input:checked)) > div > div > div:not(:has(p)) {
        background: #FFFFFF !important;
        border-color: #8A8D91 !important;
    }

    /* ── شريط تمرير فاتح مثل فيسبوك ── */
    html { scrollbar-color: #BCC0C4 #F0F2F5; }
    ::-webkit-scrollbar { width: 12px; height: 12px; }
    ::-webkit-scrollbar-track { background: #F0F2F5; }
    ::-webkit-scrollbar-thumb {
        background: #BCC0C4; border-radius: 8px; border: 3px solid #F0F2F5;
    }
    ::-webkit-scrollbar-thumb:hover { background: #A0A4A8; }

    /* ── احترام تقليل الحركة ── */
    @media (prefers-reduced-motion: reduce) {
        .st-key-dz_fb_market .stButton > button,
        .st-key-dz_fb_market .stFormSubmitButton > button,
        .fb-card, .fb-card-media,
        .st-key-dz_fb_market [data-testid="stExpander"] summary,
        [data-testid="stSidebar"] [data-testid="stRadio"] label,
        [data-testid="stSidebar"] [data-testid="stRadio"] label p {
            transition-duration: 0.01ms !important;
            animation-duration: 0.01ms !important;
            animation-iteration-count: 1 !important;
        }
        .fb-card:hover { transform: none; }
    }
    </style>
    """, unsafe_allow_html=True)


def _fmt_price(value) -> str:
    try:
        return f"{int(round(float(value))):,}"
    except (TypeError, ValueError):
        return "—"


def _valid_phone(phone: str) -> bool:
    digits = re.sub(r"[\s\-\.\(\)]", "", phone or "")
    return bool(re.fullmatch(r"\+?\d{9,13}", digits))


def _safe_ad(prod) -> str:
    try:
        return generate_marketplace_ad(prod["name"], prod["price"], prod["category"])
    except Exception:
        return (f"🔥 {prod['name']}\n💰 السعر: {_fmt_price(prod['price'])} دج\n"
                f"📦 الفئة: {prod['category']}\n📍 الجلفة — DZ-RetroFit")


def _reservation_form(prod):
    """نموذج الحجز داخل بطاقة المنتج."""
    pid = prod["id"]
    qty_left = int(prod.get("qty") or 0)
    if qty_left <= 0:
        st.warning("⛔ نفدت الكمية")
        return
    with st.expander("🛒 احجز الآن"):
        with st.form(key=f"res_form_{pid}"):
            name = st.text_input("الاسم الكامل:", key=f"res_name_{pid}")
            phone = st.text_input("الهاتف / واتساب:", placeholder="05XX XX XX XX", key=f"res_phone_{pid}")
            q = st.number_input("الكمية:", min_value=1, max_value=qty_left, value=1, step=1, key=f"res_qty_{pid}")
            note = st.text_input("ملاحظة (اختياري):", key=f"res_note_{pid}")
            submit = st.form_submit_button("✅ تأكيد الحجز")
        if submit:
            if not name.strip():
                st.error("❌ الاسم مطلوب")
            elif not _valid_phone(phone):
                st.error("❌ رقم الهاتف غير صالح (9 إلى 13 رقماً)")
            else:
                res = reserve_product(pid, name.strip(), phone.strip(), int(q), note.strip())
                if res["ok"]:
                    try:
                        notif.send_telegram_message(
                            f"🛒 <b>حجز جديد</b>\n\nرقم الحجز: #{res['reservation_id']:04d}\n"
                            f"المنتج: {html.escape(res['product_name'])}\nالكمية: {int(q)}\n"
                            f"الزبون: {html.escape(name.strip())}\nالهاتف: {html.escape(phone.strip())}")
                    except Exception:
                        pass
                    st.session_state["mkt_msg"] = (
                        f"✅ تم حجز **{res['product_name']}** — رقم الحجز: **#{res['reservation_id']:04d}** "
                        f"— الإجمالي: **{_fmt_price(res['total'])} دج**. سنتصل بك قريباً."
                    )
                    st.rerun()
                else:
                    st.error(f"❌ {res['error']}")


def render_products(products):
    """شبكة المنتجات (تُستعمل أيضاً من catalog_dz_v3)."""
    cols = st.columns(3)
    for idx, prod in enumerate(products):
        with cols[idx % 3]:
            icon = "🎨" if prod["token"] == 1 else "⚙️" if prod["token"] == 2 else "🔩"
            img = prod.get("image_path") or ""
            if img and os.path.exists(img):
                try:
                    st.image(img, use_container_width=True)
                except Exception:
                    pass
            name = html.escape(str(prod["name"]))
            category = html.escape(str(prod["category"]))
            desc = html.escape(str(prod.get("description") or ""))
            qty = int(prod.get("qty") or 0)
            qty_chip = (f'<span class="fb-chip fb-chip-ok">متوفّر: {qty}</span>'
                        if qty > 0 else
                        '<span class="fb-chip fb-chip-off">نفدت الكمية</span>')
            desc_html = (f'<p class="fb-card-desc">{desc}</p>' if desc else "")
            st.markdown(f"""
            <div class="fb-card">
                <div class="fb-card-media">{icon}</div>
                <div class="fb-card-body">
                    <p class="fb-card-price">{_fmt_price(prod["price"])}<small>دج</small></p>
                    <p class="fb-card-title">{name}</p>
                    <p class="fb-card-meta">
                        <span class="fb-chip">{category}</span> &nbsp; {qty_chip}
                    </p>
                    {desc_html}
                </div>
            </div>
            """, unsafe_allow_html=True)

            _reservation_form(prod)

            if st.button("🎬 3D", key=f"3d_{prod['id']}", use_container_width=True):
                st.info("🎨 سيتم عرض النموذج ثلاثي الأبعاد قريباً...")

            with st.expander("📋 نسخ إعلان فيسبوك"):
                st.code(_safe_ad(prod))


def render_marketplace(VAULT_DIR, cats):
    _inject_market_theme()

    with st.container(key="dz_fb_market"):
        st.markdown("""
        <div class="fb-topbar">
            <div class="fb-topbar-logo">🛒</div>
            <div>
                <h2>DZ-Marketplace</h2>
                <p class="fb-topbar-sub">منصة العرض الشاملة · منتجات المخترعين والمصانع · احجز مباشرة من البائع</p>
            </div>
        </div>
        """, unsafe_allow_html=True)

        msg = st.session_state.pop("mkt_msg", None)
        if msg:
            st.success(msg)
            st.balloons()

        sel_cat = st.selectbox("📁 تصفية حسب الفئة:", cats, key="mkt_filter")
        st.write("---")

        with st.expander("⚖️ إقرار البائع وإشعار إزالة محتوى", expanded=False):
            st.markdown(
                "**على البائع:** كل من يعرض منتجاً يُقرّ بأنه يملكه أو يملك حق بيعه، وأن الإعلان "
                "لا ينتهك علامة تجارية أو براءة أو حق مؤلف لغيره. المنصة وسيط عرض ولا تتحقق مسبقاً "
                "من كل إعلان، وتزيل أي محتوى يثبت تعدّيه على حق الغير.\n\n"
                "**لكل صاحب حق** تقديم إشعار إزالة مكتوب. يُسجَّل الإشعار ويُفحص بشرياً قبل أي إزالة "
                "أو رفض، والقرار يُعلَّل ويُحفظ في سجل الإدارة."
            )
            with st.form("dz_market_takedown"):
                claimant = st.text_input("اسمك أو اسم الجهة صاحبة الحق *")
                contact = st.text_input("وسيلة تواصل (بريد/هاتف) *")
                product_label = st.text_input("المنتج أو الإعلان المعني *")
                claim = st.text_area(
                    "ما الحق المنتهك؟ وما الدليل؟ *", height=110,
                    placeholder="مثال: هذا المنتج يقلّد علامتنا المسجّلة رقم … ولدينا ما يثبت ذلك.",
                )
                if st.form_submit_button("📩 إرسال إشعار الإزالة", use_container_width=True):
                    try:
                        import legal_ops_dz as L
                    except Exception:
                        L = None
                    if L is None:
                        st.error("خدمة الإشعارات غير متاحة الآن — راسل مشرف المنصة مباشرة.")
                    else:
                        ok, msg, _ = L.create_takedown(None, product_label, claimant, contact, claim)
                        (st.success if ok else st.error)(msg)

        st.write("---")

        products = get_products(sel_cat)
        if not products:
            st.info("💡 لا توجد منتجات في هذه الفئة. أضف منتجات من لوحة التحكم.")
            return

        total_value = sum(int(p["price"] or 0) * int(p["qty"] or 0) for p in products)
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("📦 المنتجات", len(products))
        c2.metric("💰 القيمة", f"{total_value:,} دج")
        c3.metric("📂 الفئة", "الكل" if sel_cat in ("all", cats[0]) else sel_cat)
        c4.metric("⭐ العروض", "نشطة")
        st.write("---")

        render_products(products)
