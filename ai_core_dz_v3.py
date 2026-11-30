# DZ-RetroFit v25.8 — ai_core_dz_v3.py (Self-Mod: CSS + صفحات + فحص أمان AST)
# Save as: ai_core_dz_v3.py

import streamlit as st
import os
import requests
import time
import re
import ast as pyast
from typing import List, Dict
from datetime import datetime
from dotenv import load_dotenv

from code_safety_dz import check_code_safety, run_restricted

load_dotenv()

# ── API Keys ──
def get_api_key() -> str:
    return os.environ.get("OPENROUTER_API_KEY", "")

def get_kimi_key() -> str:
    return os.environ.get("KIMI_API_KEY", "")

# ── WORKING OpenRouter models (verified, NO Gemini — 404 error) ──
OPENROUTER_MODELS = {
    "dz-ai": "openai/gpt-4o-mini",           # ✅ RECOMMENDED — fast, cheap, reliable
    "gpt4o": "openai/gpt-4o",                # ✅ Best quality
    "claude": "anthropic/claude-3.5-sonnet", # ✅ Excellent coding
    "llama": "meta-llama/llama-3.1-70b-instruct",  # ✅ Free, decent
    "deepseek": "deepseek/deepseek-chat",    # ⚠️ English only, adds def main()
}

# ── Models known to misbehave ──
PROBLEMATIC_MODELS = ["deepseek", "llama"]  # Often add def main(), extra text

# ── CSS Selector Reference (injected into EVERY system prompt) ──
CSS_SELECTOR_REFERENCE = """
STREAMLIT CSS SELECTORS — USE THESE EXACTLY:
• Background: [data-testid="stAppViewContainer"] { background-color: #COLOR !important; }
• Sidebar: [data-testid="stSidebar"] { background-color: #COLOR !important; }
• Hide sidebar arrows: [data-testid="stSidebarCollapseButton"] { display: none !important; }
• Buttons: .stButton > button { background: #COLOR !important; }
• Text: body, p, div, span, label { color: #COLOR !important; }
• Headings: h1, h2, h3 { color: #COLOR !important; }

NEVER use just "body" or "html" for background.
ALWAYS use [data-testid="stAppViewContainer"].
ALWAYS add !important.
"""

