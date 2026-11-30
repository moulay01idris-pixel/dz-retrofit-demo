# ui_image_studio.py — DZ-RetroFit v25.18 — DZ-Image Studio (على نمط Playground)
# ★ v25.18 (الجزء 2/3): تبويب «🖋️ نص وشعار»: نص عربي حقيقي (خط Tajawal/Amiri + تشكيل صحيح) + شعار
#    فوق أي صورة، 4 تخطيطات إعلانية، وحفظ «هويتي» (اسم/تواصل/ألوان/خط/شعار) لتُملأ تلقائياً.
# ★ v25.17 (الجزء 1/3): واجهة بنمط Playground: برومت كبير + أنماط بنقرة + نسب أبعاد + محرك ظاهر
#    + بذرة قابلة للتثبيت + «لوحتي» (سجل دائم + مفضلة) + تنويع / إعادة استخدام / تكبير ×2 لكل صورة.
#    القوالب الجاهزة ما زالت متاحة كخيار اختياري.

import os
import base64
import random
import streamlit as st
from datetime import datetime
import image_engines_dz as img_eng
import image_templates_dz as tpl
import image_styles_dz as sty
import image_board_dz as board
import image_text_layer_dz as txl
try:
    import prompt_library_dz as plib   # v25.20 — مكتبة البرومتات الجاهزة
except Exception:                      # لا يُسقط الاستوديو أبداً
    plib = None

K = "pg27_"          # بادئة مفاتيح الواجهة
PAGE = 12            # عدد صور اللوحة في كل صفحة


# ───────────────────────── أدوات عامة ─────────────────────────
def _img_to_bytes(res: dict):
    """يحصل على bytes الصورة من النتيجة."""
    if res.get("local_path") and os.path.exists(res["local_path"]):
        with open(res["local_path"], "rb") as f:
            return f.read()
    if res.get("is_base64") and str(res.get("image_url", "")).startswith("data:"):
        try:
            return base64.b64decode(res["image_url"].split(",", 1)[1])
        except Exception:
            pass
    if res.get("image_url"):
        try:
            import requests as _r
            return _r.get(res["image_url"], timeout=120).content
        except Exception:
            pass
    return None


def _css():
    st.markdown("""
    <style>
    .dz-glass-panel {
        background: linear-gradient(145deg, rgba(22,27,34,0.78), rgba(10,12,16,0.9));
        border: 1px solid rgba(255,215,0,0.38);
        border-radius: 18px; padding: 14px 20px;
        backdrop-filter: blur(12px);
        box-shadow: 0 8px 40px rgba(0,0,0,0.55), inset 0 1px 0 rgba(255,215,0,0.12);
        margin-bottom: 12px;
    }
    .dz-glow-text { color:#FFD700; text-shadow:0 0 10px rgba(255,215,0,0.6); font-weight:800; margin:6px 0 2px 0; }
    .dz-gold-grid { border:1px solid rgba(255,215,0,0.55) !important; border-radius:16px !important; overflow:hidden !important; }
    </style>
    """, unsafe_allow_html=True)


def _quota_banner(report):
    if report.get("hf_quota_blocked"):
        left = img_eng._fmt_secs(report.get("hf_quota_left", 0))
        st.warning(
            f"⏳ حصة GPU المجانية عند Hugging Face انتهت (≈5 دقائق يومياً لكل الحساب). تتجدد بعد نحو {left}. "
            "لا مشكلة: سيحوّل الاستوديو تلقائياً إلى محرك بديل (Pollinations / Gemini)."
        )


def _toast(msg: str):
    try:
        st.toast(msg)
    except Exception:
        pass


# ───────────────────────── ردود الأزرار (تعمل قبل إعادة الرسم) ─────────────────────────
def _cb_reuse(meta: dict):
    """ينقل برومت/نمط/بذرة/أبعاد صورة سابقة إلى خانات الإنشاء."""
    if meta.get("prompt"):
        st.session_state[K + "prompt"] = str(meta["prompt"])
    if meta.get("style") in sty.STYLES:
        st.session_state[K + "style"] = meta["style"]
    if meta.get("aspect") in sty.ASPECT_KEYS:
        st.session_state[K + "aspect"] = meta["aspect"]
    if meta.get("seed") is not None:
        try:
            st.session_state[K + "seed"] = int(meta["seed"])
            st.session_state[K + "lock"] = True
        except Exception:
            pass
    st.session_state.pop(K + "tpl", None)
    _toast("✅ نُقلت الإعدادات إلى تبويب «إنشاء»")


