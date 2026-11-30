# ui_admin_dashboard.py — DZ-RetroFit v25.5 — Admin Dashboard (Isolated)
# الجديد: تبويب الحجوزات | حفظ عرض السعر في الطلب | تحميل ملفات الزبون (CAD + إيصال)
#         | إصلاح زر شهادة PDF (كان لا يعمل) | حفظ المحاسبة بزر منفصل | زر خروج
import os
import html
from datetime import datetime
import streamlit as st
from database_dz_v3 import (
    add_product, get_products, get_orders, update_order_status, save_quotation,
    add_financial_record, get_financial_summary, add_inapi_search, get_inapi_history,
    get_reservations, update_reservation_status
)
import notifications_dz as notif
import catalog_dz_v3 as cat

DEFAULT_PASSWORD = "DZ2026Karami"
DEFAULT_STAGES = "طلب مستلم|عرض سعر|موافقة الزبون|فحص INAPI|تعديل هندسي|تصنيع|جودة|تسليم"
ORDER_STATUSES = ["received", "quoted", "approved", "inapi_check", "modified", "manufacturing", "quality", "delivered"]
RES_STATUS_AR = {"pending": "⏳ بانتظار التأكيد", "confirmed": "✅ مؤكد",
                 "delivered": "📦 تم التسليم", "cancelled": "❌ ملغى"}


def _get_admin_password():
    pwd = os.environ.get("ADMIN_PASSWORD", "")
    if pwd:
        return pwd
    try:
        base = os.path.dirname(os.path.abspath(__file__))
        env_path = os.path.join(base, ".env")
        if os.path.exists(env_path):
            with open(env_path, "r", encoding="utf-8-sig") as f:
                for line in f:
                    if line.startswith("ADMIN_PASSWORD="):
                        return line.split("=", 1)[1].strip().strip('"').strip("'")
    except Exception:
        pass
    return DEFAULT_PASSWORD


def check_auth():
    if not st.session_state.get("auth", False):
        with st.sidebar:
            st.markdown("### 🔒 دخول الإدارة")
            pwd = st.text_input("كلمة المرور:", type="password", key="admin_pwd")
            if pwd and pwd == _get_admin_password():
                st.session_state["auth"] = True
                st.rerun()
            elif pwd:
                st.error("❌ خاطئة")
        return False
    return True


def render_admin_dashboard(VAULT_DIR, cats, dz):
    if not check_auth():
        st.warning("🔒 محمية. أدخل كلمة المرور في الشريط الجانبي.")
        return

    top_l, top_r = st.columns([5, 1])
    top_l.markdown("<h2>🔒 لوحة التحكم السيادية | المهندس كرامي</h2>", unsafe_allow_html=True)
    if top_r.button("🚪 خروج", key="admin_logout"):
        st.session_state["auth"] = False
        st.rerun()

    if _get_admin_password() == DEFAULT_PASSWORD:
        st.warning("⚠️ ما زلت تستعمل كلمة المرور الافتراضية! ضع `ADMIN_PASSWORD=كلمتك` في ملف `.env`.")

    admin_tabs = st.tabs([
        "➕ إضافة منتج", "📋 إدارة الطلبات", "🛒 الحجوزات", "📐 الهندسة العكسية",
        "🔍 INAPI + Smart Mod", "💰 المحاسبة", "📊 التقارير",
        "🗑️ المحتوى", "⭐ الولاء"
    ])

    with admin_tabs[0]:
        render_add_product(VAULT_DIR, cats)
    with admin_tabs[1]:
        render_orders_management(dz)
    with admin_tabs[2]:
        render_reservations()
    with admin_tabs[3]:
        render_reverse_engineering(dz)
    with admin_tabs[4]:
        render_inapi_smart_mod(dz)
    with admin_tabs[5]:
        render_accounting(dz)
    with admin_tabs[6]:
        render_reports(dz)
    with admin_tabs[7]:
        cat.run_sovereign_content_manager_panel(VAULT_DIR)
    with admin_tabs[8]:
        cat.display_loyalty_dashboard()


