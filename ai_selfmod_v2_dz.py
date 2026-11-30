# -*- coding: utf-8 -*-
# ai_selfmod_v2_dz.py — DZ-RetroFit v25.8 — التعديل الذاتي بالذكاء الاصطناعي (الإصدار 2)
# الجديد: يولّد (1) تغيير مظهر CSS  أو  (2) صفحة/أداة كاملة تظهر في القائمة الجانبية 🧩
# الأمان: كل كود يمرّ على فاحص AST (يمنع الملفات/الشبكة/النظام/eval/exec) قبل المعاينة والتثبيت والتحميل،
#         والمعاينة تعمل ببيئة مقيّدة. ⚠️ هذه طبقة حماية قوية لكنها ليست عزلاً كاملاً — راجع الكود قبل التثبيت.
import ast
import os
import re
import importlib.util
from datetime import datetime
from typing import Dict, List, Optional, Tuple

try:
    import llm_hub_dz as hub
except Exception:
    hub = None

# ═══════════════════════════════════════════════════════════════
# 1) سياسة الأمان
# ═══════════════════════════════════════════════════════════════
ALLOWED_ROOTS = {"streamlit", "math", "json", "re", "datetime", "random", "statistics", "collections",
                 "itertools", "functools", "decimal", "textwrap", "string", "typing", "dataclasses",
                 "calendar", "html", "pandas", "numpy"}
DB_READ_FUNCS = {"get_products", "get_orders", "get_order", "get_order_timeline", "get_stats",
                 "get_financial_summary", "get_inapi_history", "get_reservations"}
INJECTOR_FUNCS = {"inject_dynamic_css", "set_background_color", "set_text_color", "set_accent_color",
                  "hide_sidebar_arrows", "apply_full_theme"}
BLOCKED_NAMES = {"exec", "eval", "compile", "open", "__import__", "input", "globals", "locals", "vars",
                 "getattr", "setattr", "delattr", "breakpoint", "exit", "quit", "help", "memoryview"}
BLOCKED_ATTRS = {"system", "popen", "remove", "unlink", "rmdir", "rename", "mkdir", "makedirs", "write_text",
                 "write_bytes", "open", "urlopen", "load", "loadtxt", "genfromtxt", "fromfile", "save",
                 "savez", "tofile", "to_csv", "to_pickle", "to_excel", "to_parquet", "to_sql", "to_json",
                 "to_html", "to_feather", "to_hdf", "to_clipboard", "set_page_config", "secrets",
                 "__import__"}
MAX_CODE_BYTES = 30_000


def _const_ok(node: ast.AST) -> bool:
    try:
        ast.literal_eval(node)
        return True
    except Exception:
        return False


