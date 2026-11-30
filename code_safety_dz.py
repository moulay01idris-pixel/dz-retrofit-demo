# code_safety_dz.py — DZ-RetroFit v25.8 — فحص أمان الكود المولَّد بالذكاء (AST) + منفّذ مقيَّد
# المشكلة: الكود المولَّد كان يُنفَّذ بـ exec وصلاحيات كاملة (معاينة + تحميل عند التشغيل).
# الحل: (1) فحص AST بقائمة بيضاء  (2) منفّذ بـ builtins محدودة واستيراد مقيَّد.
# تنبيه صريح: هذا تخفيف قوي للمخاطر وليس "صندوق رمل" كاملاً (بايثون لا يمنح عزلاً تاماً داخل نفس العملية).
import ast
import re
import builtins as _b
from typing import Dict, List

MAX_CODE_CHARS = 20000
MAX_CSS_CHARS = 8000

ALLOWED_MODULES = {
    "streamlit", "injector_dz_v3", "math", "json", "re", "datetime", "time", "random",
    "statistics", "decimal", "fractions", "collections", "itertools", "functools",
    "typing", "textwrap", "string", "pandas", "numpy", "matplotlib", "matplotlib.pyplot",
    "plotly", "plotly.express", "plotly.graph_objects",
}

FORBIDDEN_NAMES = {
    "exec", "eval", "compile", "open", "__import__", "globals", "locals", "vars", "dir",
    "getattr", "setattr", "delattr", "input", "breakpoint", "exit", "quit", "help",
    "memoryview", "type", "os", "sys", "subprocess", "shutil", "socket", "requests",
    "urllib", "importlib", "ctypes", "pickle", "marshal", "builtins", "io", "pathlib",
    "tempfile", "glob", "threading", "multiprocessing", "asyncio", "http", "ftplib",
    "smtplib", "webbrowser", "signal", "inspect", "gc", "code", "runpy", "platform",
}

FORBIDDEN_ATTRS = FORBIDDEN_NAMES | {
    # كتابة/قراءة ملفات
    "load", "loadtxt", "genfromtxt", "fromfile", "tofile", "save", "savez",
    "savez_compressed", "savetxt", "memmap", "savefig", "imsave", "imread",
    "to_csv", "to_excel", "to_pickle", "to_parquet", "to_feather", "to_hdf", "to_sql",
    "to_clipboard", "to_orc", "to_stata", "to_xml", "to_latex", "to_json", "to_html",
    "to_markdown", "query", "system", "popen", "remove", "unlink", "rmdir", "rmtree",
    "mkdir", "makedirs", "rename", "listdir", "walk", "scandir", "environ", "getenv",
    # ستريمليت الحساسة
    "secrets", "connection", "experimental_connection", "components", "runtime", "web",
    "set_page_config",
    # مسارات هروب شائعة
    "lib", "ctypeslib", "f2py", "testing", "distutils", "compat",
    "gi_frame", "gi_code", "cr_frame", "cr_code", "f_globals", "f_locals", "f_back",
    "f_builtins", "tb_frame", "tb_next", "co_code", "format_map",
}
FORBIDDEN_ATTR_PREFIXES = ("_", "read_", "print_")

_BAD_CSS = re.compile(r"@import|expression\s*\(|javascript:|behavior\s*:|<\s*script", re.I)
_BAD_URL = re.compile(r"url\s*\(\s*['\"]?\s*(?!data:image/)", re.I)
_BAD_HTML = re.compile(r"<\s*(iframe|img|link|object|embed|form|meta|base|svg)|on\w+\s*=", re.I)
_FORMAT_PRIVATE = re.compile(r"\{[^}]*\._")