# ── Arabic-to-English translator ──
def translate_arabic_prompt(prompt: str) -> str:
    if not re.search(r'[\u0600-\u06FF]', prompt):
        return prompt

    translations = {
        "خلفية": "background", "بيضاء": "white", "سوداء": "black",
        "ذهبي": "gold", "أحمر": "red", "أزرق": "blue", "أخضر": "green",
        "لون": "color", "تغيير": "change", "أريد": "I want",
        "اضف": "add", "أضف": "add", "زر": "button", "حاسبة": "calculator",
        "مساحة": "area", "دائرة": "circle", "مربع": "square",
        "مستطيل": "rectangle", "جدول": "table", "رسم بياني": "chart",
        "رسم": "draw", "بيانات": "data", "نموذج": "form",
        "إدخال": "input", "عرض": "display", "حفظ": "save",
        "حذف": "delete", "تعديل": "modify", "بحث": "search",
        "فلتر": "filter", "تقرير": "report", "إشعار": "notification",
        "بريد": "email", "رسالة": "message", "صورة": "image",
        "ملف": "file", "تحميل": "upload", "تنزيل": "download",
        "CSS": "CSS", "HTML": "HTML", "Streamlit": "Streamlit",
        "Python": "Python", "قاعدة بيانات": "database", "SQLite": "SQLite",
        "رسم ثلاثي الأبعاد": "3D drawing", "نموذج ثلاثي الأبعاد": "3D model",
        "طباعة": "print", "تصنيع": "manufacturing", "منتج": "product",
        "سعر": "price", "تكلفة": "cost", "ربح": "profit",
        "عمولة": "commission", "ضريبة": "tax", "زبون": "client",
        "طلب": "order", "فاتورة": "invoice", "عقد": "contract",
        "براءة اختراع": "patent", "مخترع": "inventor",
        "مهندس": "engineer", "مصنع": "factory", "ورشة": "workshop",
        "مواد": "materials", "حديد": "steel", "ألمنيوم": "aluminum",
        "خشب": "wood", "بلاستيك": "plastic", "جبس": "plaster",
        "خرسانة": "concrete", "ابيض": "white", "أبيض": "white",
        "يكون": "be", "ان": "that", "في": "in",
        "واجهة": "interface", "الزبون": "client", "المنصة": "platform",
        "الصفحة": "page", "الرئيسية": "main", "التحكم": "control",
        "لوحة": "panel", "الادارة": "admin", "الإدارة": "admin",
        "الطلبات": "orders", "المنتجات": "products",
        "المخترعين": "inventors", "المحاسبة": "accounting",
        "التقارير": "reports", "البحث": "search",
        "الملكية": "property", "الصناعية": "industrial",
        "الهندسة": "engineering", "العكسية": "reverse",
        "الذكاء": "intelligence", "الاصطناعي": "artificial",
        "التلقائي": "automatic", "الذكي": "smart",
        "العمولة": "commission", "الضريبة": "tax",
        "الربح": "profit", "الصافي": "net", "الإجمالي": "total",
        "الكمية": "quantity", "السعر": "price", "التكلفة": "cost",
        "المواد": "materials", "العمالة": "labor",
        "التصنيع": "manufacturing", "التسليم": "delivery",
        "الجودة": "quality", "الفحص": "inspection",
        "المراجعة": "review", "الاعتماد": "approval",
        "الرفض": "rejection", "الحذف": "deletion",
        "التحديث": "update", "الإضافة": "addition",
        "التعديل": "modification", "الحفظ": "saving",
        "الإلغاء": "cancellation", "التثبيت": "installation",
        "المعاينة": "preview", "التوليد": "generation",
        "الكود": "code", "البرمجة": "programming",
        "الوحدة": "module", "الملف": "file",
        "المجلد": "folder", "المسار": "path",
        "السجل": "log", "التاريخ": "date", "الوقت": "time",
        "الآن": "now", "اليوم": "today", "الشهر": "month",
        "السنة": "year", "العملة": "currency",
        "الدينار": "dinar", "الجزائري": "Algerian",
        "الدولار": "dollar", "الولاية": "state",
        "الجلفة": "Djelfa", "الجزائر": "Algeria",
        "العربية": "Arabic", "الإنجليزية": "English",
        "الفرنسية": "French",
    }

    translated = prompt
    for ar, en in translations.items():
        translated = re.sub(r'(?<![\w])' + re.escape(ar) + r'(?![\w])', en, translated, flags=re.IGNORECASE)

    return f"[ARABIC REQUEST TRANSLATED]\n{translated}\n\n[ORIGINAL]: {prompt}"

# ── OpenRouter query ──
def query_openrouter(messages: List[Dict], model: str = "openai/gpt-4o-mini", max_retries: int = 2) -> str:
    api_key = get_api_key()
    if not api_key:
        return "ERROR: No OpenRouter API key. Add OPENROUTER_API_KEY to .env and restart."

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://dz-retrofit.local",
        "X-Title": "DZ-RetroFit"
    }
    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.1,  # Lower = more deterministic
        "max_tokens": 2500,
        "stream": False
    }

    for attempt in range(max_retries):
        try:
            resp = requests.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers=headers,
                json=payload,
                timeout=90
            )

            if resp.status_code == 400:
                try:
                    err_data = resp.json()
                    err_msg = err_data.get("error", {}).get("message", "Unknown 400 error")
                    return f"ERROR 400: {err_msg}. Try DZ-AI (GPT-4o-mini)."
                except:
                    return f"ERROR 400: Bad Request. Try DZ-AI (GPT-4o-mini)."

            if resp.status_code == 401:
                return "ERROR 401: Invalid API key."

            if resp.status_code == 404:
                return f"ERROR 404: Model not found. Try DZ-AI (GPT-4o-mini)."

            if resp.status_code == 429:
                return "ERROR 429: Rate limited. Wait and try again."

            resp.raise_for_status()
            data = resp.json()

            if "choices" in data and len(data["choices"]) > 0:
                return data["choices"][0]["message"]["content"]
            elif "error" in data:
                return f"ERROR: {data['error'].get('message', 'Unknown error')}"
            return "ERROR: Empty response from OpenRouter"

        except requests.exceptions.Timeout:
            if attempt < max_retries - 1:
                time.sleep(3)
                continue
            return "ERROR: Connection timeout."
        except requests.exceptions.ConnectionError:
            return "ERROR: No internet connection."
        except Exception as e:
            return f"ERROR: {str(e)}"

    return "ERROR: Failed after all retries"