# ───────────────────────── المنتجات ─────────────────────────
def render_add_product(VAULT_DIR, cats):
    st.markdown("<h3>➕ إضافة منتج جديد</h3>", unsafe_allow_html=True)
    with st.form(key="add_prod"):
        c1, c2 = st.columns(2)
        with c1:
            p_name = st.text_input("اسم المنتج:", placeholder="لوحة الألماس 3D", key="p_name")
            p_cat = st.selectbox("الفئة:", cats[1:], key="p_cat")
        with c2:
            p_price = st.number_input("السعر (دج):", min_value=0, value=1200, step=100, key="p_price")
            p_qty = st.number_input("الكمية:", min_value=1, value=50, key="p_qty")
        p_desc = st.text_area("وصف المنتج:", placeholder="وصف تفصيلي...", key="p_desc")
        p_img = st.file_uploader("الصورة الترويجية:", type=["png", "jpg", "jpeg"], key="p_img")
        if st.form_submit_button("✅ تفعيل المنتج"):
            if p_name.strip():
                token_map = {cats[1]: 1, cats[2]: 2, cats[3]: 3}
                token = token_map.get(p_cat, 1)
                img_path = ""
                if p_img:
                    os.makedirs(VAULT_DIR, exist_ok=True)
                    clean = "".join(ch if ch.isalnum() else "_" for ch in p_name.strip())[:40]
                    ext = os.path.splitext(p_img.name)[1].lower() or ".png"
                    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    img_path = os.path.join(VAULT_DIR, f"PROD_{token}_{clean}_{stamp}{ext}")
                    with open(img_path, "wb") as f:
                        f.write(p_img.getbuffer())
                pid = add_product(token, p_name.strip(), p_cat, int(p_price), int(p_qty), img_path, p_desc.strip())
                st.success(f"🎉 تم التفعيل برقم: **#{pid}**")
                st.balloons()
            else:
                st.error("❌ اسم المنتج مطلوب")


# ───────────────────────── الطلبات ─────────────────────────
def _download_if_exists(label, path, key):
    if path and os.path.exists(path):
        try:
            with open(path, "rb") as f:
                st.download_button(label, f.read(), file_name=os.path.basename(path), key=key)
        except Exception as e:
            st.warning(f"تعذر قراءة الملف: {type(e).__name__}")
    elif path:
        st.caption(f"⚠️ الملف غير موجود على القرص: {os.path.basename(path)}")


