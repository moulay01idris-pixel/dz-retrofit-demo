# DZ-RetroFit v20.0 — Module 4: Smart CSS Injection Engine (FIXED)
import streamlit as st

def execute_clean_html_override():
    """الثيم الافتراضي الأسود/الذهبي — يُستدعى عند بدء التطبيق"""
    st.markdown("""
    <style>
    html, body, [data-testid="stAppViewContainer"] { 
        background-color: #0A0C10; 
    }
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #12151C 0%, #0D1117 100%);
        border-right: 1px solid #21262D;
    }
    /* HIDE sidebar collapse arrows (the < > buttons on edges) */
    [data-testid="stSidebarCollapseButton"] { 
        display: none !important; 
    }
    [data-testid="stSidebarCollapsedControl"] {
        display: none !important;
    }
    .stForm {
        background: rgba(22, 27, 34, 0.6);
        border: 1px solid #21262D;
        border-radius: 16px;
        padding: 24px;
    }
    .streamlit-expanderHeader {
        background: rgba(22, 27, 34, 0.8);
        border-radius: 10px;
        color: #FFD700;
        font-weight: 700;
        border: 1px solid #21262D;
    }
    .streamlit-expanderContent {
        background: #0A0C10;
        border: 1px solid #21262D;
        border-top: none;
        border-radius: 0 0 10px 10px;
    }
    .stCodeBlock {
        background: #161B22;
        border: 1px solid #21262D;
        border-radius: 10px;
    }
    div.stSpinner > div { 
        border-top-color: #FFD700 !important; 
    }
    </style>
    """, unsafe_allow_html=True)


def inject_dynamic_css(css_code=None, css=None):
    """
    ✅ الدالة الموحدة لحقن أي CSS ديناميكي في الصفحة.

    يقبل المعامل بشكل موضعي (positional) أو كلمة مفتاحية (keyword):
        inject_dynamic_css("body {...}")
        inject_dynamic_css(css="body {...}")

    يستخدمها AI Self-Modification لتطبيق تغييرات CSS فوراً.
    """
    # Accept both positional and keyword argument (for AI robustness)
    code = css_code or css or ""
    if not code or not code.strip():
        return

    clean_css = code.strip()

    st.markdown(f"""
    <style>
    {clean_css}
    </style>
    """, unsafe_allow_html=True)


def set_background_color(color: str = "#0A0C10"):
    """تغيير لون الخلفية الرئيسي"""
    inject_dynamic_css(f"""
        [data-testid="stAppViewContainer"] {{ background-color: {color} !important; }}
        .main {{ background-color: {color} !important; }}
        body {{ background-color: {color} !important; }}
    """)


def set_text_color(color: str = "#FFFFFF"):
    """تغيير لون النصوص"""
    inject_dynamic_css(f"""
        body, p, div, span, label {{ color: {color} !important; }}
        .stMarkdown {{ color: {color} !important; }}
    """)


def set_accent_color(color: str = "#FFD700"):
    """تغيير لون التمييز (الأزرار، العناوين)"""
    inject_dynamic_css(f"""
        h1, h2, h3 {{ color: {color} !important; }}
        .stButton > button {{ 
            background: linear-gradient(135deg, {color}, {color}dd) !important;
            color: #0A0C10 !important;
        }}
    """)


def hide_sidebar_arrows():
    """إخفاء أسهم طي/فتح الشريط الجانبي (← →)"""
    inject_dynamic_css("""
        [data-testid="stSidebarCollapseButton"] { display: none !important; }
        [data-testid="stSidebarCollapsedControl"] { display: none !important; }
        button[kind="header"] { display: none !important; }
    """)


def apply_full_theme(bg_color="#0A0C10", text_color="#FFFFFF", accent="#FFD700"):
    """تطبيق ثيم كامل مرة واحدة"""
    inject_dynamic_css(f"""
        [data-testid="stAppViewContainer"] {{ background-color: {bg_color} !important; }}
        .main {{ background-color: {bg_color} !important; }}
        body {{ background-color: {bg_color} !important; }}

        body, p, div, span, label, li {{ color: {text_color} !important; }}
        .stMarkdown {{ color: {text_color} !important; }}

        h1, h2, h3, h4 {{ color: {accent} !important; }}

        .stButton > button {{ 
            background: linear-gradient(135deg, {accent}, {accent}dd) !important;
            color: #0A0C10 !important;
        }}

        [data-testid="stSidebar"] {{
            background: linear-gradient(180deg, {bg_color}ee, {bg_color}) !important;
            border-right: 1px solid {accent}33;
        }}

        .stTextInput input, .stNumberInput input, .stSelectbox > div > div {{
            background: {bg_color}ee !important;
            color: {text_color} !important;
            border: 1px solid {accent}33 !important;
        }}

        [data-testid="stSidebarCollapseButton"] {{ display: none !important; }}
        [data-testid="stSidebarCollapsedControl"] {{ display: none !important; }}
    """)