def check_code_safety(code: str, kind: str = "css") -> Dict:
    """يفحص الكود قبل أي تشغيل. kind = 'css' | 'page'. يعيد {"ok", "errors", "warnings"}."""
    errors: List[str] = []
    warnings: List[str] = []
    if len(code.encode("utf-8")) > MAX_CODE_BYTES:
        return {"ok": False, "errors": [f"الكود أطول من {MAX_CODE_BYTES // 1000} ألف بايت"], "warnings": []}
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return {"ok": False, "errors": [f"خطأ Syntax في السطر {e.lineno}: {e.msg}"], "warnings": []}

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name.split(".")[0] not in ALLOWED_ROOTS:
                    errors.append(f"استيراد ممنوع: {a.name}")
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            names = {a.name for a in node.names}
            if node.level:
                errors.append("الاستيراد النسبي ممنوع")
            elif mod == "injector_dz_v3":
                bad = names - INJECTOR_FUNCS
                if bad:
                    errors.append(f"دوال غير مسموحة من injector_dz_v3: {', '.join(sorted(bad))}")
            elif mod == "database_dz_v3":
                bad = names - DB_READ_FUNCS
                if bad:
                    errors.append(f"قاعدة البيانات للقراءة فقط — ممنوع: {', '.join(sorted(bad))}")
            elif mod.split(".")[0] not in ALLOWED_ROOTS:
                errors.append(f"استيراد ممنوع: {mod}")
        elif isinstance(node, ast.Name):
            if node.id in BLOCKED_NAMES:
                errors.append(f"استدعاء ممنوع: {node.id}")
        elif isinstance(node, ast.Attribute):
            if node.attr.startswith("__"):
                errors.append(f"الوصول لخاصية داخلية ممنوع: {node.attr}")
            elif node.attr in BLOCKED_ATTRS or node.attr.startswith("read_"):
                errors.append(f"عملية ممنوعة (ملفات/نظام): .{node.attr}")
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            if re.search(r"__\w+__", node.value):
                errors.append("نص يحتوي على اسم داخلي (__x__) — ممنوع")
        elif isinstance(node, ast.While):
            if isinstance(node.test, ast.Constant) and node.test.value is True and \
                    not any(isinstance(n, ast.Break) for n in ast.walk(node)):
                errors.append("حلقة while True بلا break — ستجمّد المنصة")
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            warnings.append("استخدام global/nonlocal — تأكد أنه ضروري")

    if kind == "page":
        has_render, has_title = False, False
        for n in tree.body:
            if isinstance(n, ast.FunctionDef) and n.name == "render":
                a = n.args
                required = len(a.args) - len(a.defaults) + sum(1 for d in a.kw_defaults if d is None)
                if required > 0 or a.vararg or a.kwarg:
                    errors.append("الدالة render() يجب ألا تطلب أي معاملات")
                has_render = True
            elif isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "TITLE" for t in n.targets):
                if isinstance(n.value, ast.Constant) and isinstance(n.value.value, str) and n.value.value.strip():
                    has_title = True
            if not isinstance(n, (ast.Import, ast.ImportFrom, ast.FunctionDef, ast.ClassDef, ast.Pass)):
                if isinstance(n, ast.Assign) and _const_ok(n.value):
                    continue
                if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant):   # docstring
                    continue
                errors.append("ممنوع تنفيذ كود أعلى الملف — ضعه كله داخل render()")
        if not has_render:
            errors.append("الصفحة تحتاج دالة render()")
        if not has_title:
            errors.append('الصفحة تحتاج سطر TITLE = "اسم الصفحة"')
        if len(code) > 20000:
            warnings.append("الصفحة طويلة — قد يصعب مراجعتها")
    else:
        if "inject_dynamic_css" not in code and "<style" not in code:
            warnings.append("لا يوجد حقن CSS واضح في الكود")

    return {"ok": not errors, "errors": sorted(set(errors)), "warnings": warnings}