def _cb_variation(meta: dict, engine: str, w: int, h: int):
    """يضع طلب تنويع (بذرة جديدة، نفس البرومت النهائي) في الطابور."""
    final = meta.get("prompt_used") or meta.get("prompt")
    if not final:
        return
    st.session_state[K + "queue"] = {
        "final_prompt": final, "display_prompt": meta.get("prompt", ""),
        "engine": meta.get("engine") or engine, "w": int(meta.get("w") or w), "h": int(meta.get("h") or h),
        "count": 1, "seed": random.randint(1, 2147483000), "mode": meta.get("mode") or "auto",
        "style": meta.get("style", "none"), "aspect": meta.get("aspect", ""), "plan": {},
        "template": meta.get("template", ""), "kind": "variation",
    }


def _cb_to_text(item_id: str):
    """ينقل صورة إلى تبويب «نص وشعار»."""
    st.session_state[K + "tl_mode"] = "من لوحتي"
    st.session_state[K + "tl_src"] = item_id
    _toast("🖋️ انتقل إلى تبويب «نص وشعار» لإضافة النص العربي")


def _cb_fav(item_id: str):
    board.toggle_fav(item_id)


def _cb_delete(item_id: str):
    board.delete_item(item_id)
    _toast("🗑️ حُذفت الصورة من لوحتي")


def _cb_more():
    st.session_state[K + "board_n"] = st.session_state.get(K + "board_n", PAGE) + PAGE


# ───────────────────────── التوليد ─────────────────────────
# ───────────────────────── مكتبة البرومتات (v25.20) ─────────────────────────
def _lib_label(key: str) -> str:
    if not key:
        return "— اختر برومتاً —"
    it = plib.get(key) if plib else None
    if not it:
        return key
    return f"{'🖼️ ' if it['needs_image'] else ''}{it['title']}"


def _cb_lib_pick():
    """عند اختيار برومت من المكتبة: يملأ خانة «برومت جاهز» بالنسخة المختصرة ويضبط الأبعاد."""
    prev = st.session_state.get(K + "lib_filled", "")
    key = st.session_state.get(K + "libkey", "")
    it = plib.get(key) if (plib and key) else None
    if not it:
        if prev and st.session_state.get(K + "custom", "") == prev:
            st.session_state[K + "custom"] = ""      # لا نمسح ما كتبه المستخدم بنفسه
        st.session_state[K + "lib_filled"] = ""
        return
    txt = it.get("short") or ""
    st.session_state[K + "custom"] = txt
    st.session_state[K + "lib_filled"] = txt
    if it.get("aspect") in sty.ASPECT_KEYS:
        st.session_state[K + "aspect"] = it["aspect"]


def _cb_lib_cat():
    st.session_state[K + "libkey"] = ""
    _cb_lib_pick()


def _render_library_picker():
    """يعرض اختيار البرومت داخل نفس الاستوديو (بلا قسم جديد)."""
    if plib is None:
        return
    items = plib.load_library()
    if not items:
        return
    st.markdown("**📚 مكتبة البرومتات الجاهزة**")
    c1, c2 = st.columns([1, 2])
    with c1:
        st.selectbox("القسم", [""] + plib.categories(items), key=K + "libcat", on_change=_cb_lib_cat,
                     format_func=lambda c: "— كل الأقسام —" if not c else c)
    pool = plib.items_in(st.session_state.get(K + "libcat", ""))
    with c2:
        st.selectbox("البرومت", [""] + [it["key"] for it in pool], key=K + "libkey",
                     on_change=_cb_lib_pick, format_func=_lib_label)
    sel = plib.get(st.session_state.get(K + "libkey", ""))
    if sel:
        short_n = len((sel.get("short") or "").split())
        st.caption(f"{sel['cat']} • الأبعاد المقترحة: {sel['aspect'] or '—'} • "
                   f"{sel['words']} كلمة (المختصر للمحرك: {short_n})")
        if sel["needs_image"]:
            st.warning("🖼️ هذا البرومت مكتوب لتحويل صورة موجودة (صورة ← صورة). هنا يُستعمل كوصف نصي فقط؛ "
                       "للنتيجة الدقيقة انسخه مع صورتك إلى Gemini أو ChatGPT.")
        if sel["long_only"]:
            st.info("برومت طويل جداً مخصص لـ Gemini/ChatGPT مع رفع الصورة، فلم يُملأ تلقائياً. انسخه من الأسفل.")
        if sel["has_vars"]:
            st.info("فيه خانات متغيرة (مثل الشخصية أو الاسم): عدّل الجملة الجاهزة في الخانة أدناه قبل التوليد.")
        if st.toggle("📋 عرض البرومت الكامل (للصقه في Gemini/ChatGPT)", key=K + "libfull"):
            st.code(sel["prompt"], language=None)
            if sel["negative"]:
                st.caption("ما لا نريده في الصورة: " + sel["negative"][:400])
    st.write("---")


