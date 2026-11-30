# DZ-RetroFit v25.15 — Module 3: Modern Glassmorphic Global UI
import streamlit as st

def inject_premium_sovereign_theme():
    st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800;900&family=Tajawal:wght@300;400;500;700;800;900&display=swap');

    :root {
        --dz-bg: radial-gradient(ellipse at top, #101624 0%, #0B1026 40%, #050810 100%);
        --dz-card: rgba(17, 25, 40, 0.75);
        --dz-border: rgba(148, 163, 184, 0.25);
        --dz-primary: linear-gradient(135deg, #4F9BFF 0%, #2563EB 100%);
        --dz-accent: linear-gradient(135deg, #A855F7 0%, #7C3AED 100%);
        --dz-text-primary: #F8FAFC;
        --dz-text-secondary: #CBD5F5;
        --dz-text-tertiary: #94A3B8;
        /* ── متغيّرات كانت مستعملة في CSS وغير معرّفة إطلاقاً (كانت تُلغي كل لون ذهبي) ── */
        --dz-gold: #FFD700;
        --dz-gold-dim: #D4A017;
        --dz-gold-glow: rgba(255, 215, 0, 0.35);
        --dz-black: #050810;
        --dz-black-light: #0B1026;
        --dz-gray: #8B949E;
        --dz-gray-light: #CBD5E1;
        --dz-success: #3FB950;
    }

    html, body, .stApp {
        background: var(--dz-bg) !important;
        font-family: 'Inter', 'Tajawal', -apple-system, BlinkMacSystemFont, sans-serif !important;
        color: var(--dz-text-primary) !important;
        line-height: 1.7;
        scroll-behavior: smooth;
    }

    h1 {
        background: linear-gradient(90deg, #60A5FA 0%, #A78BFA 40%, #F472B6 80%, #22D3EE 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
        font-size: 3.6rem !important;
        font-weight: 900 !important;
        letter-spacing: -2px !important;
        text-align: center;
        margin-bottom: 12px !important;
    }
    h2 {
        color: var(--dz-gold) !important;
        font-size: 1.7rem !important;
        font-weight: 800 !important;
        border-left: 4px solid var(--dz-gold);
        padding-left: 16px;
        margin: 24px 0 16px 0 !important;
    }
    h3 {
        color: var(--dz-gray-light) !important;
        font-size: 1.25rem !important;
        font-weight: 700 !important;
    }

    [data-testid="stSidebar"] {
        background: radial-gradient(circle at top, rgba(37, 99, 235, 0.16) 0%, transparent 55%), rgba(11, 16, 38, 0.95) !important;
        backdrop-filter: blur(18px) saturate(120%);
        border-right: 1px solid rgba(96, 165, 250, 0.25) !important;
        box-shadow: 20px 0 60px rgba(37, 99, 235, 0.12);
    }

    /* شريط Streamlit العلوي كان أبيض ⇒ شريط أبيض فوق الثيم الداكن */
    [data-testid="stHeader"] {
        background: transparent !important;
        backdrop-filter: none !important;
    }
    [data-testid="stToolbar"] {
        background: transparent !important;
    }

    .dz-card, div[data-testid="stVerticalBlockBorderWrapper"] > div {
        background: radial-gradient(circle at top right, rgba(59, 130, 246, 0.18) 0%, transparent 60%), var(--dz-card) !important;
        border: 1px solid var(--dz-border) !important;
        border-radius: 18px !important;
        padding: 28px !important;
        margin-bottom: 26px !important;
        backdrop-filter: blur(22px) saturate(130%);
        box-shadow: 0 40px 60px -40px rgba(59, 130, 246, 0.45);
        transition: all 0.4s cubic-bezier(0.25, 0.8, 0.25, 1);
        position: relative;
        overflow: hidden;
    }
    .dz-card::after, div[data-testid="stVerticalBlockBorderWrapper"] > div::after {
        content: '';
        position: absolute;
        inset: 1px;
        border-radius: 17px;
        background: radial-gradient(circle at top, rgba(96, 165, 250, 0.12) 0%, transparent 55%);
        pointer-events: none;
    }
    .dz-card:hover {
        transform: translateY(-6px);
        border-color: rgba(96, 165, 250, 0.6) !important;
        box-shadow: 0 60px 80px -50px rgba(96, 165, 250, 0.55);
    }
    .dz-card::before {
        content: '';
        position: absolute;
        top: 0; left: 0; right: 0; height: 2px;
        background: linear-gradient(90deg, transparent, var(--dz-gold), transparent);
        opacity: 0;
        transition: opacity 0.3s;
    }
    .dz-card:hover::before { opacity: 1; }
    .dz-card:hover {
        transform: translateY(-4px);
        box-shadow: 0 20px 40px rgba(0, 0, 0, 0.4), 0 0 30px var(--dz-gold-glow);
        border-color: var(--dz-gold-dim);
    }

    .stTextInput input, .stNumberInput input, .stSelectbox > div > div,
    .stTextArea textarea, .stDateInput input {
        background: rgba(28, 33, 40, 0.8) !important;
        color: #FFFFFF !important;
        border: 1px solid var(--dz-border) !important;
        border-radius: 10px !important;
        font-size: 1rem !important;
        padding: 12px 16px !important;
    }
    .stTextInput input:focus, .stNumberInput input:focus,
    .stTextArea textarea:focus, .stDateInput input:focus {
        border-color: var(--dz-gold) !important;
        box-shadow: 0 0 0 3px var(--dz-gold-glow) !important;
        outline: none !important;
    }

    .stButton > button {
        background: linear-gradient(135deg, #3B82F6 0%, #1D4ED8 100%) !important;
        color: #FFFFFF !important;
        font-weight: 800 !important;
        font-size: 1.05rem !important;
        border-radius: 12px !important;
        border: none !important;
        padding: 14px 32px !important;
        transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1) !important;
        box-shadow: 0 6px 20px rgba(59, 130, 246, 0.35) !important;
    }
    .stButton > button:hover {
        transform: translateY(-3px) scale(1.02);
        box-shadow: 0 10px 35px rgba(59, 130, 246, 0.55) !important;
        filter: brightness(1.15);
    }

    .stRadio [role="radiogroup"] > div {
        background: rgba(28, 33, 40, 0.6) !important;
        border-radius: 10px !important;
        padding: 6px 12px !important;
        margin: 3px 0 !important;
        border: 1px solid transparent;
    }
    .stRadio [role="radiogroup"] > div:hover {
        border-color: var(--dz-gold-dim);
    }

    .stFileUploader > div > div {
        background: rgba(28, 33, 40, 0.6) !important;
        border: 2px dashed var(--dz-border) !important;
        border-radius: 12px !important;
        color: var(--dz-gray) !important;
        padding: 30px !important;
    }
    .stFileUploader > div > div:hover {
        border-color: var(--dz-gold-dim) !important;
        background: rgba(255, 215, 0, 0.03) !important;
    }

    .stSuccess {
        background: rgba(63, 185, 80, 0.08) !important;
        border: 1px solid rgba(63, 185, 80, 0.3) !important;
        border-radius: 10px !important;
    }
    .stInfo {
        background: rgba(88, 166, 255, 0.06) !important;
        border: 1px solid rgba(88, 166, 255, 0.2) !important;
        border-radius: 10px !important;
    }
    .stWarning {
        background: rgba(210, 153, 34, 0.08) !important;
        border: 1px solid rgba(210, 153, 34, 0.3) !important;
        border-radius: 10px !important;
    }
    .stError {
        background: rgba(248, 81, 73, 0.08) !important;
        border: 1px solid rgba(248, 81, 73, 0.3) !important;
        border-radius: 10px !important;
    }

    .stProgress > div > div {
        background: linear-gradient(90deg, #FFD700, #FFA500, #FFD700) !important;
        background-size: 200% 100% !important;
        animation: dzShimmer 2s infinite linear !important;
        border-radius: 4px !important;
    }
    @keyframes dzShimmer {
        0% { background-position: 200% 0; }
        100% { background-position: -200% 0; }
    }

    .stDataFrame {
        border-radius: 12px !important;
        overflow: hidden !important;
        border: 1px solid var(--dz-border) !important;
    }
    .stDataFrame th {
        background: var(--dz-black-light) !important;
        color: var(--dz-gold) !important;
        font-weight: 700 !important;
        padding: 12px !important;
    }
    .stDataFrame td {
        background: rgba(22, 27, 34, 0.8) !important;
        color: #FFFFFF !important;
        padding: 10px 12px !important;
        border-bottom: 1px solid var(--dz-border) !important;
    }

    .stTabs [data-baseweb="tab-list"] {
        background: rgba(28, 33, 40, 0.6) !important;
        border-radius: 12px !important;
        padding: 6px !important;
        gap: 4px !important;
        border: 1px solid var(--dz-border) !important;
    }
    .stTabs [data-baseweb="tab"] {
        color: var(--dz-gray) !important;
        border-radius: 8px !important;
        padding: 10px 18px !important;
        font-weight: 600 !important;
    }
    .stTabs [data-baseweb="tab"]:hover {
        color: var(--dz-gold) !important;
        background: rgba(255, 215, 0, 0.05) !important;
    }
    .stTabs [aria-selected="true"] {
        background: linear-gradient(135deg, #FFD700, #D4A017) !important;
        color: #0A0C10 !important;
        font-weight: 800 !important;
        box-shadow: 0 4px 15px rgba(255, 215, 0, 0.3) !important;
    }

    /* NEW: Toggle and Slider styling */
    [data-testid="stToggle"] > div {
        background: var(--dz-border) !important;
    }
    [data-testid="stToggle"] [aria-checked="true"] > div {
        background: var(--dz-gold) !important;
    }
    [data-testid="stSlider"] > div > div {
        background: var(--dz-border) !important;
    }
    [data-testid="stSlider"] [role="slider"] {
        background: var(--dz-gold) !important;
    }

    /* NEW: Container border styling */
    [data-testid="stContainer"] {
        border-radius: 12px !important;
    }

    ::-webkit-scrollbar { width: 8px; height: 8px; }
    ::-webkit-scrollbar-track { background: var(--dz-black); }
    ::-webkit-scrollbar-thumb { background: var(--dz-border); border-radius: 4px; }
    ::-webkit-scrollbar-thumb:hover { background: var(--dz-gold-dim); }

    .dz-chat-user {
        background: linear-gradient(135deg, #1C2128, #252B33);
        border-right: 3px solid var(--dz-gold);
        border-radius: 16px 16px 0 16px;
        padding: 14px 18px;
        margin: 10px 0 10px 50px;
        color: #FFFFFF;
        box-shadow: 0 4px 15px rgba(0,0,0,0.2);
    }
    .dz-chat-ai {
        background: linear-gradient(135deg, #161B22, #1C2128);
        border-left: 3px solid var(--dz-success);
        border-radius: 16px 16px 16px 0;
        padding: 14px 18px;
        margin: 10px 50px 10px 0;
        color: #E5E5E5;
        box-shadow: 0 4px 15px rgba(0,0,0,0.2);
    }

    .dz-stage-tracker {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 20px 0;
    }
    .dz-stage-dot {
        width: 36px; height: 36px;
        border-radius: 50%;
        display: flex;
        align-items: center;
        justify-content: center;
        font-weight: 700;
        font-size: 0.85rem;
        transition: all 0.3s;
    }
    .dz-stage-dot.active {
        background: linear-gradient(135deg, #FFD700, #D4A017);
        color: #0A0C10;
        box-shadow: 0 0 20px rgba(255, 215, 0, 0.4);
    }
    .dz-stage-dot.completed {
        background: var(--dz-success);
        color: #FFFFFF;
    }
    .dz-stage-dot.pending {
        background: var(--dz-border);
        color: var(--dz-gray);
    }
    .dz-stage-line {
        flex: 1; height: 3px;
        background: var(--dz-border);
        margin: 0 8px;
        border-radius: 2px;
        transition: all 0.3s;
    }
    .dz-stage-line.completed {
        background: linear-gradient(90deg, var(--dz-success), var(--dz-gold));
    }
    </style>
    """, unsafe_allow_html=True)