class _Checker(ast.NodeVisitor):
    def __init__(self):
        self.issues: List[str] = []

    def add(self, node, msg):
        self.issues.append(f"سطر {getattr(node, 'lineno', '?')}: {msg}")

    @staticmethod
    def _bad_name(n: str) -> bool:
        return n in FORBIDDEN_ATTRS or n.startswith(FORBIDDEN_ATTR_PREFIXES)

    def visit_Import(self, node):
        for a in node.names:
            if a.name not in ALLOWED_MODULES:
                self.add(node, f"استيراد غير مسموح: {a.name}")

    def visit_ImportFrom(self, node):
        if node.level:
            self.add(node, "استيراد نسبي ممنوع")
            return
        mod = node.module or ""
        if mod not in ALLOWED_MODULES:
            self.add(node, f"استيراد غير مسموح: {mod}")
        for a in node.names:
            if a.name == "*":
                self.add(node, "import * ممنوع")
            elif self._bad_name(a.name):
                self.add(node, f"اسم ممنوع في الاستيراد: {a.name}")

    def visit_Name(self, node):
        n = node.id
        if n in FORBIDDEN_NAMES or (n.startswith("__") and n != "__name__"):
            self.add(node, f"اسم ممنوع: {n}")

    def visit_Attribute(self, node):
        if self._bad_name(node.attr):
            self.add(node, f"خاصية ممنوعة: .{node.attr}")
        self.generic_visit(node)

    def visit_Constant(self, node):
        v = node.value
        if isinstance(v, str):
            if "__" in v:
                self.add(node, "نص يحتوي __ (ممنوع)")
            elif _FORMAT_PRIVATE.search(v):
                self.add(node, "نص تنسيق يصل لخصائص خاصة")
        elif isinstance(v, (int, float)) and not isinstance(v, bool) and abs(v) > 10**8:
            self.add(node, f"رقم ضخم مشبوه ({v})")

    def visit_BinOp(self, node):
        l, r = node.left, node.right
        if (isinstance(l, ast.Constant) and isinstance(r, ast.Constant)
                and isinstance(l.value, int) and isinstance(r.value, int)
                and not isinstance(l.value, bool) and not isinstance(r.value, bool)):
            if isinstance(node.op, ast.Pow) and r.value > 64 and abs(l.value) > 1:
                self.add(node, "أُسّ ضخم مشبوه")
            elif isinstance(node.op, (ast.Pow, ast.Mult, ast.LShift)):
                try:
                    v = {ast.Pow: lambda a, b: a ** b, ast.Mult: lambda a, b: a * b,
                         ast.LShift: lambda a, b: a << min(b, 200)}[type(node.op)](l.value, r.value)
                    if abs(v) > 10**8:
                        self.add(node, f"ناتج عملية ضخم مشبوه ({v})")
                except Exception:
                    self.add(node, "عملية حسابية مشبوهة")
        self.generic_visit(node)

    def visit_While(self, node):
        self.add(node, "حلقات while ممنوعة (خطر تجمّد التطبيق)")

    def _no_async(self, node):
        self.add(node, "async/await/yield ممنوعة")

    visit_AsyncFunctionDef = visit_AsyncFor = visit_AsyncWith = visit_Await = _no_async
    visit_Yield = visit_YieldFrom = _no_async

    def visit_Call(self, node):
        f = node.func
        if isinstance(f, ast.Name) and f.id == "range":
            for a in node.args:
                if isinstance(a, ast.Constant) and isinstance(a.value, int) and a.value > 100000:
                    self.add(node, "range كبير جداً")
        self.generic_visit(node)


def _calls_outside_functions(stmt) -> bool:
    """هل في العبارة استدعاء يُنفَّذ وقت الاستيراد؟ (يتجاهل أجسام الدوال)"""
    if isinstance(stmt, (ast.FunctionDef, ast.Lambda)):
        return False
    if isinstance(stmt, ast.Call):
        return True
    return any(_calls_outside_functions(c) for c in ast.iter_child_nodes(stmt))


def _docstring(stmt) -> bool:
    return isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant) and isinstance(stmt.value.value, str)


def _check_css_string(s: str, issues: List[str], where: str):
    if len(s) > MAX_CSS_CHARS:
        issues.append(f"{where}: CSS أطول من {MAX_CSS_CHARS} حرفاً")
    if _BAD_CSS.search(s):
        issues.append(f"{where}: CSS يحتوي عنصراً ممنوعاً (@import/javascript/script/expression)")
    if _BAD_URL.search(s):
        issues.append(f"{where}: url() خارجي ممنوع (يسمح فقط data:image)")


