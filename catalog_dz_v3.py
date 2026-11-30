# DZ-RetroFit v25.5 — Module 2: Advanced Catalog, Loyalty & 3D Showcase
# Save as: catalog_dz_v3.py

import streamlit as st
import os
from database_dz_v3 import get_products, delete_product, add_product, get_or_create_loyalty, add_loyalty_points
from modules_dz_v3 import generate_marketplace_ad, generate_cad_viewer_html

def display_marketplace_catalog(selected_category, upload_dir):
    st.markdown("### 🛒 DZ-Marketplace | المعرض الصناعي السيادي")
    st.write("---")
    products = get_products(selected_category)
    if not products:
        st.info("💡 لا توجد منتجات في هذه الفئة. أضف منتجات من لوحة التحكم.")
        return
    total_value = sum(p["price"] * p["qty"] for p in products)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("📦 المنتجات", len(products))
    c2.metric("💰 القيمة", f"{total_value:,} دج")
    c3.metric("📂 الفئة", selected_category if selected_category != "all" else "الكل")
    c4.metric("⭐ العروض", "نشطة")
    st.write("---")
    # نفس شبكة السوق (تتضمن الحجز الحقيقي) — منعاً لتكرار الكود
    from ui_marketplace import render_products
    render_products(products)

def run_sovereign_content_manager_panel(upload_dir):
    st.markdown("### 🛠️ إدارة المحتوى السيادية")
    products = get_products("all")
    if not products:
        st.info("سجل المنتجات فارغ.")
        return
    data = [{"ID": p["id"], "المنتج": p["name"], "الفئة": p["category"],
             "السعر": f"{p['price']:,} دج", "الكمية": p["qty"]} for p in products]
    st.dataframe(data, use_container_width=True, hide_index=True)
    st.write("---")
    st.markdown("#### 🗑️ مسح منتج")
    opts = {f"{p['name']} (ID:{p['id']})": p["id"] for p in products}
    sel = st.selectbox("اختر المنتج:", list(opts.keys()), key="del_sel")
    confirm = st.checkbox("أؤكد أنني أريد حذف هذا المنتج نهائياً", key="del_confirm")
    if sel and st.button("🔥 مسح نهائياً", key="del_btn"):
        if confirm:
            delete_product(opts[sel])
            st.success("تم المسح!")
            st.rerun()
        else:
            st.warning("⚠️ فعّل خانة التأكيد أولاً")

def display_loyalty_dashboard():
    st.markdown("### ⭐ نظام الولاء والمكافآت")
    st.info("💡 نظام الولاء يُكافئ الزبائن المتكررين بنقاط يمكن استبدالها بخصومات.")
    tiers = {
        "bronze": {"name": "🥉 برونزي", "min": 0, "color": "#CD7F32"},
        "silver": {"name": "🥈 فضي", "min": 500, "color": "#C0C0C0"},
        "gold": {"name": "🥇 ذهبي", "min": 2000, "color": "#FFD700"},
        "platinum": {"name": "💎 بلاتيني", "min": 5000, "color": "#E5E4E2"}
    }
    for tier_key, tier_info in tiers.items():
        st.markdown(f"""
        <div style="background: linear-gradient(145deg, #161B22, #1C2128); 
                    border: 1px solid {tier_info['color']}; border-radius: 12px; 
                    padding: 16px; margin-bottom: 10px;">
            <h4 style="color: {tier_info['color']}; margin: 0;">{tier_info['name']}</h4>
            <p style="color: #8B949E; margin: 4px 0;">الحد الأدنى: {tier_info['min']} نقطة</p>
            <p style="color: #C9D1D9; font-size: 0.9rem;">
                {'خصم 5% على كل طلب' if tier_key == 'bronze' else 
                 'خصم 10% + توصيل مجاني' if tier_key == 'silver' else
                 'خصم 15% + أولوية في التصنيع' if tier_key == 'gold' else
                 'خصم 25% + استشارة هندسية مجانية + أولوية قصوى'}
            </p>
        </div>
        """, unsafe_allow_html=True)