# ── Kimi ──
def query_kimi(messages: List[Dict], model: str = "moonshot-v1-8k") -> str:
    api_key = get_kimi_key()
    if not api_key:
        return "ERROR: No Kimi API key."
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    payload = {"model": model, "messages": messages, "temperature": 0.2, "max_tokens": 2500}
    try:
        resp = requests.post("https://api.moonshot.cn/v1/chat/completions", headers=headers, json=payload, timeout=90)
        resp.raise_for_status()
        data = resp.json()
        if "choices" in data and len(data["choices"]) > 0:
            return data["choices"][0]["message"]["content"]
        return "ERROR: Empty Kimi response"
    except Exception as e:
        return f"ERROR: {e}"

# ── Extract Python code (FIXED) ──
def extract_python_code(raw_text: str) -> str:
    """Extract ONLY valid Python code from AI response."""
    text = raw_text.strip()

    py_match = re.search(r"```python\s*(.*?)```", text, re.DOTALL | re.IGNORECASE)
    if py_match:
        return py_match.group(1).strip()

    code_match = re.search(r"```\s*(.*?)```", text, re.DOTALL)
    if code_match:
        candidate = code_match.group(1).strip()
        if any(kw in candidate for kw in ["import", "def ", "st.", "class ", "# "]):
            return candidate

    lines = text.split("\n")
    code_lines = []
    in_code = False

    for line in lines:
        stripped = line.strip()
        if not stripped and not in_code:
            continue
        if re.match(r"^#{1,6}\s", stripped):
            continue
        if re.match(r"^[-*•]|^>|^\|", stripped):
            continue
        if re.match(r"^[\U0001F300-\U0001F9FF]", stripped):
            continue
        if re.match(r"^(Here is|This is|Below is|I have|Note:|Warning:|Tip:|Explanation:|The code above|To use this|Below you|You can|Make sure|Example|Sample|Demo)", stripped, re.I):
            continue
        if stripped.startswith("<") and ">" in stripped and "st." not in stripped:
            continue

        looks_like_code = any(kw in stripped for kw in [
            "import ", "from ", "def ", "class ", "st.", "#",
            "if ", "for ", "while ", "return ", "with ", "try:", "except",
            "else:", "elif ", "print(", "print ", "=", ":", "(", ")", "[", "]",
            "{", "}", '"', "'", "True", "False", "None", "pass", "break", "continue"
        ])
        is_indented = line.startswith((" ", "\t"))

        if looks_like_code or is_indented:
            code_lines.append(line)
            in_code = True
        elif in_code and (stripped.startswith("#") or is_indented or not stripped):
            code_lines.append(line)
        elif in_code:
            in_code = False

    result = "\n".join(code_lines).strip()
    if not result:
        for i, line in enumerate(lines):
            if line.strip().startswith(("import ", "from ", "def ", "class ")):
                result = "\n".join(lines[i:]).strip()
                break
    return result if result else text

# ── Post-process AI output (CRITICAL FIXES) ──
def post_process_ai_code(code: str) -> str:
    """
    يُصلح الأخطاء الشائعة التي ترتكبها النماذج الخارجية
    """
    # Fix 1: Remove def main() and main() calls
    code = re.sub(r'\ndef main\(\)?:\s*\n', '\n', code)
    code = re.sub(r'\nif __name__ == ["\']__main__["\']:\s*\n', '\n', code)
    code = re.sub(r'\nmain\(\)\s*\n', '\n', code)

    # Fix 2: Remove st.title, st.write, st.header that add demo text
    code = re.sub(r'\nst\.title\([^)]+\)\s*\n', '\n', code)
    code = re.sub(r'\nst\.write\([^)]+\)\s*\n', '\n', code)
    code = re.sub(r'\nst\.header\([^)]+\)\s*\n', '\n', code)
    code = re.sub(r'\nst\.subheader\([^)]+\)\s*\n', '\n', code)
    code = re.sub(r'\nst\.markdown\([^)]+\)\s*\n', '\n', code)

    # Fix 3: Fix inject_dynamic_css(css="""...""") → inject_dynamic_css("""...""")
    code = re.sub(r'inject_dynamic_css\(css=', 'inject_dynamic_css(', code)

    # Fix 4: Remove empty lines at start/end
    code = code.strip()

    return code