def render_orders_management(dz):
    st.markdown("<h3>📋 إدارة الطلبات الواردة</h3>", unsafe_allow_html=True)
    orders = get_orders("all")
    if not orders:
        st.info("لا توجد طلبات.")
        return
    status_filter = st.selectbox("تصفية حسب الحالة:", ["all"] + ORDER_STATUSES, key="ord_filter")
    filtered = orders if status_filter == "all" else [o for o in orders if o["status"] == status_filter]
    if len(filtered) > 20:
        st.caption(f"يعرض أحدث 20 طلباً من أصل {len(filtered)}. استعمل التصفية لرؤية الباقي.")

    for order in filtered[:20]:
        oid = order["id"]
        qa = f" — 💰 {float(order['quotation_amount']):,.0f} دج" if order.get("quotation_amount") else ""
        with st.expander(f"#{oid:04d} — {order['client_name']} [{order['status']}]{qa}"):
            st.write(f"**الهاتف:** {order['client_phone']}")
            st.write(f"**البريد:** {order['client_email']}")
            st.write(f"**العنوان:** {order['client_address']}")
            st.write(f"**النوع:** {order['request_type']}")
            st.write(f"**الوصف:** {order['description']}")

            f1, f2 = st.columns(2)
            with f1:
                _download_if_exists("📎 تحميل ملف الزبون (CAD/صورة)", order.get("cad_path"), f"dl_cad_{oid}")
            with f2:
                _download_if_exists("💳 تحميل إيصال الدفع", order.get("receipt_path"), f"dl_rc_{oid}")

            st.markdown("---")
            stage_labels = (order.get("stage_labels") or DEFAULT_STAGES).split("|")
            cur = min(int(order.get("stage") or 0), len(stage_labels) - 1)
            new_stage = st.selectbox("المرحلة الجديدة:", range(len(stage_labels)), index=cur,
                                     format_func=lambda x, sl=stage_labels: f"{x+1}. {sl[x]}",
                                     key=f"stage_{oid}")
            new_status = ORDER_STATUSES[new_stage] if new_stage < len(ORDER_STATUSES) else ORDER_STATUSES[-1]
            note = st.text_input("ملاحظة للمرحلة:", placeholder="تم إرسال عرض السعر...", key=f"note_{oid}")

            if st.button("🔄 تحديث المرحلة", key=f"up_{oid}"):
                update_order_status(oid, new_status, new_stage, note)
                try:
                    notif.notify_stage_change(oid, stage_labels[new_stage])
                except Exception:
                    pass
                st.success("تم التحديث!")
                st.rerun()

            # ── عرض السعر ──
            st.markdown("#### 📊 عرض السعر")
            q1, q2, q3, q4 = st.columns(4)
            q_mat = q1.selectbox("المادة:", ["steel", "aluminum", "wood", "plastic", "plaster", "concrete", "composite"], key=f"qm_{oid}")
            q_qty = q2.number_input("الكمية:", min_value=1, value=1, step=1, key=f"qq_{oid}")
            q_cmp = q3.selectbox("التعقيد:", ["low", "medium", "high", "extreme"], index=1, key=f"qc_{oid}")
            q_urg = q4.selectbox("الاستعجال:", ["normal", "urgent", "critical"], key=f"qu_{oid}")

            if st.button("🧮 احسب عرض السعر", key=f"qt_{oid}"):
                try:
                    qt = dz.generate_quotation(str(order["description"])[:50], q_mat, "—", int(q_qty), q_cmp, q_urg)
                    st.session_state[f"qt_res_{oid}"] = qt
                except Exception as e:
                    st.error(f"تعذر الحساب: {type(e).__name__}")

            qt = st.session_state.get(f"qt_res_{oid}")
            if qt:
                st.markdown(f"""
                <div class="dz-card">
                    <h4 style="color:#FFD700;">📋 عرض سعر تلقائي</h4>
                    <p>المنتج: {html.escape(str(qt['product_name']))}</p>
                    <p>التكلفة/قطعة: <b>{qt['unit_cost']:,.0f} دج</b></p>
                    <p>السعر/قطعة: <b style="color:#FFD700;">{qt['unit_price']:,.0f} دج</b></p>
                    <p>الإجمالي: <b style="color:#3FB950;">{qt['total_price']:,.0f} دج</b></p>
                    <p>مدة التسليم: {qt['delivery_days']} يوم</p>
                </div>
                """, unsafe_allow_html=True)
                amount = st.number_input("المبلغ المعتمد (دج) — يمكنك تعديله:", min_value=0,
                                         value=int(qt["total_price"]), step=500, key=f"qa_{oid}")
                if st.button("💾 اعتماد وإرسال العرض للزبون", key=f"qs_{oid}"):
                    if save_quotation(oid, amount):
                        st.session_state.pop(f"qt_res_{oid}", None)
                        try:
                            notif.notify_stage_change(oid, "عرض سعر")
                        except Exception:
                            pass
                        st.success("✅ تم حفظ العرض — سيراه الزبون عند تتبع طلبه")
                        st.rerun()
                    else:
                        st.error("❌ الطلب غير موجود")


