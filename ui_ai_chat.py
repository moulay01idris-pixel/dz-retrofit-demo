# -*- coding: utf-8 -*-
# ui_ai_chat.py — DZ-RetroFit v25.26 — مركز الذكاء الاصطناعي
# ★ v25.26: رفع الملفات **داخل خانة الرسائل** (📎) + لوحة «ملفات الوكيل الدائمة» (agent_profile/)
# ✅ اختيار حقيقي للمزوّد + النموذج (أو اكتب اسم أي نموذج)
# ✅ أسباب الفشل تبقى ظاهرة | ✅ ردود Markdown سليمة | ✅ اختبار المفاتيح والنماذج
from datetime import datetime
import streamlit as st

try:
    import llm_hub_dz as hub
except Exception:
    hub = None

try:
    import agent_files_dz as afiles
except Exception:
    afiles = None

import quota_guard_dz  # A3 — حصص الاستخدام (كل رد ناجح يُحتسب)

try:
    import tts_dz  # 🔊 القارئ الصوتي (edge-tts + بديل المتصفح)
except Exception:
    tts_dz = None

PERSONAS = {
    "🛠️ مهندس صناعي عام": "أنت DZ-AI، المساعد الهندسي لمنصة DZ-RetroFit (حاضنة أعمال جامعة الجلفة — القرار 1275). "
                           "أجب بالعربية الواضحة وبدقة تقنية وبروح عملية.",
    "⚖️ معلومات قانونية (ليست استشارة)": "أنت مساعد معلوماتي في الملكية الصناعية الجزائرية، ولست محامياً ولا تمثل INAPI. "
                                          "اشرح إجراءات تسجيل البراءات والعلامات خطوة بخطوة بلغة واضحة، "
                                          "واذكر دائماً أن المرجع الرسمي هو INAPI وأن القرار النهائي يحتاج محامي ملكية صناعية معتمداً، "
                                          "ولا تخترع أرقام مواد أو قوانين.",
    "💰 محاسب ومالية المشروع": "أنت محاسب لمشروع ناشئ جزائري (مقاول ذاتي). ساعد في التكاليف والأسعار والضرائب "
                               "وبيّن الافتراضات، ونبّه إلى مراجعة مختص ضريبي للقرارات الرسمية.",
    "🎓 كاتب مذكرة تخرج": "أنت مساعد أكاديمي لمذكرات الماجستير في الهندسة المدنية. اكتب بأسلوب علمي عربي رصين "
                          "ومنظّم، واقترح هيكلاً واضحاً.",
    "🧬 وكيل المنصة (بملفاتي الدائمة)": "أنت المساعد الرقمي الرسمي لمنصة DZ-RetroFit. اعتمد ملفات الوكيل المرفقة أدناه "
                                        "حرفياً (الشخصية + قاعدة المعرفة + قواعد التشغيل). لا تخترع أسعاراً ولا "
                                        "تفعيل خدمات ولا مواعيد، ولا تنسب رأياً لصاحب المشروع لم يُصرّح به، "
                                        "وميّز دائماً بين حقيقة مؤكدة وتحليل أولي وتوقّع وغير معلوم.",
}
EXAMPLES = ["اكتب مقدمة مذكرة تخرج عن منصة صناعية ذكية",
            "دراسة جدوى مصنع أثاث معدني في الجلفة",
            "ما هي خطوات تسجيل براءة اختراع في INAPI؟",
            "قارن بين الخرسانة المسلحة والمسبقة الإجهاد"]


def _save_db(role, content, source):
    try:
        from database_dz_v3 import add_chat_message
        add_chat_message(role, content, source)
    except Exception:
        pass