# ── Auto-wrap CSS if needed ──
def auto_wrap_css_if_needed(code: str) -> str:
    code_stripped = code.strip()
    is_raw_css = (
        "{" in code_stripped and "}" in code_stripped and
        any(prop in code_stripped.lower() for prop in [
            "background", "color", "font", "margin", "padding",
            "border", "width", "height", "display", "position",
            "flex", "grid", "opacity", "transform", "animation"
        ])
    )
    has_st_markdown = "st.markdown" in code_stripped and "unsafe_allow_html" in code_stripped
    has_injector = "inject_dynamic_css" in code_stripped

    if is_raw_css and not (has_st_markdown or has_injector):
        clean_css = code_stripped.strip('"').strip("'").strip("`")
        return f'''import streamlit as st
from injector_dz_v3 import inject_dynamic_css

inject_dynamic_css("""
{clean_css}
""")
'''
    return code

# ── Validate syntax ──
def validate_python_code(code: str) -> Dict:
    try:
        pyast.parse(code)
        return {"valid": True, "error": ""}
    except SyntaxError as e:
        return {"valid": False, "error": f"Line {e.lineno}: {e.msg}"}

# ── Generate code (v25.8: CSS أو صفحة/أداة كاملة + فحص أمان + إعادة محاولة تلقائية) ──
CSS_SYSTEM = """You are a CSS-only code generator for DZ-RetroFit.
Your output is ONLY the CSS injection code. NOTHING ELSE.

@@REF@@

FORBIDDEN:
1. NEVER add st.title(), st.write(), st.header(), st.markdown() for text display.
2. NEVER add def main(), if __name__, or any function wrappers.
3. NEVER add sample text, explanations, comments or markdown fences.
4. NEVER use parameter names like css=... — positional argument only.
5. NEVER use @import, url(http...), javascript: or <script>.

REQUIRED — output exactly this format (CSS may have many rules):
import streamlit as st
from injector_dz_v3 import inject_dynamic_css
inject_dynamic_css(\"\"\"
[data-testid="stAppViewContainer"] { background-color: #COLOR !important; }
\"\"\")

Generate ONLY the code."""

MODULE_SYSTEM = """You write ONE small Streamlit page module for DZ-RetroFit (Python).
OUTPUT: only Python code. No markdown fences. No explanations.

CONTRACT (the code is rejected automatically if it breaks any rule):
- Structure: imports, then MODULE_TITLE = "short Arabic title", then def render():
- Nothing may run at import time: no st.* calls and no function calls outside render().
- render() takes NO arguments and draws the whole page with Streamlit
  (st.markdown, st.number_input, st.selectbox, st.columns, st.dataframe, st.metric ...).
- Use unique widget keys that start with "gen_".
- UI text in Arabic. Maximum 120 lines. Self-contained: compute only from the user's inputs.

ALLOWED IMPORTS ONLY: streamlit, pandas, numpy, math, json, re, datetime, time, random,
statistics, decimal, fractions, collections, itertools, functools, typing, textwrap, string,
matplotlib.pyplot

FORBIDDEN: open, exec, eval, compile, getattr/setattr, type, os, sys, subprocess, requests,
urllib, socket, pickle, any name/attribute starting with underscore, "while" loops,
file read/write (read_csv, to_csv, savefig, np.save, np.load ...), st.secrets,
st.components, st.set_page_config, network access, database access."""


