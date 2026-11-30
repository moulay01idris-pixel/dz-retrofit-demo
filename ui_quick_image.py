# -*- coding: utf-8 -*-
"""
واجهة توليد الصور السريعة — مؤقتة لحين بناء الأداة الكاملة
"""

import streamlit as st
import sys
from pathlib import Path

# إضافة مسار الأداة
sys.path.insert(0, r"D:\_private")

try:
    from quick_image_tool import QuickImageTool
    TOOL_AVAILABLE = True
except ImportError:
    TOOL_AVAILABLE = False


def render():
    """عرض واجهة التوليد السريع"""
    
    st.title("🎨 توليد صور سريع (مؤقت)")
    
    if not TOOL_AVAILABLE:
        st.error("❌ الأداة غير متوفرة في `D:\\_private\\quick_image_tool.py`")
        st.info("💡 تأكد أن الملف موجود في المسار الصحيح")
        return
    
    st.info("""
    ⚡ **أداة مؤقتة** — تعمل بمحركات مجانية بسيطة.
    
    **غداً:** نبني الأداة الكاملة (SDXL + LoRA + جودة عالية).
    
    **المحرك الحالي:** Pollinations (مجاني، بطيء قليلاً، جودة 75-85%)
    """)
    
    # الوصف
    description = st.text_area(
        "📝 صِف الصورة التي تريدها (بالعربية)",
        placeholder="مثال: قرد أحمر فوق شجرة على شاطئ البحر",
        height=100,
        key="quick_image_desc"
    )
    
    # المحرك
    engine = st.selectbox(
        "🔧 المحرك",
        ["pollinations", "huggingface"],
        help="pollinations: سريع، بدون تثبيت | huggingface: أبطأ، جودة أعلى (يحتاج gradio_client)"
    )
    
    # زر التوليد
    if st.button("🚀 ولّد الصورة", type="primary", use_container_width=True):
        if not description.strip():
            st.error("❌ الوصف فارغ")
            return
        
        with st.spinner(f"🎨 جارٍ التوليد عبر {engine}..."):
            try:
                # تهيئة الأداة
                tool = QuickImageTool(output_dir=r"D:\_private\outputs")
                
                # التوليد
                image_path = tool.generate(description.strip(), engine=engine)
                
                if image_path and Path(image_path).exists():
                    st.success(f"✅ تم التوليد بنجاح!")
                    
                    # عرض الصورة
                    st.image(image_path, use_container_width=True)
                    
                    # تحميل
                    with open(image_path, "rb") as f:
                        st.download_button(
                            "⬇️ حمّل الصورة",
                            f,
                            file_name=Path(image_path).name,
                            mime="image/png",
                            use_container_width=True
                        )
                    
                    # المسار
                    st.code(image_path, language=None)
                    
                else:
                    st.error("❌ فشل التوليد — جرّب محركاً آخر")
                    
            except ImportError as e:
                st.error(f"❌ خطأ في الاستيراد: {e}")
                if "gradio_client" in str(e):
                    st.warning("💡 المحرك huggingface يحتاج: `pip install gradio_client`")
            except Exception as e:
                st.error(f"❌ خطأ: {e}")
                st.exception(e)
    
    # تعليمات
    with st.expander("💡 كيف تعمل؟"):
        st.markdown("""
        **المحركات المتاحة:**
        
        1. **pollinations** (الافتراضي)
           - ✅ مجاني 100%
           - ✅ بدون مفتاح API
           - ✅ بدون حدود يومية
           - ⚠️ جودة 75-85%
           - ⏱️ 10-30 ثانية
        
        2. **huggingface** (FLUX Schnell)
           - ✅ مجاني
           - ✅ جودة 85-95%
           - ⚠️ يحتاج `gradio_client`
           - ⏱️ 20-60 ثانية
        
        **غداً:**
        - نبني محرك SDXL كامل
        - LoRA مُخصّص لمنصتك
        - جودة 90-98%
        - تحكّم كامل
        """)


if __name__ == "__main__":
    render()