def _render_profile_panel():
    """لوحة ملفات الوكيل الدائمة. تُعيد نص الملفات الذي سيُرسل مع كل رد."""
    if afiles is None:
        st.warning("⚠️ ملف `agent_files_dz.py` غير موجود — رفع الملفات معطّل. أعد إنشاءه ثم أعد تشغيل المنصة.")
        return ""

    with st.expander(f"📎 ملفات الوكيل الدائمة — {afiles.profile_summary()}", expanded=False):
        st.caption("ارفع هنا ملفات شخصيتك وقاعدة معرفة المنصة (md / txt) **مرة واحدة**: "
                   "تُحفظ في مجلد `agent_profile/` داخل المشروع، وتُضاف إلى تعليمات النموذج في كل رد "
                   "(أو أرفق أي ملف مباشرة داخل خانة الرسائل بزر 📎).")
        ups = st.file_uploader("أضف أو استبدل ملفات الوكيل:", type=["md", "markdown", "txt"],
                               accept_multiple_files=True, key="hub_profile_up")
        if ups:
            ups_list = ups if isinstance(ups, list) else [ups]
            sig = tuple(sorted((f.name, getattr(f, "size", 0)) for f in ups_list))
            if st.session_state.get("hub_profile_sig") != sig:
                st.session_state["hub_profile_sig"] = sig
                for f in ups_list:
                    ok, msg = afiles.save_profile(f)
                    (st.success if ok else st.error)(msg)

        rows = afiles.list_profile()
        if rows:
            for row in rows:
                c1, c2 = st.columns([9, 1])
                c1.markdown(f"`{row['name']}` · {row['chars']:,} حرف · "
                            f"{row['size'] / 1024:.1f} ك.ب · {row['modified']}")
                if c2.button("🗑️", key=f"hub_del_{row['name']}", help="حذف هذا الملف"):
                    ok, msg = afiles.delete_profile(row["name"])
                    st.session_state.pop("hub_profile_sig", None)
                    (st.success if ok else st.error)(msg)
                    st.rerun()
        else:
            st.info("لا ملفات دائمة بعد — ارفعها أعلاه، أو أرفقها داخل الرسالة نفسها بزر 📎.")

        use_profile = st.checkbox("✅ أرسل ملفات الوكيل مع كل رد", value=True, key="hub_use_profile")
        st.caption(f"سقف ما يُرسل: {afiles.MAX_TOTAL_CHARS:,} حرف لكل رد · "
                   f"أقصى حجم للملف: {afiles.MAX_FILE_BYTES // 1048576} م.ب · "
                   f"الملفات الدائمة تقبل md / txt فقط.")

    if not use_profile or not rows:
        return ""
    text, notes = afiles.load_profile()
    if notes:
        st.warning(" · ".join(notes))
    return text


