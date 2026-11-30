# -*- coding: utf-8 -*-
# _run_all_checks.py — تجميع الفحوص: py_compile لكل ملف + تشغيل كل الاختبارات
import os
import py_compile
import subprocess
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable

print("=" * 70)
print("1) py_compile لكل ملفات *.py")
print("=" * 70)
skip_prefixes = ("_test_",)
bad = []
count = 0
for name in sorted(os.listdir(BASE)):
    if not name.endswith(".py"):
        continue
    count += 1
    try:
        py_compile.compile(os.path.join(BASE, name), doraise=True)
    except Exception as exc:
        bad.append(f"{name}: {exc}")
if bad:
    print("FAILED:")
    for b in bad:
        print("  " + b)
    print("ALL_PY_COMPILE_FAILED")
    sys.exit(1)
print(f"ALL_PY_COMPILE_OK ({count} ملفاً)")

tests = [
    "_test_consultancy.py",
    "_test_study_pdf.py",
    "_test_legal_ops.py",
    "_test_legal_pages.py",
    "_test_pdf_arabic.py",
    "_test_legal_truth.py",
    "_test_auth.py",
    "_test_billing.py",
    "_test_quota_guard.py",
    "_test_llm_hub.py",
    "_test_investors.py",
    "_test_dxf.py",
]

print()
print("=" * 70)
print("2) تشغيل الاختبارات")
print("=" * 70)
results = []
env = dict(os.environ)
env["PYTHONIOENCODING"] = "utf-8"
env["PYTHONUTF8"] = "1"
for t in tests:
    path = os.path.join(BASE, t)
    if not os.path.exists(path):
        results.append((t, "MISSING", ""))
        continue
    proc = subprocess.run([PY, path], capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env=env, cwd=BASE)
    out = (proc.stdout or "") + (proc.stderr or "")
    last = ""
    for line in reversed(out.strip().splitlines()):
        if line.strip():
            last = line.strip()
            break
    status = "OK" if proc.returncode == 0 else "FAILED"
    results.append((t, status, last))

print()
for t, status, last in results:
    marker = "✅" if status == "OK" else "❌"
    print(f"{marker} {t:<26} {status:<7} {last[:70]}")

fails = [r for r in results if r[1] != "OK"]
print()
if fails:
    print("SOME_TESTS_FAILED")
    sys.exit(1)
print("ALL_TESTS_GREEN")
