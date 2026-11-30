# DZ-RetroFit v20.0 — CSS Template Library
# Guaranteed-working Streamlit CSS selectors
# Use these templates instead of guessing selectors

CSS_TEMPLATES = {
    "white_background": """
        [data-testid="stAppViewContainer"] { background-color: #FFFFFF !important; }
        .main { background-color: #FFFFFF !important; }
        body { background-color: #FFFFFF !important; }
    """,

    "black_background": """
        [data-testid="stAppViewContainer"] { background-color: #0A0C10 !important; }
        .main { background-color: #0A0C10 !important; }
        body { background-color: #0A0C10 !important; }
    """,

    "gold_theme": """
        [data-testid="stAppViewContainer"] { background-color: #0A0C10 !important; }
        h1, h2, h3 { color: #FFD700 !important; }
        .stButton > button { background: linear-gradient(135deg, #FFD700, #D4A017) !important; color: #0A0C10 !important; }
    """,

    "blue_theme": """
        [data-testid="stAppViewContainer"] { background-color: #0A1929 !important; }
        h1, h2, h3 { color: #58A6FF !important; }
        .stButton > button { background: linear-gradient(135deg, #58A6FF, #1F6FEB) !important; color: #FFFFFF !important; }
    """,

    "red_theme": """
        [data-testid="stAppViewContainer"] { background-color: #1C0000 !important; }
        h1, h2, h3 { color: #F85149 !important; }
        .stButton > button { background: linear-gradient(135deg, #F85149, #DA3633) !important; color: #FFFFFF !important; }
    """,

    "green_theme": """
        [data-testid="stAppViewContainer"] { background-color: #0D1F0D !important; }
        h1, h2, h3 { color: #3FB950 !important; }
        .stButton > button { background: linear-gradient(135deg, #3FB950, #2EA043) !important; color: #FFFFFF !important; }
    """,

    "purple_theme": """
        [data-testid="stAppViewContainer"] { background-color: #1A0A2E !important; }
        h1, h2, h3 { color: #A855F7 !important; }
        .stButton > button { background: linear-gradient(135deg, #A855F7, #7C3AED) !important; color: #FFFFFF !important; }
    """,

    "custom_background": """
        /* Use inject_dynamic_css() with your color */
        [data-testid="stAppViewContainer"] { background-color: {{COLOR}} !important; }
        .main { background-color: {{COLOR}} !important; }
    """,
}

# Streamlit CSS Selector Reference (for AI code generation)
SELECTOR_REFERENCE = """
STREAMLIT CSS SELECTORS CHEAT SHEET:
- Main background: [data-testid="stAppViewContainer"]
- Sidebar: [data-testid="stSidebar"]  
- Buttons: .stButton > button
- Text inputs: .stTextInput input
- Text areas: .stTextArea textarea
- Select boxes: .stSelectbox > div > div
- File uploaders: .stFileUploader > div > div
- Tabs: .stTabs [data-baseweb="tab"]
- Progress bars: .stProgress > div > div
- Dataframes: .stDataFrame
- Containers: [data-testid="stContainer"]
- Toggles: [data-testid="stToggle"]
- Sliders: [data-testid="stSlider"]
- Expanders: .streamlit-expanderHeader
- Metrics: [data-testid="stMetricValue"]
- All text: body, p, div, span, label, li
- Headings: h1, h2, h3, h4

IMPORTANT RULES:
1. Always use !important after CSS values
2. Always target [data-testid="stAppViewContainer"] for background
3. Never use just "body" for background in Streamlit
4. Use inject_dynamic_css() from injector_dz_v3.py
"""
