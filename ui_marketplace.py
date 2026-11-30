# ui_marketplace.py — DZ-RetroFit v25.5 — Marketplace Module
# الجديد: زر الحجز يحفظ الحجز فعلاً + ينقص المخزون + يرسل إشعاراً + عرض الصورة والسعر بشكل سليم
import os
import re
import html
import streamlit as st
from database_dz_v3 import get_products, reserve_product
from modules_dz_v3 import generate_marketplace_ad
import notifications_dz as notif


def _fmt_price(value) -> str:
    try:
        return f"{int(round(float(value))):,}"
    except (TypeError, ValueError):
        return "—"


def _valid_phone(phone: str) -> bool:
    digits = re.sub(r"[\s\-\.\(\)]", "", phone or "")
    return bool(re.fullmatch(r"\+?\d{9,13}", digits))


def _safe_ad(prod) -> str:
    try:
        return generate_marketplace_ad(prod["name"], prod["price"], prod["category"])
    except Exception:
        return (f"🔥 {prod['name']}\n💰 السعر: {_fmt_price(prod['price'])} دج\n"
                f"📦 الفئة: {prod['category']}\n📍 الجلفة — DZ-RetroFit")


def _reservation_form(prod):
    """نموذج الحجز داخل بطاقة المنتج."""
    pid = prod["id"]
    qty_left = int(prod.get("qty") or 0)
    if qty_left <= 0:
        st.warning("⛔ نفدت الكمية")
        return
    with st.expander("🛒 احجز الآن"):
        with st.form(key=f"res_form_{pid}"):
            name = st.text_input("الاسم الكامل:", key=f"res_name_{pid}")
            phone = st.text_input("الهاتف / واتساب:", placeholder="05XX XX XX XX", key=f"res_phone_{pid}")
            q = st.number_input("الكمية:", min_value=1, max_value=qty_left, value=1, step=1, key=f"res_qty_{pid}")
            note = st.text_input("ملاحظة (اختياري):", key=f"res_note_{pid}")
            submit = st.form_submit_button("✅ تأكيد الحجز")
        if submit:
            if not name.strip():
                st.error("❌ الاسم مطلوب")
            elif not _valid_phone(phone):
                st.error("❌ رقم الهاتف غير صالح (9 إلى 13 رقماً)")
            else:
                res = reserve_product(pid, name.strip(), phone.strip(), int(q), note.strip())
                if res["ok"]:
                    try:
                        notif.send_telegram_message(
                            f"🛒 <b>حجز جديد</b>\n\nرقم الحجز: #{res['reservation_id']:04d}\n"
                            f"المنتج: {html.escape(res['product_name'])}\nالكمية: {int(q)}\n"
                            f"الزبون: {html.escape(name.strip())}\nالهاتف: {html.escape(phone.strip())}")
                    except Exception:
                        pass
                    st.session_state["mkt_msg"] = (
                        f"✅ تم حجز **{res['product_name']}** — رقم الحجز: **#{res['reservation_id']:04d}** "
                        f"— الإجمالي: **{_fmt_price(res['total'])} دج**. سنتصل بك قريباً."
                    )
                    st.rerun()
                else:
                    st.error(f"❌ {res['error']}")