def _call_llm(messages: List[Dict], model_key: str) -> str:
    """نقطة الاتصال الوحيدة بالنماذج. (لم تُربط بـ llm_hub_dz بعد — الملف لم يُرفع.)"""
    if model_key == "kimi":
        return query_kimi(messages)
    model_id = OPENROUTER_MODELS.get(model_key, "openai/gpt-4o-mini")
    return query_openrouter(messages, model_id)


def _clean_generated(raw: str, kind: str) -> str:
    clean = extract_python_code(raw)
    if kind == "css":
        clean = auto_wrap_css_if_needed(clean)
        clean = post_process_ai_code(clean)
    else:
        clean = clean.strip()
    return clean


def generate_code_with_model(prompt: str, model_key: str, kind: str = "css") -> str:
    """kind: 'css' (تعديل مظهر) أو 'module' (صفحة/أداة جديدة). يعيد الكود أو نصاً يبدأ بـ ERROR."""
    kind = "module" if kind == "module" else "css"
    processed_prompt = translate_arabic_prompt(prompt) if model_key == "deepseek" else prompt
    system_msg = (MODULE_SYSTEM if kind == "module"
                  else CSS_SYSTEM.replace("@@REF@@", CSS_SELECTOR_REFERENCE))
    messages = [
        {"role": "system", "content": system_msg},
        {"role": "user", "content": f"Generate ONLY code. No text. No explanations.\n\n{processed_prompt}"},
    ]

    raw = _call_llm(messages, model_key)
    if raw.startswith("ERROR"):
        return raw
    clean = _clean_generated(raw, kind)

    # فحص الأمان — إن فشل نعيد المحاولة مرة واحدة مع إخبار النموذج بالمخالفات
    chk = check_code_safety(clean, kind)
    if not chk["safe"]:
        fb = "Your code was rejected automatically for these reasons:\n- " + "\n- ".join(chk["issues"][:6]) + \
             "\nRewrite it fixing ALL of them and obey the contract exactly. Output ONLY code."
        raw2 = _call_llm(messages + [{"role": "assistant", "content": raw},
                                     {"role": "user", "content": fb}], model_key)
        if not raw2.startswith("ERROR"):
            clean2 = _clean_generated(raw2, kind)
            if check_code_safety(clean2, kind)["safe"] or len(check_code_safety(clean2, kind)["issues"]) < len(chk["issues"]):
                clean = clean2

    if len(clean) < 20:
        return "ERROR: AI returned empty or invalid code. Try DZ-AI (GPT-4o-mini)."
    return clean


# ── Safe install ──
def _base_dir() -> str:
    home = os.path.expanduser("~")
    desktop = os.path.join(home, "Desktop")
    if os.path.exists(desktop) and os.path.isdir(desktop):
        return os.path.join(desktop, "karami_vault_files")
    return os.path.join(home, "karami_vault_files")


def _clean_filename(name: str) -> str:
    name = os.path.basename(str(name))
    name = re.sub(r"[^A-Za-z0-9_.\-]", "_", name)
    if not name.endswith(".py"):
        name += ".py"
    return name


def safe_install_code(code: str, filename: str, request_text: str, model_key: str = "unknown",
                      kind: str = "auto") -> Dict:
    gen_dir = os.path.join(_base_dir(), "generated_modules")
    os.makedirs(gen_dir, exist_ok=True)
    filename = _clean_filename(filename)
    filepath = os.path.join(gen_dir, filename)

    chk = check_code_safety(code, kind)
    if not chk["safe"]:
        return {"success": False, "path": "",
                "error": "فحص الأمان رفض الكود: " + " | ".join(chk["issues"][:3])}

    # سطر واحد فقط في الترويسة — لا يمكن لنص الطلب أن "يهرب" من التعليق ويحقن كوداً
    req_one_line = re.sub(r"\s+", " ", str(request_text))[:200]
    try:
        header = (f"# Auto-generated by DZ-AI\n# Date: {datetime.now().isoformat()}\n"
                  f"# Request: {req_one_line}\n# Model: {model_key}\n# Kind: {chk['kind']}\n\n")
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(header)
            f.write(code)
        return {"success": True, "path": filepath, "filename": filename,
                "size": os.path.getsize(filepath), "dir": gen_dir, "kind": chk["kind"]}
    except Exception as e:
        return {"success": False, "error": str(e), "path": ""}