def detect_kind(code: str) -> str:
    """وحدة صفحة (TITLE + render) أم CSS."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return "css"
    has_render = any(isinstance(n, ast.FunctionDef) and n.name == "render" for n in tree.body)
    has_title = any(isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "TITLE" for t in n.targets)
                    for n in tree.body)
    return "page" if (has_render and has_title) else "css"


# ═══════════════════════════════════════════════════════════════
# 2) تشغيل مقيّد (للمعاينة فقط)
# ═══════════════════════════════════════════════════════════════
def _safe_import(name, globals=None, locals=None, fromlist=(), level=0):
    root = name.split(".")[0]
    if level or (root not in ALLOWED_ROOTS and root not in ("injector_dz_v3", "database_dz_v3")):
        raise ImportError(f"الاستيراد ممنوع في المعاينة: {name}")
    return __import__(name, globals, locals, fromlist, level)


def _safe_builtins() -> Dict:
    import builtins
    names = ["abs", "all", "any", "bool", "dict", "enumerate", "filter", "float", "format", "int", "isinstance",
             "len", "list", "map", "max", "min", "range", "repr", "reversed", "round", "set", "sorted", "str",
             "sum", "tuple", "zip", "print", "divmod", "pow", "chr", "ord", "iter", "next", "slice", "hasattr",
             "object", "super", "property", "staticmethod", "classmethod", "type", "bytes", "frozenset",
             "Exception", "ValueError", "KeyError", "TypeError", "IndexError", "ZeroDivisionError",
             "AttributeError", "RuntimeError", "StopIteration", "True", "False", "None", "__build_class__"]
    b = {n: getattr(builtins, n) for n in names if hasattr(builtins, n)}
    b["__import__"] = _safe_import
    b["__name__"] = "dz_generated"
    return b


def run_restricted(code: str) -> Dict:
    """ينفّذ الكود ببيئة مقيّدة ويعيد فضاء الأسماء (لاستدعاء render منه). يرفع استثناء عند الخطأ."""
    ns = {"__builtins__": _safe_builtins(), "__name__": "dz_generated"}
    exec(compile(code, "<dz-generated>", "exec"), ns)
    return ns


# ═══════════════════════════════════════════════════════════════
# 3) التوليد بالذكاء الاصطناعي (عبر llm_hub — يعمل بالنماذج الحيّة)
# ═══════════════════════════════════════════════════════════════
try:
    from css_templates_dz import SELECTOR_REFERENCE as _SEL
except Exception:
    _SEL = ('Main background: [data-testid="stAppViewContainer"] | Sidebar: [data-testid="stSidebar"] | '
            'Buttons: .stButton > button | Inputs: .stTextInput input | Headings: h1,h2,h3 | '
            'Always use !important.')

CSS_SYSTEM = f"""You are a CSS-only code generator for DZ-RetroFit (a Streamlit app, RTL Arabic).
Output ONLY Python code in exactly this shape (no explanations, no markdown text):
import streamlit as st
from injector_dz_v3 import inject_dynamic_css
inject_dynamic_css(\"\"\"
<css rules here>
\"\"\")

{_SEL}
Rules: positional argument only; no st.title/st.write/def main; always use !important; keep it under 60 lines."""

PAGE_SYSTEM = """You write ONE Streamlit page module for DZ-RetroFit (Arabic UI, RTL). Output ONLY Python code.
REQUIRED SHAPE:
import streamlit as st
TITLE = "اسم قصير للصفحة"
def render():
    ...all UI code here...

STRICT RULES (code violating them is rejected automatically):
- Allowed imports ONLY: streamlit, math, json, re, datetime, random, statistics, collections, itertools,
  functools, decimal, textwrap, string, typing, dataclasses, calendar, html, pandas, numpy.
- Read-only database helpers are allowed: from database_dz_v3 import get_products, get_orders, get_stats,
  get_financial_summary, get_inapi_history, get_reservations   (products/orders are lists of dicts).
- NO file access, NO network, NO os/sys/subprocess, NO eval/exec/open/getattr, NO dunder names.
- NOTHING executes at top level except imports, constants and function definitions. All UI goes inside render().
- Do NOT call st.set_page_config. Give every widget a unique key starting with "gm_".
- Arabic labels, clear and simple; compute things in plain Python; keep it under 150 lines.
- If the user asks for something impossible under these rules, build the closest safe version."""


def extract_code(raw: str, kind: str = "css") -> str:
    text = (raw or "").strip()
    m = re.search(r"```python\s*(.*?)```", text, re.DOTALL | re.IGNORECASE) or \
        re.search(r"```\s*(.*?)```", text, re.DOTALL)
    code = m.group(1).strip() if m else text
    if not m:   # لا أسوار: ابدأ من أول سطر يشبه الكود
        lines = code.split("\n")
        for i, ln in enumerate(lines):
            if re.match(r"^(import |from |TITLE\s*=|def |class |#)", ln.strip()):
                code = "\n".join(lines[i:]).strip()
                break
    if kind == "css" and "streamlit" not in code and "{" in code and "}" in code:
        clean = code.strip('"').strip("'").strip("`")
        code = ('import streamlit as st\nfrom injector_dz_v3 import inject_dynamic_css\n\n'
                f'inject_dynamic_css("""\n{clean}\n""")\n')
    code = re.sub(r"inject_dynamic_css\(css=", "inject_dynamic_css(", code)
    return code


def generate_module(request: str, kind: str = "css", provider: Optional[str] = None,
                    model: Optional[str] = None) -> Dict:
    """يولّد الوحدة ويفحصها؛ إن رُفضت يعيد النموذج المحاولة مرة واحدة مع قائمة الأخطاء."""
    request = (request or "").strip()
    if len(request) < 4:
        return {"success": False, "error": "اكتب وصفاً أوضح للتعديل"}
    if hub is None:
        return {"success": False, "error": "ملف llm_hub_dz.py غير موجود"}
    system = CSS_SYSTEM if kind == "css" else PAGE_SYSTEM
    msgs = [{"role": "system", "content": system},
            {"role": "user", "content": f"User request (Arabic or English):\n{request}\n\nOutput ONLY the code."}]
    try:
        text, source, attempts = hub.chat_auto(msgs, provider, model, True, 0.2)
    except Exception as e:
        return {"success": False, "error": str(e)}
    code = extract_code(text, kind)
    chk = check_code_safety(code, kind)
    fixed = False
    if not chk["ok"]:
        msgs += [{"role": "assistant", "content": code},
                 {"role": "user", "content": "REJECTED by the automatic checker:\n- " + "\n- ".join(chk["errors"]) +
                  "\nReturn the corrected FULL code only, obeying all rules."}]
        try:
            text2, source2, _ = hub.chat_auto(msgs, provider, model, True, 0.1)
            code2 = extract_code(text2, kind)
            chk2 = check_code_safety(code2, kind)
            if chk2["ok"] or len(chk2["errors"]) < len(chk["errors"]):
                code, chk, source, fixed = code2, chk2, source2, True
        except Exception:
            pass
    if len(code.strip()) < 15:
        return {"success": False, "error": "النموذج لم يُرجع كوداً صالحاً — جرّب نموذجاً آخر"}
    return {"success": True, "code": code, "check": chk, "source": source,
            "attempts": attempts, "auto_fixed": fixed, "kind": kind}


# ═══════════════════════════════════════════════════════════════
# 4) التثبيت والتحميل
# ═══════════════════════════════════════════════════════════════
def default_gen_dir() -> str:
    """نفس المسار الذي يحمّل منه app_main (كان يختلف عن ai_core إن لم يوجد مجلد Desktop)."""
    d = os.path.join(os.path.expanduser("~"), "Desktop", "karami_vault_files", "generated_modules")
    os.makedirs(d, exist_ok=True)
    return d


def _slug(text: str) -> str:
    s = re.sub(r"[^A-Za-z0-9]+", "_", text).strip("_").lower()
    return s[:24] or "mod"


def install_module(code: str, kind: str, request: str, source: str, gen_dir: Optional[str] = None,
                   draft: bool = False) -> Dict:
    chk = check_code_safety(code, kind)
    if not chk["ok"]:
        return {"success": False, "error": "؛ ".join(chk["errors"])}
    gen_dir = gen_dir or default_gen_dir()
    os.makedirs(gen_dir, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    title = ""
    if kind == "page":
        m = re.search(r'TITLE\s*=\s*["\'](.+?)["\']', code)
        title = m.group(1) if m else ""
    base = f"page_{_slug(title)}_{ts}" if kind == "page" else f"auto_css_{ts}"
    filename = base + ("_draft" if draft else "") + ".py"
    header = ("# Auto-generated by DZ-AI Self-Modification v2\n"
              f"# Date: {datetime.now().isoformat()}\n# Kind: {kind}\n"
              f"# Model: {source}\n# Request: {' '.join(request.split())[:200]}\n\n")
    path = os.path.join(gen_dir, filename)
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(header + code)
    except Exception as e:
        return {"success": False, "error": str(e)}
    return {"success": True, "path": path, "filename": filename, "size": os.path.getsize(path),
            "dir": gen_dir, "title": title}


def delete_module(filename: str, gen_dir: Optional[str] = None) -> bool:
    gen_dir = gen_dir or default_gen_dir()
    path = os.path.join(gen_dir, os.path.basename(filename))      # basename: لا خروج من المجلد
    if os.path.isfile(path):
        os.remove(path)
        return True
    return False


def load_generated_modules(gen_dir: Optional[str] = None) -> Dict:
    """
    يحمّل الوحدات المثبتة بعد فحصها.
    يعيد {"css": [ملفات], "pages": {عنوان: render}, "blocked": [(ملف, سبب)], "failed": [(ملف, خطأ)]}
    المسودات (_draft) لا تُحمَّل أبداً (كان الإصدار القديم يحمّلها بالخطأ).
    """
    out = {"css": [], "pages": {}, "blocked": [], "failed": []}
    gen_dir = gen_dir or default_gen_dir()
    if not os.path.isdir(gen_dir):
        return out
    for fname in sorted(os.listdir(gen_dir)):
        if not fname.endswith(".py") or fname.startswith("__") or "_draft" in fname:
            continue
        fpath = os.path.join(gen_dir, fname)
        try:
            code = open(fpath, "r", encoding="utf-8-sig").read()
        except Exception as e:
            out["failed"].append((fname, str(e)))
            continue
        kind = detect_kind(code)
        chk = check_code_safety(code, kind)
        if not chk["ok"]:
            out["blocked"].append((fname, "؛ ".join(chk["errors"])[:200]))
            continue
        try:
            spec = importlib.util.spec_from_file_location(fname[:-3], fpath)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            if kind == "page":
                title = str(getattr(mod, "TITLE", fname)).strip()
                base, n = title, 2
                while title in out["pages"]:
                    title, n = f"{base} ({n})", n + 1
                out["pages"][title] = mod.render
            else:
                out["css"].append(fname)
        except Exception as e:
            out["failed"].append((fname, f"{type(e).__name__}: {e}"))
    return out