def _generate(params: dict):
    """ينفّذ التوليد ويحفظ النتائج في اللوحة وفي حالة الجلسة."""
    with st.spinner("⏳ يولّد الصورة... (النسخة الأولى قد تستغرق نحو دقيقة)"):
        out = img_eng.generate_variants(
            params["final_prompt"], engine=params["engine"], width=params["w"], height=params["h"],
            count=params["count"], base_seed=params.get("seed"), mode=params.get("mode", "auto"),
            prompt_ready=True)
    results = out.get("results") or []
    raws = [_img_to_bytes(r) for r in results]
    ids = []
    if out.get("success"):
        for res, raw in zip(results, raws):
            iid = None
            if raw:
                iid = board.add_item(raw, {
                    "prompt": params.get("display_prompt", ""), "prompt_used": params["final_prompt"],
                    "engine": res.get("engine") or params["engine"],
                    "engine_label": res.get("engine_label", ""), "seed": res.get("seed"),
                    "style": params.get("style", "none"), "kind": params.get("kind", "gen"),
                    "mode": params.get("mode", "auto"), "aspect": params.get("aspect", ""),
                    "template": params.get("template", ""),
                })
            ids.append(iid)
    st.session_state[K + "last"] = {
        "out": out, "raws": raws, "ids": ids, "params": params,
        "ts": datetime.now().strftime("%Y%m%d_%H%M%S"),
    }