# ── Get generated modules dir ──
def get_generated_modules_dir() -> str:
    gen_dir = os.path.join(_base_dir(), "generated_modules")
    os.makedirs(gen_dir, exist_ok=True)
    return gen_dir


# ── Delete module ──
def delete_generated_module(filename: str) -> bool:
    filepath = os.path.join(get_generated_modules_dir(), os.path.basename(filename))
    if os.path.exists(filepath):
        os.remove(filepath)
        return True
    return False



# ── AI Chat Assistant ──
def render_sovereign_ai_assistant_box():
    st.markdown("""
    <div style="text-align:center; padding:10px 0 20px 0;">
        <div style="font-size:3.5rem;">🧠</div>
        <h1 style="font-size:2rem;">DZ-AI-Orchestrator v20.0</h1>
        <p style="color:#8B949E;">GPT-4 • Claude • Llama • DeepSeek • 🌙 Kimi</p>
    </div>
    """, unsafe_allow_html=True)

    has_or = bool(get_api_key())
    has_kimi = bool(get_kimi_key())
    c1, c2 = st.columns(2)
    with c1:
        st.success("✅ OpenRouter") if has_or else st.error("❌ OpenRouter — أضف المفتاح في .env")
    with c2:
        st.success("✅ Kimi") if has_kimi else st.info("ℹ️ Kimi — أضف KIMI_API_KEY")

    model_options = {
        "🧠 DZ-AI (GPT-4o-mini) — سريع ودقيق": "dz-ai",
        "🧠 GPT-4o (OpenRouter)": "gpt4o",
        "🎯 Claude 3.5 Sonnet (OpenRouter)": "claude",
        "🦙 Llama 3.1 70B (OpenRouter — مجاني)": "llama",
        "🔥 DeepSeek V3 (OpenRouter — English only)": "deepseek",
        "🌙 Kimi v1-8k (Moonshot)": "kimi",
    }

    col1, col2 = st.columns([3, 1])
    with col1:
        selected = st.selectbox("اختر النموذج:", list(model_options.keys()), key="ai_model")
    with col2:
        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("🗑️ مسح المحادثة", key="clear_chat"):
            st.session_state["chat_messages"] = []
            st.rerun()

    model_key = model_options[selected]

    if "chat_messages" not in st.session_state:
        st.session_state["chat_messages"] = []

    for msg in st.session_state["chat_messages"]:
        if msg["role"] == "user":
            st.markdown(f'''<div class="dz-chat-user"><b style="color:#FFD700;">👤 أنت:</b><br>{msg["content"]}</div>''', unsafe_allow_html=True)
        else:
            st.markdown(f'''<div class="dz-chat-ai"><b style="color:#3FB950;">🤖 DZ-AI:</b><br>{msg["content"]}</div>''', unsafe_allow_html=True)

    query_txt = st.text_input("💡 اكتب سؤالك:", placeholder="مثال: دراسة جدوى مصنع أثاث في الجلفة...", key="ai_query")

    if query_txt and st.button("🚀 إرسال", key="ai_send"):
        st.session_state["chat_messages"].append({"role": "user", "content": query_txt})
        system_prompt = """أنت DZ-AI-Orchestrator، مستشار DZ-RetroFit (حاضنة أعمال جامعة الجلفة — القرار 1275).
أجب بالعربية. كن دقيقاً وتقنياً."""
        messages = [{"role": "system", "content": system_prompt}]
        for m in st.session_state["chat_messages"][-10:]:
            messages.append(m)

        with st.spinner("⏳ جاري الاتصال..."):
            if model_key == "kimi":
                response = query_kimi(messages)
            else:
                model_id = OPENROUTER_MODELS.get(model_key, "openai/gpt-4o-mini")
                response = query_openrouter(messages, model_id)

        st.session_state["chat_messages"].append({"role": "assistant", "content": response})
        try:
            from database_dz_v3 import add_chat_message
            add_chat_message("user", query_txt, model_key)
            add_chat_message("assistant", response, model_key)
        except:
            pass
        st.rerun()

    with st.expander("💡 أمثلة"):
        for ex in ["دراسة جدوى مصنع أثاث", "تسويق قوالب حديدية", "تسجيل براءة INAPI", "عقد ذكي لـ 100 كرسي"]:
            if st.button(f"📝 {ex}", key=f"ex_{hash(ex)}"):
                st.session_state["chat_messages"].append({"role": "user", "content": ex})
                st.rerun()

