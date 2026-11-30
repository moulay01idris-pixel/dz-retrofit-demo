# ui_ai_self_mod.py — DZ-RetroFit v25.8 — AI Self-Modification (v2)
# يولّد: 🎨 تغيير مظهر (CSS)  أو  🧩 صفحة/أداة كاملة تظهر في القائمة الجانبية — بعد فحص أمان آلي
import os
from datetime import datetime
import streamlit as st
import ai_selfmod_v2_dz as sm

try:
    import llm_hub_dz as hub
except Exception:
    hub = None

KINDS = {"🎨 تغيير مظهر المنصة (ألوان/خلفية/أزرار)": "css",
         "🧩 صفحة أو أداة جديدة (حاسبة، جدول، لوحة...)": "page"}
EXAMPLES = {"css": ["خلفية المنصة كحلية داكنة والأزرار خضراء", "اجعل العناوين أكبر وبلون برتقالي"],
            "page": ["حاسبة كمية الخرسانة للبلاطة (طول، عرض، سمك) مع السعر",
                     "لوحة تعرض المنتجات التي كميتها أقل من 5 مع رسم بياني",
                     "حاسبة تكلفة حديد التسليح بالكيلوغرام حسب القطر والطول"]}
_KEYS = ["sm2_code", "sm2_kind", "sm2_request", "sm2_source", "sm2_check", "sm2_fixed", "sm2_install"]


def _clear():
    for k in _KEYS:
        st.session_state.pop(k, None)