# ───────────────────────── الحجوزات ─────────────────────────
def render_reservations():
    st.markdown("<h3>🛒 حجوزات السوق</h3>", unsafe_allow_html=True)
    flt = st.selectbox("تصفية:", ["all", "pending", "confirmed", "delivered", "cancelled"],
                       format_func=lambda x: "الكل" if x == "all" else RES_STATUS_AR[x], key="res_flt")
    rows = get_reservations(flt)
    if not rows:
        st.info("لا توجد حجوزات.")
        return
    pending = sum(1 for r in rows if r["status"] == "pending")
    st.caption(f"{len(rows)} حجز — بانتظار التأكيد: {pending}")

    for r in rows[:50]:
        total = int(r["unit_price"] or 0) * int(r["qty"] or 0)
        with st.expander(f"#{r['id']:04d} — {r['product_name']} × {r['qty']} — {r['client_name']} [{RES_STATUS_AR.get(r['status'], r['status'])}]"):
            st.write(f"**الزبون:** {r['client_name']}  |  **الهاتف:** {r['client_phone']}")
            st.write(f"**الإجمالي:** {total:,} دج  |  **التاريخ:** {str(r['created_at'])[:16]}")
            if r.get("note"):
                st.write(f"**ملاحظة:** {r['note']}")
            if r["status"] == "cancelled":
                st.caption("الحجز ملغى (تمت إعادة الكمية للمخزون).")
                continue
            b1, b2, b3 = st.columns(3)
            if r["status"] == "pending" and b1.button("✅ تأكيد", key=f"rc_{r['id']}"):
                update_reservation_status(r["id"], "confirmed")
                st.rerun()
            if r["status"] in ("pending", "confirmed") and b2.button("📦 تم التسليم", key=f"rd_{r['id']}"):
                update_reservation_status(r["id"], "delivered")
                st.rerun()
            if r["status"] != "delivered" and b3.button("❌ إلغاء + إرجاع الكمية", key=f"rx_{r['id']}"):
                update_reservation_status(r["id"], "cancelled")
                st.rerun()


