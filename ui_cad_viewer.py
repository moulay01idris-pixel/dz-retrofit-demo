# ui_cad_viewer.py — DZ-RetroFit v20.1 — CAD Viewer Interface
import streamlit as st
import os
import modules_dz_v3 as dz

def render_cad_viewer(VAULT_DIR):
    st.markdown("""
    <div style="text-align:center; padding:10px 0 20px 0;">
        <div style="font-size:3.5rem;">📐</div>
        <h1 style="font-size:2rem;">CAD Viewer | عارض النماذج الهندسية</h1>
        <p style="color:#8B949E;">عرض ملفات STEP/STL مباشرة في المتصفح بدون برامج خارجية</p>
    </div>
    """, unsafe_allow_html=True)

    st.info("💡 يمكنك عرض نماذج ثلاثية الأبعاد مباشرة هنا. الصق رابط ملف STL/STEP أو ارفع ملفاً.")

    viewer_tab = st.tabs(["🔗 رابط خارجي", "📎 رفع ملف", "🖼️ معاينة Tripo3D"])

    with viewer_tab[0]:
        stl_url = st.text_input("أدخل رابط ملف STL/STEP:", placeholder="https://example.com/model.stl", key="stl_url")
        if stl_url:
            html_viewer = dz.generate_cad_viewer_html(stl_url)
            st.markdown(html_viewer, unsafe_allow_html=True)

    with viewer_tab[1]:
        uploaded_cad = st.file_uploader("ارفع ملف STL أو STEP:", type=["stl", "step", "stp"], key="cad_upload")
        if uploaded_cad:
            cad_path = os.path.join(VAULT_DIR, f"CAD_{uploaded_cad.name}")
            with open(cad_path, "wb") as f:
                f.write(uploaded_cad.getbuffer())
            st.success(f"✅ تم الرفع: {uploaded_cad.name}")
            st.info("🖥️ يمكنك استخدام برنامج MeshLab أو FreeCAD لفتح الملف محلياً.")
            st.markdown(f"📁 المسار: `{cad_path}`")

    with viewer_tab[2]:
        st.markdown("### 🎨 معاينة نماذج Tripo3D")
        st.info("أدخل رابط معاينة النموذج من Tripo3D لعرضه هنا.")
        preview_url = st.text_input("رابط المعاينة:", key="preview_url")
        if preview_url:
            st.image(preview_url, caption="معاينة النموذج 3D", use_container_width=True)