# ───────────────────────── عرض النتائج ─────────────────────────
def _render_last(VAULT_DIR):
    last = st.session_state.get(K + "last")
    if not last:
        return
    out = last["out"]
    params = last["params"]
    raws = last.get("raws") or []
    ids = last.get("ids") or []
    if not out.get("success"):
        st.error(f"❌ {out.get('error', 'فشل التوليد')}")
        st.info("💡 جرّب: «🔄 إعادة ضبط المحركات»، أو غيّر المحرك، أو أعد المحاولة بعد قليل.")
        return
    if out.get("notice"):
        st.info(f"ℹ️ {out['notice']}")
    results = out.get("results", [])
    st.success(f"✅ تم توليد {len(results)} نسخة عبر **{out.get('engine_label', '')}** — حُفظت تلقائياً في «🗂️ لوحتي»")
    plan = out.get("prompt_plan") or params.get("plan") or {}
    for n in (plan.get("notes_ar") or []):
        st.caption(f"📝 {n}")
    if out.get("prompt_used"):
        with st.expander("🔍 البرومت النهائي المُرسَل للمحرك"):
            st.code(out["prompt_used"], language="text")
            st.caption(f"عدد الكلمات: {len(str(out['prompt_used']).split())}")

    n = len(results)
    if n == 1:
        cols = [c for c in st.columns([1, 3, 1])][1:2]
    else:
        cols = st.columns(2)
    for idx, res in enumerate(results):
        raw = raws[idx] if idx < len(raws) else None
        iid = ids[idx] if idx < len(ids) else None
        with cols[idx % len(cols)]:
            if not raw:
                st.warning("تعذّر قراءة هذه النسخة.")
                continue
            st.markdown('<div class="dz-gold-grid">', unsafe_allow_html=True)
            st.image(raw, use_container_width=True)
            st.markdown('</div>', unsafe_allow_html=True)
            qa = res.get("qa") or {}
            if res.get("qa_summary"):
                if qa.get("verdict") == "reject":
                    st.error(f"{res['qa_summary']} — {' | '.join(qa.get('reasons_ar', []))}")
                elif qa.get("verdict") == "weak":
                    st.warning(f"{res['qa_summary']} — {' | '.join(qa.get('reasons_ar', []))}")
                else:
                    st.caption(res["qa_summary"])
            if res.get("seed") is not None:
                st.caption(f"🌱 البذرة: {res['seed']}")
            fname = f"DZIMG_{params['engine']}_{last['ts']}_{idx + 1}.png"
            item = board.get_item(iid) if iid else None
            meta = dict(item or {})
            meta.setdefault("prompt", params.get("display_prompt", ""))
            meta.setdefault("prompt_used", params["final_prompt"])
            meta.setdefault("style", params.get("style", "none"))
            meta.setdefault("seed", res.get("seed"))
            meta.setdefault("aspect", params.get("aspect", ""))
            meta["w"], meta["h"] = params["w"], params["h"]
            r1 = st.columns(3)
            with r1[0]:
                st.download_button("📥 تحميل", raw, fname, "image/png",
                                   use_container_width=True, key=f"{K}dl_{last['ts']}_{idx}")
            with r1[1]:
                if iid:
                    st.button("♥ مفضلة" if (item or {}).get("fav") else "♡ مفضلة", key=f"{K}fav_{last['ts']}_{idx}",
                              use_container_width=True, on_click=_cb_fav, args=(iid,))
            with r1[2]:
                if st.button("💾 خزنة", key=f"{K}vault_{last['ts']}_{idx}", use_container_width=True):
                    os.makedirs(VAULT_DIR, exist_ok=True)
                    with open(os.path.join(VAULT_DIR, fname), "wb") as f:
                        f.write(raw)
                    st.success(f"💾 تم الحفظ: {fname}")
            r2 = st.columns(3)
            with r2[0]:
                st.button("🎲 تنويع", key=f"{K}var_{last['ts']}_{idx}", use_container_width=True,
                          on_click=_cb_variation, args=(meta, params["engine"], params["w"], params["h"]),
                          help="نفس الفكرة ببذرة جديدة (يستهلك من الحصة)")
            with r2[1]:
                st.button("🔁 إعادة استخدام", key=f"{K}reuse_{last['ts']}_{idx}", use_container_width=True,
                          on_click=_cb_reuse, args=(meta,), help="انقل البرومت والنمط والبذرة إلى خانات الإنشاء لتعدّلها")
            with r2[2]:
                up_key = f"{K}up_{iid or (last['ts'] + str(idx))}"
                if st.button("🔍 تكبير ×2", key=f"{K}upbtn_{last['ts']}_{idx}", use_container_width=True,
                             help="تكبير كلاسيكي بحدّة خفيفة (ليس بالذكاء الاصطناعي) — مجاني وفوري"):
                    big = board.upscale_bytes(raw, 2.0)
                    if big:
                        st.session_state[up_key] = big
                        board.add_item(big, {**{k: meta.get(k) for k in ("prompt", "prompt_used", "engine",
                                              "engine_label", "seed", "style", "mode", "aspect")}, "kind": "upscale"})
                    else:
                        st.warning("الصورة كبيرة أصلاً — لا حاجة للتكبير.")
            if iid:
                st.button("🖋️ أضف نصاً عربياً وشعاراً", key=f"{K}totext_{last['ts']}_{idx}", use_container_width=True,
                          on_click=_cb_to_text, args=(iid,),
                          help="نص عربي حقيقي بدل الحروف المشوّهة التي تولّدها النماذج")
            if st.session_state.get(up_key):
                big = st.session_state[up_key]
                st.download_button("📥 تحميل النسخة المكبَّرة", big, fname.replace(".png", "_x2.png"), "image/png",
                                   use_container_width=True, key=f"{K}dlup_{last['ts']}_{idx}")
    st.info("💡 ارفع الصورة المناسبة في واجهة 🎨 3D Telepathy لتحويلها إلى نموذج ثلاثي الأبعاد.")


# ───────────────────────── لوحتي ─────────────────────────
def _render_board():
    fav_only = st.toggle("♥ المفضلة فقط", key=K + "favonly")
    items = board.list_items(fav_only=fav_only)
    if not items:
        st.info("لا توجد صور بعد. كل صورة تولّدها تُحفظ هنا تلقائياً.")
        return
    limit = st.session_state.get(K + "board_n", PAGE)
    st.caption(f"{len(items)} صورة • الأحدث أولاً")
    cols = st.columns(4)
    for i, it in enumerate(items[:limit]):
        iid = it["id"]
        with cols[i % 4]:
            th = board.read_bytes(iid, thumb=True)
            if th:
                st.image(th, use_container_width=True)
            tag = {"upscale": "🔍 مكبَّرة", "text": "🖋️ بنص"}.get(it.get("kind")) or sty.style_label(it.get("style", "none"))
            st.caption(f"{str(it.get('prompt') or '')[:48]} • {it.get('w')}×{it.get('h')} • {tag}")
            b = st.columns(3)
            with b[0]:
                st.button("♥" if it.get("fav") else "♡", key=f"{K}bfav_{iid}", on_click=_cb_fav, args=(iid,),
                          use_container_width=True, help="مفضلة")
            with b[1]:
                st.button("🔁", key=f"{K}breuse_{iid}", on_click=_cb_reuse, args=(it,),
                          use_container_width=True, help="إعادة استخدام الإعدادات في تبويب «إنشاء»")
            with b[2]:
                st.button("🗑️", key=f"{K}bdel_{iid}", on_click=_cb_delete, args=(iid,),
                          use_container_width=True, help="حذف")
            full = board.read_bytes(iid)
            if full:
                st.download_button("📥 تحميل", full, f"DZIMG_{iid}.png", "image/png",
                                   use_container_width=True, key=f"{K}bdl_{iid}")
    if len(items) > limit:
        st.button("⬇️ عرض المزيد", key=K + "more", on_click=_cb_more)