# ───────────────────────── الهندسة العكسية ─────────────────────────
def render_reverse_engineering(dz):
    st.markdown("<h3>📐 محاكي الهندسة العكسية المتقدم</h3>", unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    with c1:
        o_len = st.number_input("الطول (mm):", min_value=1.0, value=100.0, key="rev_len")
        o_wid = st.number_input("العرض (mm):", min_value=1.0, value=100.0, key="rev_wid")
        o_dep = st.number_input("السمك (mm):", min_value=0.1, value=10.0, key="rev_dep")
    with c2:
        mat = st.selectbox("المادة:", ["plaster", "steel", "aluminum", "wood", "concrete", "plastic", "composite"], key="rev_mat")
        safety = st.slider("معامل الأمان:", 1.0, 2.0, 1.30, 0.05, key="rev_safe")

    if st.button("🔬 تشغيل المحاكاة", key="run_rev"):
        res = dz.run_reverse_engineering_calculator(o_len, o_wid, o_dep, mat, safety)
        r1, r2, r3, r4 = st.columns(4)
        r1.metric("📐 الطول", f"{res['opt_len']} mm")
        r2.metric("📐 العرض", f"{res['opt_wid']} mm")
        r3.metric("📐 السمك", f"{res['opt_depth']} mm")
        r4.metric("⚖️ الكتلة", f"{res['mass_kg']} kg")
        st.success(res["compliance_note"])


# ───────────────────────── INAPI ─────────────────────────
def render_inapi_smart_mod(dz):
    """غلاف: تبويب أول = قاعدة INAPI الحقيقية (v25.25)، وثاني = التحليل الذكي القديم."""
    tab_real, tab_smart = st.tabs(["🇩🇿 قاعدة INAPI الوطنية (حقيقي)", "🧠 التحليل الذكي + التعديل"])
    with tab_real:
        try:
            import ui_inapi_dz
            ui_inapi_dz.render_inapi_panel()
        except Exception as exc:  # noqa: BLE001
            st.error("تعذّر تحميل لوحة INAPI: %s: %s" % (type(exc).__name__, str(exc)[:180]))
            st.info("تأكّد من وجود `inapi_dz.py` و`requests` و`beautifulsoup4` و`lxml`.")
    with tab_smart:
        _render_inapi_smart_mod_body(dz)


def _render_inapi_smart_mod_body(dz):
    st.markdown("<h3>🔍 فحص أولي للملكية الصناعية + Smart Modification</h3>", unsafe_allow_html=True)
    try:
        import legal_truth_dz as legal
        legal.banner()  # B1 — لا ربط رسمي بـINAPI؛ النتائج مؤشرات أولية
    except Exception:
        pass
    inapi_query = st.text_input("🔍 ابحث عن براءة اختراع:", placeholder="مثال: كرسي معدني قابل للطي", key="inapi_q")

    if inapi_query and st.button("🔎 بحث + تحليل ذكي", key="inapi_btn"):
        with st.spinner("جاري البحث في صفحات عامة (INAPI · Google Patents) + التحليل..."):
            results = dz.search_inapi(inapi_query)
            modifications = dz.generate_smart_modifications(inapi_query, results)
        results["modifications"] = modifications
        add_inapi_search(inapi_query, results["results_count"], results["similar_found"])
        # نحفظ النتيجة في الذاكرة حتى يعمل زر الشهادة (كان لا يعمل لأنه داخل زر آخر)
        st.session_state["inapi_last"] = {"query": inapi_query, "results": results, "mods": modifications}
        st.session_state.pop("inapi_pdf", None)

    last = st.session_state.get("inapi_last")
    if last:
        results, modifications = last["results"], last["mods"]
        st.markdown(f"""
        <div class="dz-card">
            <h4 style="color:#FFD700;">📊 نتائج البحث</h4>
            <p>الاستعلام: <b>{html.escape(str(results['query']))}</b></p>
            <p>المشابهات: <b style="color:{'#F85149' if results['similar_found']>0 else '#3FB950'};">{results['similar_found']}</b></p>
            <p>مستوى الخطر: <b>{results['risk_level']}</b></p>
            <p style="color:#58A6FF;">التوصية: {html.escape(str(results['recommendation']))}</p>
        </div>
        """, unsafe_allow_html=True)

        if results["results"]:
            st.markdown("#### 📋 النتائج المفصلة")
            for r in results["results"]:
                st.markdown(f"• **[{r['source']}]** {r['title']}")

        if modifications:
            st.markdown("---")
            st.markdown("### 🛠️ Smart Modification Engine — اقتراحات قانونية")
            for mod in modifications:
                with st.expander(f"💡 {mod['title']} (امتثال: {mod['compliance_score']}%)"):
                    st.write("**التعديلات المقترحة:**")
                    for change in mod["changes"]:
                        st.markdown(f"• {change}")
                    c1, c2 = st.columns(2)
                    c1.metric("💰 تأثير التكلفة", mod["cost_impact"])
                    c2.metric("⏱️ تأثير الوقت", mod["time_impact"])

        if st.button("📄 توليد تقرير بحث أولي PDF", key="cert_btn"):
            with st.spinner("جاري توليد التقرير..."):
                try:
                    pdf_bytes = dz.generate_preliminary_search_report(last["query"], results)
                    if isinstance(pdf_bytes, (bytes, bytearray)) and not bytes(pdf_bytes).startswith(b"ERROR"):
                        st.session_state["inapi_pdf"] = bytes(pdf_bytes)
                    else:
                        st.warning("ثبّت fpdf2: `pip install fpdf2`")
                except Exception as e:
                    st.error(f"خطأ: {type(e).__name__}: {e}")
        if st.session_state.get("inapi_pdf"):
            st.download_button("📥 تحميل التقرير (غير رسمي)", st.session_state["inapi_pdf"],
                               f"DZ_Preliminary_Search_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf",
                               "application/pdf", key="cert_dl")

    st.write("---")
    st.markdown("#### 📜 سجل البحث")
    history = get_inapi_history()
    if history:
        for h in history[:10]:
            st.markdown(f"• `{h['query']}` — {h['similar_found']} مشابه — {str(h['search_date'])[:10]}")
    else:
        st.info("لا يوجد سجل.")


# ───────────────────────── المحاسبة ─────────────────────────
def render_accounting(dz):
    st.markdown("<h3>💰 موازين الأرباح الصافية</h3>", unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    with c1:
        cost_mat = st.number_input("تكلفة المواد/قطعة:", min_value=0, value=300, key="acc_mat")
        cost_lab = st.number_input("تكلفة العمالة/قطعة:", min_value=0, value=200, key="acc_lab")
        overhead = st.number_input("تكاليف عامة/قطعة:", min_value=0, value=50, key="acc_over")
    with c2:
        price = st.number_input("سعر البيع/قطعة:", min_value=1, value=1200, key="acc_price")
        qty = st.number_input("الكمية:", min_value=1, value=10, key="acc_qty")
        commission = st.slider("نسبة العمولة (%):", 0, 50, 15, key="acc_comm") / 100
    link_order = st.number_input("رقم الطلب المرتبط (0 = بدون):", min_value=0, value=0, step=1, key="acc_order")

    if st.button("📊 احسب الموازنة", key="calc_fin"):
        try:
            res = dz.run_financial_accounting_system(cost_mat, cost_lab, price, qty, commission, overhead)
            st.session_state["acc_last"] = {"res": res, "cost_mat": cost_mat, "cost_lab": cost_lab,
                                            "overhead": overhead, "qty": qty,
                                            "order_id": int(link_order) or None}
        except ValueError as e:
            st.error(f"❌ {e}")

    last = st.session_state.get("acc_last")
    if last:
        res = last["res"]
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("💰 الإيرادات", f"{res['gross_revenue']:,.0f} دج")
        m2.metric("📉 التكاليف", f"{res['total_cost']:,.0f} دج")
        m3.metric("🎯 الربح", f"{res['net_profit']:,.0f} دج")
        m4.metric("📊 الهامش", f"{res['margin_pct']}%")

        st.markdown(f"""
        <div class="dz-card">
            <h4 style="color:#FFD700;">📋 التفاصيل</h4>
            <p>ضريبة IFU (0.5%): <span style="color:#F85149;"><b>{res['tax_ifu']:,.0f} دج</b></span></p>
            <p>عمولة كرامي ({res['commission_rate']*100:.0f}%): <span style="color:#FFD700;"><b>{res['my_commission']:,.0f} دج</b></span></p>
            <p>الربح الصافي: <span style="color:#3FB950;"><b>{res['final_cash']:,.0f} دج</b></span></p>
        </div>
        """, unsafe_allow_html=True)

        if res["threshold_warning"]:
            st.warning("⚠️ تجاوزت 2,000,000 دج! راجع وضعك الضريبي.")

        # الحفظ بزر منفصل حتى لا يتكرر السجل عند كل ضغطة
        if st.button("💾 حفظ في سجل المحاسبة", key="save_fin"):
            add_financial_record(last["order_id"], res["gross_revenue"], last["cost_mat"], last["cost_lab"],
                                 last["overhead"], res["tax_ifu"], res["final_cash"],
                                 res["my_commission"], last["qty"])
            st.session_state.pop("acc_last", None)
            st.success("💾 تم الحفظ في السجل")
            st.rerun()


# ───────────────────────── التقارير ─────────────────────────
def render_reports(dz):
    st.markdown("<h3>📊 التقارير المالية والتشغيلية</h3>", unsafe_allow_html=True)
    fin = get_financial_summary()
    if fin["total_records"]:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("💰 إجمالي الإيرادات", f"{fin['total_revenue'] or 0:,.0f} دج")
        c2.metric("📉 إجمالي الضرائب", f"{fin['total_tax'] or 0:,.0f} دج")
        c3.metric("🎯 إجمالي الأرباح", f"{fin['total_profit'] or 0:,.0f} دج")
        c4.metric("💎 إجمالي العمولات", f"{fin['total_commission'] or 0:,.0f} دج")
    else:
        st.info("لا توجد سجلات مالية بعد (احفظ حساباً من تبويب المحاسبة).")

    st.write("---")
    st.markdown("#### 👥 سجل الزبائن")
    clients = get_orders("all")
    if clients:
        data = [{"ID": f"#{c['id']:04d}", "الاسم": c["client_name"], "الهاتف": c["client_phone"],
                 "النوع": c["request_type"], "الحالة": c["status"],
                 "عرض السعر": f"{float(c['quotation_amount']):,.0f}" if c.get("quotation_amount") else "—"}
                for c in clients]
        st.dataframe(data, use_container_width=True, hide_index=True)

    st.write("---")
    if st.button("🤖 توليد تقرير AI شهري", key="monthly_report"):
        try:
            report = dz.generate_monthly_report(
                len(clients), fin.get("total_revenue", 0) or 0,
                fin.get("total_profit", 0) or 0, "غير محدد", "غير محدد", 14
            )
            st.markdown(f"<div class='dz-card'>{str(report).replace(chr(10), '<br>')}</div>", unsafe_allow_html=True)
        except Exception as e:
            st.error(f"تعذر توليد التقرير: {type(e).__name__}")