def _check_structure(tree: ast.Module, kind: str, issues: List[str]):
    body = list(tree.body)
    if kind == "module":
        render = [s for s in body if isinstance(s, ast.FunctionDef) and s.name == "render"]
        if not render:
            issues.append("وحدة الصفحة يجب أن تعرّف def render():")
            return
        a = render[0].args
        if a.args or a.vararg or a.kwarg or a.kwonlyargs:
            issues.append("render() يجب ألا تأخذ معاملات")
        for s in body:
            if isinstance(s, (ast.Import, ast.ImportFrom, ast.FunctionDef, ast.ClassDef)) or _docstring(s):
                if isinstance(s, ast.ClassDef) and _calls_outside_functions(s):
                    issues.append(f"سطر {s.lineno}: استدعاء داخل class وقت الاستيراد")
                continue
            if isinstance(s, (ast.Assign, ast.AnnAssign)):
                if _calls_outside_functions(s):
                    issues.append(f"سطر {s.lineno}: ممنوع استدعاء دوال خارج render() (لا شيء يعمل وقت الاستيراد)")
                continue
            issues.append(f"سطر {getattr(s, 'lineno', '?')}: عبارة غير مسموحة خارج الدوال")
    else:  # css
        for s in body:
            if isinstance(s, (ast.Import, ast.ImportFrom)) or _docstring(s):
                continue
            ok = False
            if isinstance(s, ast.Expr) and isinstance(s.value, ast.Call):
                c = s.value
                fn = c.func
                if (isinstance(fn, ast.Name) and fn.id == "inject_dynamic_css" and len(c.args) == 1
                        and not c.keywords and isinstance(c.args[0], ast.Constant)
                        and isinstance(c.args[0].value, str)):
                    _check_css_string(c.args[0].value, issues, f"سطر {s.lineno}")
                    ok = True
                elif (isinstance(fn, ast.Attribute) and fn.attr == "markdown" and len(c.args) == 1
                      and isinstance(c.args[0], ast.Constant) and isinstance(c.args[0].value, str)):
                    txt = c.args[0].value
                    inner = re.sub(r"<style[^>]*>.*?</style>", "", txt, flags=re.S | re.I).strip()
                    if "<style" in txt.lower() and not inner and not _BAD_HTML.search(txt):
                        _check_css_string(txt, issues, f"سطر {s.lineno}")
                        ok = True
            if not ok:
                issues.append(f"سطر {getattr(s, 'lineno', '?')}: وضع CSS يسمح فقط بـ inject_dynamic_css(\"\"\"...\"\"\")")


def check_code_safety(code: str, kind: str = "auto") -> Dict:
    """يعيد {safe, issues, kind}. kind: css | module | auto"""
    issues: List[str] = []
    if not isinstance(code, str) or not code.strip():
        return {"safe": False, "issues": ["الكود فارغ"], "kind": kind}
    if len(code) > MAX_CODE_CHARS:
        return {"safe": False, "issues": [f"الكود أطول من {MAX_CODE_CHARS} حرفاً"], "kind": kind}
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return {"safe": False, "issues": [f"خطأ Syntax سطر {e.lineno}: {e.msg}"], "kind": kind}
    chk = _Checker()
    chk.visit(tree)
    issues += chk.issues
    has_render = any(isinstance(s, ast.FunctionDef) and s.name == "render" for s in tree.body)
    real_kind = "module" if has_render else "css"
    if kind in ("css", "module") and kind != real_kind:
        issues.append("نوع الكود لا يطابق المطلوب" + (" (لا توجد render)" if kind == "module" else " (توجد render)"))
    _check_structure(tree, kind if kind in ("css", "module") else real_kind, issues)
    return {"safe": not issues, "issues": issues, "kind": real_kind}


# ── منفّذ مقيَّد ──
_SAFE_NAMES = [
    "abs", "all", "any", "bool", "dict", "enumerate", "filter", "float", "int", "len", "list",
    "map", "max", "min", "range", "reversed", "round", "set", "sorted", "str", "sum", "tuple",
    "zip", "isinstance", "issubclass", "print", "repr", "divmod", "pow", "chr", "ord", "hex",
    "bin", "oct", "format", "slice", "frozenset", "callable", "iter", "next", "object",
    "property", "staticmethod", "classmethod", "super", "bytes", "hash", "ascii", "complex",
    "Exception", "ValueError", "KeyError", "TypeError", "IndexError", "ZeroDivisionError",
    "RuntimeError", "StopIteration", "AttributeError", "NotImplementedError", "ArithmeticError",
    "LookupError", "OverflowError", "AssertionError",
]


def _safe_import(name, globals=None, locals=None, fromlist=(), level=0):
    if level != 0 or name not in ALLOWED_MODULES:
        raise ImportError(f"الاستيراد غير مسموح: {name}")
    return _b.__import__(name, globals, locals, fromlist, level)


def make_safe_builtins() -> Dict:
    sb = {n: getattr(_b, n) for n in _SAFE_NAMES if hasattr(_b, n)}
    sb["__import__"] = _safe_import
    sb["__build_class__"] = _b.__build_class__
    sb["__name__"] = "dz_generated"
    return sb


def run_restricted(code: str, name: str = "dz_generated") -> Dict:
    """ينفّذ الكود (بعد check_code_safety) ويعيد فضاء الأسماء. يرفع استثناء إن كان غير آمن."""
    chk = check_code_safety(code)
    if not chk["safe"]:
        raise PermissionError("رُفض الكود: " + " | ".join(chk["issues"][:3]))
    ns = {"__builtins__": make_safe_builtins(), "__name__": name}
    exec(compile(code, name, "exec"), ns)
    return ns