# ───────────────────────── نص وشعار ─────────────────────────
def _brand_defaults():
    """يملأ القيم الافتراضية من «هويتي» المحفوظة (مرة واحدة لكل جلسة)."""
    if st.session_state.get(K + "tl_init"):
        return
    b = board.load_brand()
    st.session_state[K + "tl_brand"] = b.get("brand", "")
    st.session_state[K + "tl_contact"] = b.get("contact", "")
    st.session_state[K + "tl_font"] = b.get("font", "tajawal") if b.get("font") in txl.FONTS else "tajawal"
    st.session_state[K + "tl_c1"] = b.get("color_main", "#FFFFFF")
    st.session_state[K + "tl_c2"] = b.get("color_accent", "#FFD700")
    st.session_state[K + "tl_c3"] = b.get("band_color", "#000000")
    st.session_state[K + "tl_logopos"] = b.get("logo_pos", "tr") if b.get("logo_pos") in ("tl", "tr", "bl", "br") else "tr"
    st.session_state[K + "tl_init"] = True


def _render_text_tab(VAULT_DIR):
    _brand_defaults()
    st.markdown('<p class="dz-glow-text">أضف نصاً عربياً حقيقياً وشعارك فوق أي صورة</p>', unsafe_allow_html=True)
    st.caption("النماذج تشوّه الحروف العربية، لذلك نكتب النص نحن بخط عربي سليم — فوري ومجاني ولا يستهلك الحصة.")

    # ── مصدر الصورة ──
    mode = st.radio("المصدر", ["من لوحتي", "رفع صورة"], horizontal=True, key=K + "tl_mode")
    raw, src_name = None, "image"
    if mode == "من لوحتي":
        items = board.list_items()[:40]
        if not items:
            st.info("لوحتك فارغة — ولّد صورة أولاً من تبويب «إنشاء» أو ارفع صورة.")
            return
        ids = [it["id"] for it in items]
        if st.session_state.get(K + "tl_src") not in ids:
            st.session_state[K + "tl_src"] = ids[0]
        by_id = {it["id"]: it for it in items}
        sid = st.selectbox("الصورة", ids, key=K + "tl_src", format_func=lambda i: (
            f"{by_id[i].get('ts', '')} — {str(by_id[i].get('prompt') or '')[:40]} ({by_id[i].get('w')}×{by_id[i].get('h')})"))
        raw = board.read_bytes(sid)
        src_name = sid
    else:
        up = st.file_uploader("ارفع صورة (PNG / JPG / WEBP)", type=["png", "jpg", "jpeg", "webp"], key=K + "tl_up")
        if up is not None:
            raw = up.getvalue()
            src_name = os.path.splitext(up.name)[0][:40]
    if not raw:
        st.info("اختر صورة للبدء.")
        return

    left, right = st.columns([1, 1], gap="large")
    with left:
        layout = st.radio("التخطيط", list(txl.LAYOUTS.keys()), key=K + "tl_layout",
                          format_func=lambda k: txl.LAYOUTS[k]["label"])
        title = st.text_input("العنوان", key=K + "tl_title", placeholder="مثال: فيلا حديثة للبيع في الجلفة")
        subtitle = st.text_input("سطر فرعي", key=K + "tl_sub", placeholder="مثال: 4 غرف • حديقة • واجهة حجر")
        brand = st.text_input("اسم مؤسستك", key=K + "tl_brand")
        contact = st.text_input("التواصل (هاتف / عنوان)", key=K + "tl_contact", placeholder="0555 12 34 56 — الجلفة")
        with st.expander("🎨 الخط والألوان والشعار", expanded=False):
            font_key = st.selectbox("الخط", list(txl.FONTS.keys()), key=K + "tl_font",
                                    format_func=lambda k: txl.FONTS[k]["label"])
            cc = st.columns(3)
            with cc[0]:
                c1 = st.color_picker("النص", key=K + "tl_c1")
            with cc[1]:
                c2 = st.color_picker("التمييز", key=K + "tl_c2")
            with cc[2]:
                c3 = st.color_picker("الشريط", key=K + "tl_c3")
            opacity = st.slider("كثافة الشريط", 0.2, 0.95, 0.65, key=K + "tl_op")
            align = st.radio("المحاذاة", ["center", "right", "left"], horizontal=True, key=K + "tl_align",
                             format_func={"center": "وسط", "right": "يمين", "left": "يسار"}.get)
            stroke = st.toggle("إطار حول الحروف (أوضح على الصور المزدحمة)", value=True, key=K + "tl_stroke")
            saved_logo = board.load_brand_logo()
            logo_up = st.file_uploader("شعارك (PNG بخلفية شفافة أفضل)", type=["png", "jpg", "jpeg", "webp"], key=K + "tl_logo")
            use_saved = False
            if saved_logo and logo_up is None:
                use_saved = st.toggle("استخدم شعاري المحفوظ", value=True, key=K + "tl_uselogo")
            lc = st.columns(2)
            with lc[0]:
                logo_pos = st.selectbox("موضع الشعار", ["tr", "tl", "br", "bl"], key=K + "tl_logopos",
                                        format_func={"tr": "أعلى اليمين", "tl": "أعلى اليسار",
                                                     "br": "أسفل اليمين", "bl": "أسفل اليسار"}.get)
            with lc[1]:
                logo_scale = st.slider("حجم الشعار", 0.08, 0.35, 0.16, key=K + "tl_logosz")
            logo_bytes = logo_up.getvalue() if logo_up is not None else (saved_logo if use_saved else None)
            if st.button("💾 احفظ هويتي (اسم/تواصل/ألوان/خط/شعار)", key=K + "tl_savebrand", use_container_width=True):
                ok = board.save_brand({"brand": brand, "contact": contact, "font": font_key, "color_main": c1,
                                       "color_accent": c2, "band_color": c3, "logo_pos": logo_pos},
                                      logo_bytes=logo_up.getvalue() if logo_up is not None else None)
                st.success("✅ حُفظت هويتك وستُملأ تلقائياً في كل جلسة" if ok else "⚠️ تعذّر حفظ الهوية")

    texts = {"title": title, "subtitle": subtitle, "brand": brand, "contact": contact}
    try:
        result = txl.compose(raw, layout=layout, texts=texts, font_key=font_key, color_main=c1,
                             color_accent=c2, band_color=c3, band_opacity=opacity, stroke=stroke,
                             align=align, logo_bytes=logo_bytes, logo_pos=logo_pos, logo_scale=logo_scale)
    except Exception as e:  # لا نُسقط الصفحة بسبب صورة غريبة
        result = None
        st.error(f"❌ تعذّر تركيب النص: {str(e)[:120]}")
    with right:
        if not result:
            st.warning("تعذّر قراءة الصورة.")
            return
        if not any(texts.values()) and logo_bytes is None:
            st.caption("اكتب عنواناً أو أضف شعاراً لتظهر المعاينة المعدّلة.")
        st.markdown('<div class="dz-gold-grid">', unsafe_allow_html=True)
        st.image(result, use_container_width=True)
        st.markdown('</div>', unsafe_allow_html=True)
        if not txl._RAQM:
            st.caption("ℹ️ يعمل النص العربي بالتشكيل اليدوي (arabic-reshaper) — النتيجة سليمة.")
        d1, d2 = st.columns(2)
        fname = f"DZIMG_text_{src_name}.png"
        with d1:
            st.download_button("📥 تحميل", result, fname, "image/png", use_container_width=True, key=K + "tl_dl")
        with d2:
            if st.button("🗂️ احفظ في لوحتي", key=K + "tl_tosave", use_container_width=True):
                nid = board.add_item(result, {"prompt": title or "تصميم بنص عربي", "kind": "text",
                                              "style": "none", "aspect": ""})
                st.success("✅ حُفظت في «لوحتي»" if nid else "⚠️ تعذّر الحفظ")


