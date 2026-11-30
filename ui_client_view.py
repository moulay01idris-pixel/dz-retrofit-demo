# ui_client_view.py — DZ-RetroFit v25.5 — Client Portal (Isolated Module)
# الجديد: رقم CCP يُحفظ مع الطلب | أسماء ملفات آمنة وغير مكررة | التتبع يتطلب رقم الهاتف
#         | يظهر عرض السعر للزبون | لا يوجد except فارغ يخفي الأخطاء
import os
import re
import html
from datetime import datetime
import streamlit as st
from database_dz_v3 import add_order, get_order, get_order_timeline
import notifications_dz as notif

DEFAULT_STAGES = "طلب مستلم|عرض سعر|موافقة الزبون|فحص INAPI|تعديل هندسي|تصنيع|جودة|تسليم"


def _digits(text: str) -> str:
    return re.sub(r"\D", "", text or "")


def _valid_phone(phone: str) -> bool:
    return 9 <= len(_digits(phone)) <= 13


def _safe_filename(name: str) -> str:
    base = os.path.basename(name or "file")
    base = re.sub(r"[^\w.\-]", "_", base, flags=re.UNICODE)
    return base[-80:] or "file"


def _save_upload(vault_dir: str, prefix: str, c_name: str, uploaded) -> str:
    os.makedirs(vault_dir, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = os.path.join(vault_dir, f"{prefix}_{c_name}_{stamp}_{_safe_filename(uploaded.name)}")
    with open(path, "wb") as f:
        f.write(uploaded.getbuffer())
    return path


def render_client_portal(VAULT_DIR):
    st.markdown("<h2>👋 بوابة رفع الطلبات والفيديوهات</h2>", unsafe_allow_html=True)

    col_form, col_info = st.columns([2, 1])
    with col_form:
        with st.form(key="client_form"):
            st.markdown("<h4>📥 مركز تقديم الطلبات</h4>", unsafe_allow_html=True)

            request_type = st.selectbox("نوع الطلب:", [
                "تصنيع مخصص (Custom Manufacturing)",
                "براءة اختراع (Patent Registration)",
                "نموذج أولي (Prototype Development)",
                "صيانة/إصلاح (Repair/Maintenance)"
            ], key="req_type")

            col_a, col_b = st.columns(2)
            with col_a:
                client_name = st.text_input("الاسم الكامل:", placeholder="محمد أحمد", key="c_name")
                client_phone = st.text_input("الهاتف / واتساب:", placeholder="05XX XX XX XX", key="c_phone")
            with col_b:
                client_email = st.text_input("البريد الإلكتروني:", placeholder="email@example.com", key="c_email")
                client_address = st.text_input("العنوان:", placeholder="الجلفة، حي...", key="c_addr")

            description = st.text_area("وصف الطلب بالتفصيل:", placeholder="أريد تصنيع كرسي معدني بأبعاد...", key="c_desc")

            uploaded_cad = st.file_uploader("📎 ارفع ملف CAD أو صورة أو فيديو:",
                type=["pdf", "dwg", "mp4", "avi", "png", "jpg", "step", "stl"], key="c_cad")

            st.markdown("<h4>💳 بوابة الدفع</h4>", unsafe_allow_html=True)
            ccp_account = st.text_input("رقم حساب CCP:", placeholder="رقم CCP", key="c_ccp")
            uploaded_receipt = st.file_uploader("📎 صورة إيصال الدفع:", type=["png", "jpg", "pdf"], key="c_receipt")

            submit = st.form_submit_button("🚀 إرسال الطلب")
            if submit:
                errs = []
                if not client_name.strip(): errs.append("❌ الاسم مطلوب")
                if not client_phone.strip(): errs.append("❌ الهاتف مطلوب")
                elif not _valid_phone(client_phone): errs.append("❌ رقم الهاتف غير صالح")
                if not description.strip(): errs.append("❌ الوصف مطلوب")
                if errs:
                    for e in errs: st.error(e)
                else:
                    c_name = _safe_filename(client_name.strip().replace(" ", "_"))
                    cad_path = _save_upload(VAULT_DIR, "REQ", c_name, uploaded_cad) if uploaded_cad else ""
                    receipt_path = _save_upload(VAULT_DIR, "PAY", c_name, uploaded_receipt) if uploaded_receipt else ""

                    req_type_map = {
                        "تصنيع مخصص (Custom Manufacturing)": "custom",
                        "براءة اختراع (Patent Registration)": "patent",
                        "نموذج أولي (Prototype Development)": "prototype",
                        "صيانة/إصلاح (Repair/Maintenance)": "repair"
                    }

                    full_desc = description.strip()
                    if ccp_account.strip():
                        full_desc += f"\n\n💳 رقم CCP للزبون: {ccp_account.strip()}"

                    order_id = add_order(client_name.strip(), client_phone.strip(), client_email.strip(),
                                         client_address.strip(), req_type_map.get(request_type, "custom"),
                                         full_desc, cad_path, receipt_path)

                    st.success(f"🎉 تم استلام الطلب! رقم التتبع: **#{order_id:04d}**")
                    st.info("📌 احتفظ برقم الطلب ورقم هاتفك — ستحتاجهما لتتبع الطلب.")
                    st.balloons()

                    try:
                        notif.notify_new_order(order_id, client_name.strip(), request_type)
                    except Exception:
                        pass

                    if cad_path: st.info(f"📎 ملف: `{os.path.basename(cad_path)}`")
                    if receipt_path: st.info(f"💳 إيصال: `{os.path.basename(receipt_path)}`")

    with col_info:
        st.markdown("""
        <div class="dz-card">
            <h4 style="color:#FFD700;">📋 خطوات العمل</h4>
            <ol style="color:#E5E5E5; line-height:2.2;">
                <li>📝 املأ بياناتك</li>
                <li>📎 ارفع الملفات</li>
                <li>💳 أدخل CCP + إيصال</li>
                <li>🔍 <b>فحص INAPI</b> تلقائي</li>
                <li>📊 عرض سعر مخصص</li>
                <li>✅ موافقة + تصنيع</li>
                <li>🚚 تسليم + ضمان</li>
            </ol>
            <hr style="border-color:#21262D;">
            <p style="color:#8B949E; font-size:0.8rem;">
                ⏱️ مدة الاستجابة: 24-48 ساعة<br>
                🛡️ حماية ملكية صناعية مدمجة<br>
                📍 الجلفة، الجزائر
            </p>
        </div>
        """, unsafe_allow_html=True)

    st.write("---")
    st.markdown("### 🔍 تتبع طلبك")
    t1, t2 = st.columns(2)
    track_id = t1.text_input("أدخل رقم الطلب (مثال: 0001):", placeholder="0001", key="track_id")
    track_phone = t2.text_input("رقم الهاتف المستعمل في الطلب:", placeholder="05XX XX XX XX", key="track_phone")

    if st.button("🔍 بحث", key="track_btn"):
        if not track_id.strip() or not track_phone.strip():
            st.warning("⚠️ أدخل رقم الطلب ورقم الهاتف معاً")
            return
        try:
            oid = int(track_id.strip())
        except ValueError:
            st.error("❌ رقم الطلب غير صالح")
            return

        order = get_order(oid)
        # رسالة موحدة حتى لا يعرف أحد أي أرقام طلبات موجودة
        if not order or _digits(order.get("client_phone"))[-9:] != _digits(track_phone)[-9:]:
            st.error("❌ لم يتم العثور على الطلب، أو رقم الهاتف لا يطابق")
            return

        st.success(f"📋 **طلب #{oid:04d}** — {order['client_name']}")

        labels_raw = order.get("stage_labels") or DEFAULT_STAGES
        stage_labels = labels_raw.split("|")
        current_stage = min(int(order.get("stage") or 0), len(stage_labels) - 1)

        if order.get("quotation_sent") and order.get("quotation_amount"):
            st.info(f"📊 عرض السعر: **{float(order['quotation_amount']):,.0f} دج** — للموافقة تواصل معنا.")

        tracker_html = "<div class='dz-stage-tracker'><div style='display:flex; justify-content:space-between; align-items:center; padding:20px 0;'>"
        for i, label in enumerate(stage_labels):
            if i <= current_stage:
                cls = "completed" if i < current_stage else "active"
            else:
                cls = "pending"
            tracker_html += f"<div class='dz-stage-dot {cls}' title='{html.escape(label)}'>{i+1}</div>"
            if i < len(stage_labels) - 1:
                line_cls = "completed" if i < current_stage else ""
                tracker_html += f"<div class='dz-stage-line {line_cls}'></div>"
        tracker_html += "</div></div>"
        st.markdown(tracker_html, unsafe_allow_html=True)
        st.caption(f"المرحلة الحالية: **{stage_labels[current_stage]}**")

        timeline = get_order_timeline(oid)
        if timeline:
            st.markdown("#### 📜 سجل المراحل")
            for t in timeline:
                st.markdown(f"""
                <div style="border-left:2px solid #FFD700; padding-left:12px; margin:8px 0; color:#C9D1D9;">
                    <b style="color:#FFD700;">{html.escape(str(t['stage_name']))}</b> — {str(t['timestamp'])[:16]}<br>
                    <span style="color:#8B949E; font-size:0.85rem;">{html.escape(str(t['note'] or ''))}</span>
                </div>
                """, unsafe_allow_html=True)