def render_products(products):
    """شبكة المنتجات (تُستعمل أيضاً من catalog_dz_v3)."""
    cols = st.columns(3)
    for idx, prod in enumerate(products):
        with cols[idx % 3]:
            icon = "🎨" if prod["token"] == 1 else "⚙️" if prod["token"] == 2 else "🔩"
            img = prod.get("image_path") or ""
            if img and os.path.exists(img):
                try:
                    st.image(img, use_container_width=True)
                except Exception:
                    pass
            name = html.escape(str(prod["name"]))
            category = html.escape(str(prod["category"]))
            desc = html.escape(str(prod.get("description") or ""))
            qty = int(prod.get("qty") or 0)
            qty_color = "#3FB950" if qty > 0 else "#F85149"
            st.markdown(f"""
            <div class="dz-card" style="text-align: center;">
                <div style="font-size: 3rem; margin-bottom: 10px;">{icon}</div>
                <h4 style="color: #FFD700; margin: 8px 0;">{name}</h4>
                <p style="color: #8B949E; font-size: 0.9rem; margin: 4px 0;">
                    {category}<br>
                    الكمية: <b style="color: {qty_color};">{qty}</b> |
                    السعر: <b style="color: #FFD700;">{_fmt_price(prod["price"])}</b> دج
                </p>
                <p style="color: #C9D1D9; font-size: 0.8rem; margin-top: 8px;">{desc}</p>
            </div>
            """, unsafe_allow_html=True)

            _reservation_form(prod)

            if st.button("🎬 3D", key=f"3d_{prod['id']}"):
                st.info("🎨 سيتم عرض النموذج ثلاثي الأبعاد قريباً...")

            with st.expander("📋 نسخ إعلان فيسبوك"):
                st.code(_safe_ad(prod))


def render_marketplace(VAULT_DIR, cats):
    st.markdown("<h2>🛒 DZ-Marketplace | منصة العرض الشاملة</h2>", unsafe_allow_html=True)

    msg = st.session_state.pop("mkt_msg", None)
    if msg:
        st.success(msg)
        st.balloons()

    sel_cat = st.selectbox("📁 تصفية حسب الفئة:", cats, key="mkt_filter")
    st.write("---")

    with st.expander("⚖️ إقرار البائع وإشعار إزالة محتوى", expanded=False):
        st.markdown(
            "**على البائع:** كل من يعرض منتجاً يُقرّ بأنه يملكه أو يملك حق بيعه، وأن الإعلان "
            "لا ينتهك علامة تجارية أو براءة أو حق مؤلف لغيره. المنصة وسيط عرض ولا تتحقق مسبقاً "
            "من كل إعلان، وتزيل أي محتوى يثبت تعدّيه على حق الغير.\n\n"
            "**لكل صاحب حق** تقديم إشعار إزالة مكتوب. يُسجَّل الإشعار ويُفحص بشرياً قبل أي إزالة "
            "أو رفض، والقرار يُعلَّل ويُحفظ في سجل الإدارة."
        )
        with st.form("dz_market_takedown"):
            claimant = st.text_input("اسمك أو اسم الجهة صاحبة الحق *")
            contact = st.text_input("وسيلة تواصل (بريد/هاتف) *")
            product_label = st.text_input("المنتج أو الإعلان المعني *")
            claim = st.text_area(
                "ما الحق المنتهك؟ وما الدليل؟ *", height=110,
                placeholder="مثال: هذا المنتج يقلّد علامتنا المسجّلة رقم … ولدينا ما يثبت ذلك.",
            )
            if st.form_submit_button("📩 إرسال إشعار الإزالة", use_container_width=True):
                try:
                    import legal_ops_dz as L
                except Exception:
                    L = None
                if L is None:
                    st.error("خدمة الإشعارات غير متاحة الآن — راسل مشرف المنصة مباشرة.")
                else:
                    ok, msg, _ = L.create_takedown(None, product_label, claimant, contact, claim)
                    (st.success if ok else st.error)(msg)

    st.write("---")

    products = get_products(sel_cat)
    if not products:
        st.info("💡 لا توجد منتجات في هذه الفئة. أضف منتجات من لوحة التحكم.")
        return

    total_value = sum(int(p["price"] or 0) * int(p["qty"] or 0) for p in products)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("📦 المنتجات", len(products))
    c2.metric("💰 القيمة", f"{total_value:,} دج")
    c3.metric("📂 الفئة", "الكل" if sel_cat in ("all", cats[0]) else sel_cat)
    c4.metric("⭐ العروض", "نشطة")
    st.write("---")

    render_products(products)