# ───────────────────────── الواجهة الرئيسية ─────────────────────────
def render_image_studio(VAULT_DIR):
    _css()
    st.markdown("""
    <div class="dz-glass-panel" style="text-align:center;">
        <div style="font-size:1.9rem;">🎨</div>
        <h1 style="font-size:1.5rem; margin:2px 0;">DZ-Image Studio | استوديو التصميم v25.20</h1>
        <p style="color:#8B949E; margin:0;">اكتب فكرتك ← ولّد ← أضف نصك العربي وشعارك. صورك محفوظة في «لوحتي».</p>
    </div>
    """, unsafe_allow_html=True)

    report = img_eng.get_image_studio_report()
    _quota_banner(report)

    tab_make, tab_text, tab_board = st.tabs(["✨ إنشاء", "🖋️ نص وشعار", "🗂️ لوحتي"])

    with tab_text:
        _render_text_tab(VAULT_DIR)

    with tab_board:
        _render_board()

    with tab_make:
        # ── البرومت ──
        st.markdown('<p class="dz-glow-text">① صف فكرتك</p>', unsafe_allow_html=True)
        text = st.text_area("وصفك:", height=110, key=K + "prompt", label_visibility="collapsed",
                            placeholder="مثال: فيلا حديثة بواجهة حجر أبيض وشرفة كبيرة عند الغروب")
        use_ai = st.toggle("✨ ترجمة وتحسين ذكي (Gemini — أدق للعربية)", value=True, key=K + "ai")

        # ── النمط ──
        st.markdown('<p class="dz-glow-text">② النمط</p>', unsafe_allow_html=True)
        style_key = st.radio("النمط", list(sty.STYLES.keys()), horizontal=True, key=K + "style",
                             format_func=sty.style_label, label_visibility="collapsed")

        # ── الأبعاد + المحرك + النسخ ──
        c1, c2 = st.columns([3, 2], gap="large")
        with c1:
            st.markdown('<p class="dz-glow-text">③ الأبعاد</p>', unsafe_allow_html=True)
            aspect = st.radio("الأبعاد", sty.ASPECT_KEYS, horizontal=True, key=K + "aspect",
                              format_func=sty.aspect_label, label_visibility="collapsed")
        with c2:
            st.markdown('<p class="dz-glow-text">④ المحرك والنسخ</p>', unsafe_allow_html=True)
            labels_map, choices = {}, []
            for k in img_eng.engine_keys(include_disabled=False):
                v = report["engines"].get(k, {})
                state = "🟢" if v.get("status") == "ready" else ("🟡" if v.get("status") == "blocked" else "⚪")
                labels_map[k] = f"{state} {v.get('label', k)}"
                choices.append(k)
            if not choices:
                choices = list(report["engines"].keys())
                for k, v in report["engines"].items():
                    labels_map[k] = v.get("label", k)
            default_idx = choices.index("flux_mma") if "flux_mma" in choices else 0
            engine = st.selectbox("المحرك", choices, index=default_idx, key=K + "engine",
                                  format_func=lambda k: labels_map.get(k, k), label_visibility="collapsed")
            ev = report["engines"].get(engine, {})
            st.caption(f"{ev.get('quality', '')} — {ev.get('cost_note', '')}")
            count = st.slider("عدد النسخ", 1, 4, 1, key=K + "count",
                              help="كل نسخة إضافية تستهلك من حصتك المجانية. ابدأ بنسخة واحدة.")

        # ── بذرة + قالب + إعدادات متقدمة ──
        s1, s2 = st.columns([1, 2])
        with s1:
            lock = st.toggle("🔒 ثبّت البذرة", key=K + "lock", help="نفس البذرة + نفس البرومت = نفس الصورة تقريباً")
        with s2:
            st.session_state.setdefault(K + "seed", 12345)
            seed_val = st.number_input("البذرة", min_value=0, max_value=2147483000,
                                       key=K + "seed", disabled=not lock, label_visibility="collapsed")

        tpl_keys = [""] + list(tpl.TEMPLATES.keys())
        with st.expander("🧩 قالب جاهز • 📚 مكتبة برومتات • ⚙️ إعدادات متقدمة"):
            _render_library_picker()
            tpl_key = st.selectbox(
                "قالب جاهز:", tpl_keys, key=K + "tpl",
                format_func=lambda k: "— بدون قالب —" if not k else
                f"{tpl.TEMPLATES[k]['icon']} {tpl.TEMPLATES[k]['label']}  ({tpl.TEMPLATES[k]['cat']})")
            headline, colors = "", []
            if tpl_key:
                T = tpl.TEMPLATES[tpl_key]
                st.caption(f"{T['desc']}  •  مثال: {T['example']}")
                headline = st.text_input("عنوان داخل الصورة (اختياري — بالإنجليزية فقط حالياً)", key=K + "head")
                if st.toggle("🎨 ألوان هويتي", value=False, key=K + "colors_on"):
                    cc1, cc2 = st.columns(2)
                    with cc1:
                        colors.append(st.color_picker("اللون 1", "#FFD700", key=K + "col1"))
                    with cc2:
                        colors.append(st.color_picker("اللون 2", "#1B6B6F", key=K + "col2"))
            custom_prompt = st.text_area(
                "برومت جاهز (للمحترفين — يتجاوز الوصف أعلاه؛ يُملأ تلقائياً عند اختيار برومت من المكتبة):", height=90, key=K + "custom",
                placeholder="الصق هنا برومت إنجليزي أو JSON طويل؛ سيُلخَّص تلقائياً.")
            if st.button("🔍 فحص حالة المحركات", key=K + "health"):
                with st.spinner("يفحص السيرفرات..."):
                    st.session_state[K + "health_res"] = img_eng.check_all_engines()
            for k, v in (st.session_state.get(K + "health_res") or {}).items():
                st.caption(f"{'✅' if v.get('ok') else '⚠️'} {img_eng._engine_label(k)} — {str(v.get('note', ''))[:90]}")
            st.caption(f"HF_TOKEN: {'✅' if report.get('hf_token') else '❌'} | Gemini: {'✅' if report.get('gemini') else '❌'}")

        w, h = sty.aspect_size(aspect)
        g1, g2 = st.columns([2, 1])
        with g1:
            generate = st.button("🚀 توليد", key=K + "gen", type="primary", use_container_width=True)
        with g2:
            if st.button("🔄 إعادة ضبط المحركات", key=K + "reset", use_container_width=True):
                img_eng.reset_status()
                st.session_state.pop(K + "last", None)
                st.success("تم إعادة ضبط حالة المحركات")
                st.rerun()

        queued = st.session_state.pop(K + "queue", None)
        if queued:
            _generate(queued)
        elif generate:
            subject = (text or "").strip()
            custom = (custom_prompt or "").strip()
            if len(subject) < 3 and len(custom) < 3:
                st.error("❌ اكتب وصفاً أولاً")
            else:
                mode = sty.style_mode(style_key)
                plan = {}
                if tpl_key and len(subject) >= 3 and not custom:
                    T = tpl.TEMPLATES[tpl_key]
                    mode = T["mode"]
                    with st.spinner("يبني برومت القالب..."):
                        plan = tpl.build_template_prompt(tpl_key, subject, colors=colors, headline=headline,
                                                         use_ai=use_ai, width=w, height=h)
                    final = plan["prompt"]
                else:
                    with st.spinner("يجهّز البرومت..."):
                        final, plan = img_eng._prepare_prompt(custom or subject, mode, "", w, h, use_ai, False)
                    final = sty.apply_style(final, style_key)
                _generate({
                    "final_prompt": final, "display_prompt": subject or custom[:200], "engine": engine,
                    "w": w, "h": h, "count": count, "seed": int(seed_val) if lock else None,
                    "mode": mode, "style": style_key, "aspect": aspect, "plan": plan,
                    "template": tpl_key, "kind": "gen",
                })

        if st.session_state.get(K + "last"):
            st.write("---")
            _render_last(VAULT_DIR)

    st.write("---")
    with st.expander("📖 دليل الاستخدام السريع"):
        st.markdown("""
        1. **اكتب فكرتك** بالعربية أو الإنجليزية (جملة قصيرة تصف الموضوع تكفي).
        2. **اختر النمط** (واقعي، سينمائي، عمارة، شعار…) و**الأبعاد**.
        3. اضغط **توليد**. كل صورة تُحفظ تلقائياً في «🗂️ لوحتي».
        4. تبويب **🖋️ نص وشعار**: اكتب العنوان وأرقام التواصل بخط عربي سليم وضع شعارك — فوري ومجاني.
        5. تحت كل صورة: **🎲 تنويع** (بذرة جديدة) • **🔁 إعادة استخدام** (تعديل الفكرة) • **🔍 تكبير ×2** • **♡ مفضلة**.

        6. **📚 المكتبة والقوالب** (داخل «قالب جاهز»): اختر برومتاً احترافياً (عمارة، داخلي، شعارات) أو قالباً هندسياً (قطعة غيار، منظر مفكك، رسم براءة، صابون، منتج غذائي…) ثم اكتب فكرتك فقط.

        **نصيحة:** نسخة واحدة تكفي غالباً. «🔒 ثبّت البذرة» تساعدك على تعديل كلمة واحدة في الوصف مع بقاء التكوين قريباً.
        """)