def render_ai_self_mod(VAULT_DIR=None):
    gen_dir = os.path.join(VAULT_DIR, "generated_modules") if VAULT_DIR else sm.default_gen_dir()
    os.makedirs(gen_dir, exist_ok=True)

    st.markdown("### 🔧 AI Self-Modification | تعديل المنصة بالذكاء الاصطناعي")
    st.info("🛡️ كل كود يُفحص تلقائياً قبل المعاينة والتثبيت (يمنع الملفات والشبكة والنظام). "
            "ومع ذلك **اقرأ الكود** قبل التثبيت — الفحص طبقة حماية وليس عزلاً كاملاً.")
    if hub is None or not hub.available():
        st.error("❌ لا يوجد مفتاح ذكاء اصطناعي مفعّل في .env (GOOGLE_GEMINI_API_KEY أو OPENROUTER_API_KEY).")
        return

    st.markdown("#### 1️⃣ ماذا تريد؟")
    kind_label = st.radio("النوع:", list(KINDS), key="sm2_kind_radio")
    kind = KINDS[kind_label]
    c1, c2 = st.columns([2, 3])
    avail = hub.available()
    labels = {"🔄 تلقائي (الأفضل المتاح)": None}
    for p in avail:
        labels[hub.PROVIDERS[p]["label"]] = p
    provider = labels[c1.selectbox("المزوّد:", list(labels), key="sm2_provider")]
    request = st.text_area("📝 وصف التعديل:", height=100, key="sm2_req",
                           placeholder="مثال: " + EXAMPLES[kind][0])
    with st.expander("💡 أمثلة جاهزة"):
        for ex in EXAMPLES[kind]:
            st.markdown(f"- {ex}")

    g1, g2 = st.columns([1, 4])
    gen = g1.button("🤖 ولّد", key="sm2_gen", type="primary")
    if g2.button("🗑️ مسح", key="sm2_clear"):
        _clear()
        st.rerun()

    if gen:
        if len(request.strip()) < 4:
            st.warning("⚠️ اكتب وصفاً أوضح")
        else:
            with st.spinner("⏳ يولّد الكود ويفحصه..."):
                res = sm.generate_module(request, kind, provider)
            if not res["success"]:
                st.error(f"❌ {res['error']}")
            else:
                st.session_state.update({"sm2_code": res["code"], "sm2_kind": kind, "sm2_request": request,
                                         "sm2_source": res["source"], "sm2_check": res["check"],
                                         "sm2_fixed": res["auto_fixed"], "sm2_install": {}})
                st.rerun()

    code = st.session_state.get("sm2_code")
    if code:
        kind = st.session_state["sm2_kind"]
        chk = sm.check_code_safety(code, kind)       # يُعاد الفحص دائماً (لا نثق بالحالة المخزنة)
        st.markdown("---")
        st.markdown("#### 2️⃣ مراجعة الكود")
        st.caption(f"🤖 المصدر: {st.session_state.get('sm2_source')}" +
                   ("  ·  🔧 أُصلح تلقائياً بعد رفض أول" if st.session_state.get("sm2_fixed") else ""))
        if chk["ok"]:
            st.success("✅ اجتاز فحص الأمان والبنية")
        else:
            st.error("⛔ رُفض الكود — لا يمكن معاينته ولا تثبيته:")
            for e in chk["errors"]:
                st.markdown(f"- {e}")
            st.info("💡 غيّر الوصف أو جرّب مزوّداً آخر ثم ولّد من جديد.")
        for w in chk["warnings"]:
            st.warning("⚠️ " + w)
        st.code(code, language="python")

        if chk["ok"]:
            st.markdown("#### 🖥️ معاينة حية (بيئة مقيّدة)")
            if st.toggle("▶️ شغّل المعاينة", key="sm2_preview", value=False):
                box = st.container(border=True)
                with box:
                    try:
                        ns = sm.run_restricted(code)
                        if kind == "page":
                            ns["render"]()
                    except Exception as e:
                        st.error(f"❌ خطأ في المعاينة: {type(e).__name__}: {e}")
                st.caption("إن لم تعجبك المعاينة أطفئ التبديل وعدّل الوصف.")

            st.markdown("#### 3️⃣ تثبيت")
            i1, i2, i3 = st.columns(3)
            if i1.button("🔒 تثبيت", key="sm2_install_btn", type="primary", use_container_width=True):
                r = sm.install_module(code, kind, st.session_state.get("sm2_request", ""),
                                      st.session_state.get("sm2_source", ""), gen_dir)
                st.session_state["sm2_install"] = r
            if i2.button("💾 حفظ كمسودة", key="sm2_draft_btn", use_container_width=True):
                r = sm.install_module(code, kind, st.session_state.get("sm2_request", ""),
                                      st.session_state.get("sm2_source", ""), gen_dir, draft=True)
                st.session_state["sm2_install"] = r
            if i3.button("❌ إلغاء", key="sm2_cancel", use_container_width=True):
                _clear()
                st.rerun()
            r = st.session_state.get("sm2_install")
            if r:
                if r.get("success"):
                    extra = " — ستظهر في القائمة الجانبية باسم 🧩 " + r["title"] if r.get("title") and "_draft" not in r["filename"] else ""
                    st.success(f"✅ حُفظ `{r['filename']}` ({r['size']:,} بايت){extra}. "
                               "🔄 أعد تحميل الصفحة (F5) لتفعيله.")
                else:
                    st.error(f"❌ فشل: {r.get('error')}")

    st.write("---")
    st.markdown("#### 📁 الوحدات المثبتة")
    files = sorted([f for f in os.listdir(gen_dir) if f.endswith(".py")], reverse=True)
    if not files:
        st.info("لا توجد وحدات مولدة بعد.")
    for f in files[:30]:
        fpath = os.path.join(gen_dir, f)
        draft = "_draft" in f
        badge = "🟡 مسودة (لا تُحمَّل)" if draft else ("🧩 صفحة" if f.startswith("page_") else "🎨 CSS")
        col_f, col_del = st.columns([5, 1])
        col_f.markdown(f"• `{f}` — {os.path.getsize(fpath):,} بايت — {badge}")
        if col_del.button("🗑️ حذف", key=f"sm2_del_{f}"):
            if sm.delete_module(f, gen_dir):
                st.success(f"تم حذف `{f}`")
                st.rerun()