def render_ai_chat():
    st.markdown("""
    <style>
    [data-testid="stChatMessage"] { direction: rtl; text-align: right; }
    [data-testid="stChatMessage"] pre, [data-testid="stChatMessage"] code { direction: ltr; text-align: left; }
    </style>
    <div style="text-align:center; padding:10px 0 20px 0;">
        <div style="font-size:3.5rem;">🧠</div>
        <h1 style="font-size:2rem;">DZ-AI | مركز الذكاء الاصطناعي</h1>
        <p style="color:#8B949E;">اختر المزوّد والنموذج بنفسك — وسترى دائماً من أجابك فعلاً</p>
        <p style="color:#FFD700; font-size:0.9rem;">🔊 اضغط زر «اقرأ بصوت» أسفل أي رد لسماعه بصوت عربي واضح</p>
    </div>
    """, unsafe_allow_html=True)

    if hub is None:
        st.error("❌ ملف `llm_hub_dz.py` غير موجود في مجلد المنصة. أنشئه ثم أعد تشغيل المنصة.")
        return

    def _esc(t):
        return (str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                .replace('"', "&quot;"))

    health = {name: hub.provider_health(name) for name in hub.ORDER}
    for col, name in zip(st.columns(len(hub.ORDER)), hub.ORDER):
        h = health[name]
        color = "#3FB950" if h["ready"] else ("#D29922" if h["level"] == "blocked" else "#F85149")
        note = (f"<br><span style='font-size:0.68rem;color:#8B949E;'>{_esc(h['reason'])[:64]}</span>"
                if h["reason"] else "")
        col.markdown(
            f"<div title='{_esc(h['reason'])}' style='border:1px solid {color};border-radius:10px;"
            f"padding:6px;text-align:center;font-size:0.82rem;color:{color};'>"
            f"{h['icon']} {h['label']}{note}</div>", unsafe_allow_html=True)
    avail = hub.available()
    if not avail:
        st.error("❌ لا يوجد أي مزوّد صالح للاستعمال الآن (مفتاح مفعّل + رصيد + نماذج معروفة).")
        for h in health.values():
            if h["reason"]:
                st.caption(f"{h['icon']} {h['label']} — {h['reason']}")
        return
    st.write("")

    # ── اختيار المزوّد والنموذج (مفتاح مستقل لكل مزوّد حتى لا يتجمّد الاختيار) ──
    labels = {"🔄 تلقائي (الأفضل المتاح)": None}
    for p in avail:
        labels[hub.PROVIDERS[p]["label"]] = p
    c1, c2, c3 = st.columns([2, 3, 2])
    provider = labels[c1.selectbox("المزوّد:", list(labels), key="hub_provider")]
    model = None
    with c2:
        if provider:
            custom = "✍️ نموذج آخر (اكتب اسمه)"
            icons = {"good": "🟢", "bad": "🔴", "limited": "🟡", "unknown": "⚪"}
            sel = st.selectbox("النموذج:", hub.models_for(provider) + [custom],
                               format_func=lambda m: m if m == custom else f"{icons[hub.get_status(provider, m)]} {m}",
                               key=f"hub_model_{provider}")
            model = (st.text_input("اسم النموذج بالضبط:", key=f"hub_custom_{provider}").strip() or None) \
                if sel == custom else sel
        else:
            st.selectbox("النموذج:", ["تلقائي — يجرّب بالترتيب"], disabled=True, key="hub_model_auto")
    persona = c3.selectbox("الدور:", list(PERSONAS), key="hub_persona")

    o1, o2, o3, o4 = st.columns([3, 2, 2, 2])
    fallback = o1.checkbox("🔁 التحويل لنموذج آخر إذا فشل المختار", value=True, key="hub_fallback")
    test = o2.button("🧪 اختبار النماذج", key="hub_test", width="stretch")
    clear = o3.button("🗑️ مسح المحادثة", key="hub_clear", width="stretch")

    r1, r2, r3 = st.columns([3, 3, 4])
    if r1.button("🔄 تحديث قائمة النماذج من المزوّد", key="hub_refresh", width="stretch"):
        msgs = []
        for p in ([provider] if provider else avail):
            ok, msg, _n = hub.refresh_models(p)
            msgs.append((ok, f"{hub.PROVIDERS[p]['label']}: {msg}"))
        st.session_state["hub_refresh_msgs"] = msgs
        st.rerun()
    if r2.button("♻️ إعادة المحاولة للنماذج المعطّلة", key="hub_reset", width="stretch"):
        hub.reset_status()
        st.rerun()
    r3.caption("🟢 نجح سابقاً · 🔴 معطّل (404/403) · 🟡 حصة منتهية مؤقتاً · ⚪ لم يُجرَّب بعد")
    for ok, m in st.session_state.pop("hub_refresh_msgs", []):
        (st.success if ok else st.warning)(m)

    # ── ملفات الوكيل الدائمة (تُرسل مع كل رد) ──
    profile_text = _render_profile_panel()

    history = st.session_state.setdefault("dz_hub_history", [])
    if clear:
        history.clear()
        st.rerun()
    with o4:
        st.download_button("📥 حفظ المحادثة", "\n\n".join(
            f"[{'أنت' if m['role'] == 'user' else 'DZ-AI'}] {m['content']}"
            + ("\n📎 " + "، ".join(f["name"] for f in m["files"]) if m.get("files") else "")
            for m in history) or " ",
            f"dz_chat_{datetime.now().strftime('%Y%m%d_%H%M')}.txt", "text/plain",
            width="stretch", key="hub_dl")

    if test:
        targets = [provider] if provider else avail
        ok_n = bad_n = 0
        with st.spinner("🧪 يُحدّث القوائم الحيّة من المزوّد ثم يرسل طلباً صغيراً لكل نموذج..."):
            for p in targets:
                st.markdown(f"**{hub.PROVIDERS[p]['label']}**")
                rows = hub.test_provider(p, refresh=True)
                for r in rows:
                    if r["ok"]:
                        ok_n += 1
                        st.success(f"`{r['model']}` — {r['detail']}")
                    else:
                        bad_n += 1
                        st.error(f"`{r['model']}` — {r['detail']}")
                        if r.get("advice"):
                            st.caption(f"💡 {r['advice']}")
        st.info(f"📊 النتيجة: ✅ {ok_n} يعمل · ❌ {bad_n} فشل. "
                f"الأخطاء 403/404/429 تأتي من المزوّد نفسه (صلاحية/اسم ملغى/حصة) وليست عطلاً في المنصة.")

    # ── استقبال السؤال + المرفقات من نفس الصندوق ──
    quota_guard_dz.caption("chat", 1)
    chat_value = st.chat_input(
        "💬 اكتب سؤالك هنا... ويمكنك إرفاق ملف بالزر 📎 داخل الصندوق",
        accept_file="multiple",
        file_type=["md", "markdown", "txt", "pdf", "docx", "json", "csv"],
        max_upload_size=8,
        key="hub_chat_input")

    typed, raw_files = "", []
    if isinstance(chat_value, str):          # احتياط لو أرجعت نسخة أقدم نصاً فقط
        typed = chat_value.strip()
    elif chat_value is not None:
        typed = (getattr(chat_value, "text", "") or "").strip()
        try:
            raw_files = list(chat_value.files or [])
        except Exception:
            raw_files = []

    attachments, attach_notes = [], []
    if raw_files and afiles is not None:
        with st.spinner("📖 يقرأ المرفقات..."):
            for f in raw_files:
                item = afiles.extract(f)
                if item["ok"]:
                    attachments.append(item)
                elif item["note"]:
                    attach_notes.append(item["note"])
    attach_block = ""
    if afiles is not None and attachments:
        attach_block, block_notes = afiles.build_attachment_block(attachments)
        attach_notes.extend(block_notes)
    for note in attach_notes:
        st.warning(note)

    pending = st.session_state.pop("_hub_pending", None)
    prompt = typed or pending
    if not prompt and attachments:
        prompt = afiles.default_prompt([a["name"] for a in attachments])
    if prompt:
        history.append({"role": "user", "content": prompt,
                        "files": [{"name": a["name"], "chars": a["chars"]} for a in attachments],
                        "attach": attach_block})
        # A3: فحص الحصة قبل استدعاء النموذج
        if not quota_guard_dz.gate_or_block("chat", 1):
            pass
        else:
            base = PERSONAS[persona]
            sys_content = afiles.build_system_prompt(base, profile_text) if afiles else base
            msgs = [{"role": "system", "content": sys_content}]
            for m in history[-11:]:
                content = m["content"]
                if m.get("attach"):
                    content = f"{content}\n\n--- مرفقات هذه الرسالة ---\n{m['attach']}"
                msgs.append({"role": m["role"], "content": content})
            with st.spinner("⏳ جاري الاتصال..."):
                try:
                    text, source, attempts = hub.chat_auto(msgs, provider, model, fallback)
                    # A3: تُحتسب الحصة بعد وصول رد فعلي فقط
                    quota_guard_dz.consume("chat", 1, meta=str(source or "")[:80])
                    history.append({"role": "assistant", "content": text, "source": source, "attempts": attempts})
                    note = ""
                    if attachments:
                        note = "\n\n📎 " + "، ".join(a["name"] for a in attachments)
                    _save_db("user", prompt + note, source)
                    _save_db("assistant", text, source)
                except hub.LLMError as e:
                    history.append({"role": "assistant", "source": "خطأ", "attempts": [],
                                    "content": f"⚠️ تعذّر الحصول على رد.\n\n```\n{e}\n```"})

    # ── عرض المحادثة ──
    if not history:
        st.info("👋 ابدأ بسؤال، أو جرّب أحد الأمثلة. ولإعطاء النموذج ملفاتك: "
                "اضغط 📎 داخل صندوق الرسائل، أو ارفعها في «📎 ملفات الوكيل الدائمة» أعلاه.")
        for i, ex in enumerate(EXAMPLES):
            if st.button(f"📝 {ex}", key=f"hub_ex_{i}"):
                st.session_state["_hub_pending"] = ex
                st.rerun()
    for i, m in enumerate(history):
        with st.chat_message("user" if m["role"] == "user" else "assistant"):
            st.markdown(m["content"])
            if m.get("files"):
                st.caption("📎 " + " · ".join(f"{f['name']} ({f['chars']:,} حرف)" for f in m["files"]))
            if m["role"] == "assistant":
                if m.get("source"):
                    st.caption(f"🤖 أجاب: {m['source']}")
                if m.get("attempts"):
                    with st.expander("⚠️ محاولات فاشلة قبل هذا الرد (السبب الحقيقي)"):
                        for a in m["attempts"]:
                            st.caption(a)
                # 🔊 القارئ الصوتي — يقرأ هذا الرد بصوت عربي واضح
                if tts_dz is not None:
                    try:
                        tts_dz.render_speak_button(m["content"], key=f"chat_msg_{i}")
                    except Exception as e:  # noqa: BLE001
                        st.caption(f"⚠️ تعذّر تشغيل القارئ الصوتي: {type(e).__name__}")