# ── AI Self-Modification Panel (v25.8) ──
_GEN_KEYS = ["gen_code", "gen_filename", "gen_request", "gen_model_key", "gen_kind", "install_status"]


def _reset_gen_state():
    for k in _GEN_KEYS:
        st.session_state[k] = {} if k == "install_status" else ""


def _read_installed(fpath: str) -> Dict:
    try:
        with open(fpath, "r", encoding="utf-8") as f:
            return check_code_safety(f.read())
    except Exception as e:
        return {"safe": False, "issues": [str(e)], "kind": "?"}


def render_ai_self_modification_panel():
    st.markdown("### 🔧 AI Self-Modification | تعديل المنصة بالذكاء الاصطناعي")
    st.warning("⚠️ تجريبية — كل كود يمرّ بفحص أمان آلي قبل المعاينة والتثبيت، لكن راجعه بعينك أيضاً.")

    for key in _GEN_KEYS:
        if key not in st.session_state:
            st.session_state[key] = {} if key == "install_status" else ""

    st.markdown("#### 1️⃣ ماذا تريد؟")
    kind_label = st.radio("نوع التعديل:", [
        "🎨 تغيير مظهر المنصة (ألوان/خلفيات/أزرار) — CSS",
        "🧩 إضافة صفحة/أداة جديدة (حاسبة، جدول، نموذج...) — تظهر في القائمة الجانبية",
    ], key="gen_kind_radio")
    kind = "css" if kind_label.startswith("🎨") else "module"

    coder_models = {
        "🧠 DZ-AI (GPT-4o-mini) — موصى به بشدة": "dz-ai",
        "🎯 Claude 3.5 Sonnet — الأفضل للأدوات المعقدة": "claude",
        "🦙 Llama 3.1 70B (مجاني — قد يُضيف نصوصاً زائدة)": "llama",
        "🔥 DeepSeek V3 (English only)": "deepseek",
    }
    selected_coder = st.selectbox("النموذج:", list(coder_models.keys()), key="coder_model")
    coder_key = coder_models[selected_coder]

    st.markdown("#### 2️⃣ اصف التعديل")
    mod_request = st.text_area(
        "📝 وصف التعديل:",
        placeholder=("مثال: خلفية بيضاء للمنصة..." if kind == "css"
                     else "مثال: حاسبة تكلفة الخرسانة: أدخل الطول والعرض والسماكة والسعر فتظهر الكمية والتكلفة"),
        key="mod_request", height=100)

    col_gen, col_reset = st.columns([1, 4])
    with col_gen:
        gen_clicked = st.button("🤖 ولّد الكود", key="gen_code_btn", type="primary")
    with col_reset:
        if st.button("🗑️ مسح", key="clear_gen_btn"):
            _reset_gen_state()
            st.rerun()

    if gen_clicked and mod_request.strip():
        with st.spinner("⏳ جاري التوليد والفحص..."):
            generated = generate_code_with_model(mod_request, coder_key, kind)
        if generated.startswith("ERROR"):
            st.error(f"❌ {generated}")
            st.info("💡 جرّب نموذج **DZ-AI (GPT-4o-mini)** — هو الأكثر موثوقية.")
        else:
            st.session_state["gen_code"] = generated
            st.session_state["gen_request"] = mod_request
            st.session_state["gen_model_key"] = coder_key
            st.session_state["gen_kind"] = kind
            st.session_state["gen_filename"] = f"auto_module_{datetime.now().strftime('%Y%m%d_%H%M%S')}.py"
            st.session_state["install_status"] = {}
            st.rerun()

    if st.session_state["gen_code"]:
        code = st.session_state["gen_code"]
        gkind = st.session_state["gen_kind"] or "css"
        st.markdown("---")
        st.markdown("#### 3️⃣ مراجعة الكود وفحص الأمان")

        chk = check_code_safety(code, gkind)
        if chk["safe"]:
            st.success(f"✅ اجتاز فحص الأمان (النوع: {'صفحة/أداة' if chk['kind'] == 'module' else 'CSS'})")
        else:
            st.error("⛔ رفض فحص الأمان هذا الكود — لا معاينة ولا تثبيت:")
            for issue in chk["issues"][:8]:
                st.markdown(f"- {issue}")
            st.info("💡 غيّر الوصف أو جرّب نموذجاً آخر. النظام يعيد المحاولة مرة واحدة تلقائياً.")
        st.code(code, language="python")

        st.markdown("---")
        st.markdown("#### 🖥️ معاينة حية (في بيئة مقيَّدة)")
        preview_active = st.toggle("▶️ تشغيل المعاينة", key="preview_toggle", value=False,
                                   disabled=not chk["safe"])
        if preview_active and chk["safe"]:
            st.info("🖥️ المعاينة أدناه — إن لم تعجبك أطفئ التبديل. (تعديل CSS يمسّ الصفحة كلها أثناء المعاينة)")
            with st.container(border=True):
                try:
                    ns = run_restricted(code, "dz_preview")
                    if chk["kind"] == "module":
                        ns["render"]()
                except Exception as e:
                    st.error(f"❌ خطأ في المعاينة: {type(e).__name__}: {e}")
            st.markdown("---")

        st.markdown("#### 4️⃣ تثبيت التعديل")
        col_install, col_save, col_cancel = st.columns(3)
        with col_install:
            if st.button("🔒 تثبيت ذكي", key="smart_install", type="primary",
                         use_container_width=True, disabled=not chk["safe"]):
                result = safe_install_code(code, st.session_state["gen_filename"],
                                           st.session_state["gen_request"],
                                           st.session_state.get("gen_model_key", "unknown"), gkind)
                st.session_state["install_status"] = result
                if result["success"]:
                    st.success(f"✅ تم التثبيت: `{result['filename']}` — {result['size']:,} بايت\n\n"
                               f"🔄 أعد تحميل الصفحة (F5)."
                               + (" ستجد الصفحة الجديدة في آخر القائمة الجانبية." if result["kind"] == "module" else ""))
                else:
                    st.error(f"❌ فشل: {result['error']}")
        with col_save:
            if st.button("💾 حفظ كمسودة", key="save_draft", use_container_width=True, disabled=not chk["safe"]):
                draft_name = st.session_state["gen_filename"].replace(".py", "_draft.py")
                result = safe_install_code(code, draft_name, st.session_state["gen_request"],
                                           st.session_state.get("gen_model_key", "unknown"), gkind)
                if result["success"]:
                    st.info(f"💾 مسودة: `{result['filename']}` (لا تُحمَّل عند التشغيل)")
                else:
                    st.error(f"❌ فشل: {result['error']}")
        with col_cancel:
            if st.button("❌ إلغاء", key="cancel_install", use_container_width=True):
                _reset_gen_state()
                st.rerun()

    st.write("---")
    st.markdown("#### 📁 سجل الوحدات")
    gen_dir = get_generated_modules_dir()
    files = sorted([f for f in os.listdir(gen_dir) if f.endswith(".py")], reverse=True)
    if not files:
        st.info("لا توجد وحدات مولدة بعد.")
    for f in files[:20]:
        fpath = os.path.join(gen_dir, f)
        info = _read_installed(fpath)
        if "_draft" in f:
            badge = "🟡 مسودة (غير مُحمَّلة)"
        elif info["safe"]:
            badge = "🟢 نشطة — " + ("صفحة" if info["kind"] == "module" else "CSS")
        else:
            badge = "⛔ محجوبة بفحص الأمان"
        col_f, col_del = st.columns([4, 1])
        with col_f:
            st.markdown(f"• `{f}` — {os.path.getsize(fpath):,} بايت — {badge}")
        with col_del:
            if st.button("🗑️ حذف", key=f"del_{f}"):
                if delete_generated_module(f):
                    st.success(f"✅ تم حذف `{f}`")
                    time.sleep(0.5)
                    st.rerun()
                else:
                    st.error("❌ فشل الحذف")
