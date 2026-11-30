# -*- coding: utf-8 -*-
"""اختبار الواجهة فعلياً: هل تُرسم لوحة INAPI داخل Streamlit بلا استثناء؟"""
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from streamlit.testing.v1 import AppTest

APP = r"""
import sys
sys.path.insert(0, r"C:\Users\idris\Desktop\DZ-RetroFit")
import streamlit as st
st.set_page_config(page_title="test", layout="wide")
import ui_inapi_dz
ui_inapi_dz.render_inapi_panel()
"""

print("=== 1) رسم اللوحة ===")
at = AppTest.from_string(APP, default_timeout=120)
at.run()
print("  استثناءات:", len(at.exception))
for e in at.exception:
    print("   ❌", e.value[:300] if hasattr(e, "value") else e)
print("  markdown:", len(at.markdown), "| buttons:", len(at.button),
      "| text_input:", len(at.text_input), "| selectbox:", len(at.selectbox))

print("\n=== 2) زر فحص الحالة ===")
btn = [b for b in at.button if "فحص حالة" in (b.label or "")]
if btn:
    btn[0].click().run()
    print("  استثناءات:", len(at.exception))
    print("  نجاح (success):", [s.value[:70] for s in at.success])
    print("  خطأ (error):", [s.value[:70] for s in at.error])
else:
    print("  ❌ زر فحص الحالة غير موجود")

print("\n=== 3) بحث حقيقي عبر النموذج ===")
ti = [t for t in at.text_input if t.key == "inapi_real_q"]
if ti:
    ti[0].set_value("ciment")
    # اضغط زر النموذج
    subs = [b for b in at.button if "ابحث في القاعدة" in (b.label or "")]
    print("  أزرار النموذج:", [b.label for b in at.button][:6])
    if subs:
        subs[0].click().run()
        print("  استثناءات:", len(at.exception))
        for e in at.exception:
            print("   ❌", str(e.value)[:300])
        print("  dataframes:", len(at.dataframe))
        print("  metrics:", [(m.label, m.value) for m in at.metric])
else:
    print("  ❌ حقل البحث غير موجود")

print("\n=== 4) اللوحة السريعة ===")
APP2 = r"""
import sys
sys.path.insert(0, r"C:\Users\idris\Desktop\DZ-RetroFit")
import streamlit as st
import ui_inapi_dz
ui_inapi_dz.render_inapi_quick()
"""
at2 = AppTest.from_string(APP2, default_timeout=120)
at2.run()
print("  استثناءات:", len(at2.exception))
for e in at2.exception:
    print("   ❌", str(e.value)[:300])
print("  text_input:", len(at2.text_input), "| buttons:", len(at2.button))

print("\n=== 5) الاستيراد داخل لوحة التحكم ===")
import py_compile
import inspect
import ui_admin_dashboard as AD

src = inspect.getsource(AD.render_inapi_smart_mod)
print("  الغلاف يستدعي ui_inapi_dz:", "ui_inapi_dz" in src)
print("  الدالة القديمة موجودة:", hasattr(AD, "_render_inapi_smart_mod_body"))
print("\nانتهى.")
