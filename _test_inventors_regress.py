# -*- coding: utf-8 -*-
"""انحدار: هل قسم «منصة المخترعين» ما زال يعمل بعد ربط INAPI الحقيقي؟"""
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from streamlit.testing.v1 import AppTest

APP = r"""
import sys
sys.path.insert(0, r"C:\Users\idris\Desktop\DZ-RetroFit")
import streamlit as st
st.set_page_config(page_title="t", layout="wide")
from ui_inventors import render_inventors
render_inventors()
"""

at = AppTest.from_string(APP, default_timeout=180)
at.run()
print("استثناءات:", len(at.exception))
for e in at.exception:
    print("  ❌", str(e.value)[:400])
print("markdown:", len(at.markdown), "| tabs:", len(at.tabs) if hasattr(at, "tabs") else "?",
      "| text_input:", len(at.text_input), "| buttons:", len(at.button))
print("عناوين الأزرار:", [b.label for b in at.button][:8])
print("عناوين التبويبات:", [t.label for t in at.tabs][:6] if hasattr(at, "tabs") else "—")
