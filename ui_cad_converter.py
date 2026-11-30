# ui_cad_converter.py — DZ-RetroFit v25.20 — تحويل الصور إلى AutoCAD DXF
# ★ v25.20: ربط حزمة CAD-Pro (cad_pro_dz) بالواجهة: طبقات منظمة + نصوص MTEXT حقيقية + مقياس + صورة تحقق.
#   التتبع القديم (OpenCV) والذكاء الاصطناعي ما زالا متاحين كخيارين احتياطيين.
# ✅ جديد: وضع منتج/مخطط + خانة مواصفات + زر مقاسات يدوية/AI + جداول تعديل العناصر
import os
import sys
import shutil
import subprocess
import importlib.util
from typing import Dict
import pandas as pd
import streamlit as st
from datetime import datetime
import cad_converter_dz as cad
import quota_guard_dz  # A3 — حصص الاستخدام (التحويل يستهلك حصة "cad")
try:
    import cad_trace_cv_dz as trace
except Exception:
    trace = None
try:
    import llm_hub_dz as hub
except Exception:
    hub = None
try:
    import cad_pro_dz as pro            # v25.20 — الخط الاحترافي (يحتاج opencv + numpy + ezdxf)
    _PRO_ERR = ""
except Exception as _e:                 # لا يُسقط الصفحة؛ يُعرض سبب التعذّر للمستخدم
    pro = None
    _PRO_ERR = f"{type(_e).__name__}: {_e}"

_PRO_LABEL = "🏗️ CAD-Pro — مخططات إنشائية (محاور/أعمدة/قواعد/جسور) · موصى به"
_LOW_RES_PX = 1500                      # أقل من هذا غالباً تفشل قراءة الأبعاد


def _ocr_options():
    """يعيد (قاموس الخيارات، الخيار الافتراضي) حسب ما هو مثبّت فعلاً على الجهاز."""
    has_paddle = importlib.util.find_spec("paddleocr") is not None
    has_tess = bool(shutil.which("tesseract")) and importlib.util.find_spec("pytesseract") is not None
    opts = {"auto": "🤖 تلقائي (PaddleOCR ثم Tesseract)"}
    opts["paddle"] = "PaddleOCR — الأدق" + ("" if has_paddle else " (غير مثبّت)")
    opts["tesseract"] = "Tesseract — احتياطي أضعف" + ("" if has_tess else " (غير مثبّت)")
    opts["none"] = "بدون قراءة نصوص (الرسم بوحدة البكسل)"
    return opts, has_paddle, has_tess


def _resolve_ocr(choice: str, has_paddle: bool, has_tess: bool):
    if choice == "auto":
        if has_paddle:
            return "paddle"
        if has_tess:
            return "tesseract"
        return "none"
    return choice


# ── أدوات تحويل الكيانات إلى جداول قابلة للتعديل وبالعكس ──

def _num(df, cols):
    for c in cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def data_to_frames(data: Dict) -> Dict:
    ent = cad._norm_entities(data)
    lines_df = _num(pd.DataFrame(ent["lines"]), ["x1", "y1", "x2", "y2"])
    if lines_df.empty:
        lines_df = pd.DataFrame(columns=["x1", "y1", "x2", "y2", "layer"])

    polys_rows = []
    for pl in ent["polylines"]:
        pts_str = ";".join(f"{p[0]:.2f},{p[1]:.2f}" for p in pl["points"])
        polys_rows.append({"points": pts_str, "closed": pl["closed"], "layer": pl["layer"]})
    polys_df = pd.DataFrame(polys_rows)
    if polys_df.empty:
        polys_df = pd.DataFrame(columns=["points", "closed", "layer"])

    circles_df = _num(pd.DataFrame(ent["circles"]), ["cx", "cy", "r"])
    if circles_df.empty:
        circles_df = pd.DataFrame(columns=["cx", "cy", "r", "layer"])

    arcs_df = _num(pd.DataFrame(ent["arcs"]), ["cx", "cy", "r", "a0", "a1"])
    if arcs_df.empty:
        arcs_df = pd.DataFrame(columns=["cx", "cy", "r", "a0", "a1", "layer"])

    texts_df = pd.DataFrame(ent["texts"])
    if texts_df.empty:
        texts_df = pd.DataFrame(columns=["x", "y", "h", "rot", "content", "layer"])

    return {"lines": lines_df, "polylines": polys_df, "circles": circles_df,
            "arcs": arcs_df, "texts": texts_df}


def frames_to_data(frames: Dict, title: str = "", review_items: list = None) -> Dict:
    def clean_rows(df):
        if df is None or df.empty:
            return []
        df = df.dropna(how="all")
        rows = []
        for _, r in df.iterrows():
            row = {k: v for k, v in r.items() if pd.notna(v)}
            if row:
                rows.append(row)
        return rows

    lines = []
    for r in clean_rows(frames["lines"]):
        try:
            lines.append({"x1": float(r["x1"]), "y1": float(r["y1"]),
                          "x2": float(r["x2"]), "y2": float(r["y2"]),
                          "layer": str(r.get("layer", "0"))})
        except Exception:
            continue

    polylines = []
    for r in clean_rows(frames["polylines"]):
        pts = []
        for pair in str(r.get("points", "")).split(";"):
            parts = pair.split(",")
            if len(parts) == 2:
                try:
                    pts.append([float(parts[0]), float(parts[1])])
                except Exception:
                    pass
        if len(pts) >= 2:
            polylines.append({"points": pts,
                              "closed": str(r.get("closed", False)).lower() in ("true", "1", "yes"),
                              "layer": str(r.get("layer", "0"))})

    circles = []
    for r in clean_rows(frames["circles"]):
        try:
            circles.append({"cx": float(r["cx"]), "cy": float(r["cy"]),
                            "r": float(r["r"]), "layer": str(r.get("layer", "0"))})
        except Exception:
            continue

    arcs = []
    for r in clean_rows(frames["arcs"]):
        try:
            arcs.append({"cx": float(r["cx"]), "cy": float(r["cy"]), "r": float(r["r"]),
                         "start_deg": float(r.get("a0", 0)), "end_deg": float(r.get("a1", 90)),
                         "layer": str(r.get("layer", "0"))})
        except Exception:
            continue

    texts = []
    for r in clean_rows(frames["texts"]):
        try:
            content = str(r.get("content", "")).strip()
            if content:
                texts.append({"x": float(r["x"]), "y": float(r["y"]),
                              "height": float(r.get("h", 20)), "rotation": float(r.get("rot", 0)),
                              "content": content, "layer": str(r.get("layer", "A-TEXT"))})
        except Exception:
            continue

    return {"title": title, "units": "mm", "scale_note": "User-edited",
            "scale_verified": True, "lines": lines, "polylines": polylines,
            "circles": circles, "arcs": arcs, "texts": texts,
            "review": review_items or []}


# ── الواجهة الرئيسية ──

def render_cad_converter(VAULT_DIR):
    st.markdown("""
    <div style="text-align:center; padding:10px 0 20px 0;">
        <div style="font-size:3.5rem;">📐</div>
        <h1 style="font-size:2rem;">تحويل الصور إلى AutoCAD | Image → CAD</h1>
        <p style="color:#8B949E;">مخططات هندسية + صور منتجات — مع مقاسات تقريبية وتعديل يدوي قبل التصدير</p>
    </div>
    """, unsafe_allow_html=True)

    has_cv = bool(trace and trace.engine_available())
    try:
        has_ai = bool(cad._load_env_key("OPENROUTER_API_KEY")) or bool(hub and hub.available(vision=True))
    except Exception:       # v25.20: خلل في مزوّد واحد (مثل مزوّد غير معرّف في llm_hub) لا يُسقط الصفحة
        has_ai = bool(cad._load_env_key("OPENROUTER_API_KEY"))

    # ── 0) مولّد DXF من الأبعاد مباشرة (بدون صورة) ──
    with st.expander("🏗️ مولّد مخطط DXF من الأبعاد — بدون صورة (جديد)"):
        st.caption("يُنتج ملف DXF حقيقياً بوحدات المليمتر على طبقات WALLS / OPENINGS / DIM / TEXT — يفتح مباشرة في AutoCAD وLibreCAD.")
        dg1, dg2, dg3 = st.columns(3)
        dxf_w = dg1.number_input("العرض (ملم)", min_value=1000, max_value=50000, value=7000, step=500, key="dxf_w")
        dxf_d = dg2.number_input("العمق / الارتفاع (ملم)", min_value=1000, max_value=50000, value=5000, step=500, key="dxf_d")
        dxf_rooms = dg3.number_input("عدد الغرف", min_value=1, max_value=6, value=2, step=1, key="dxf_rooms")
        dg4, dg5 = st.columns(2)
        dxf_t = dg4.number_input("سماكة الجدار (ملم)", min_value=50, max_value=1000, value=200, step=50, key="dxf_t")
        dxf_door = dg5.number_input("عرض الباب (ملم)", min_value=500, max_value=3000, value=900, step=100, key="dxf_door")
        dxf_kind = st.radio(
            "نوع المخطط",
            ["🏗️ مسقط أفقي (Plan)", "🪟 واجهة (Elevation)", "🔲 شبكة أعمدة (Grid)"],
            horizontal=True, key="dxf_kind",
        )
        if st.button("📐 توليد ملف DXF", type="primary", key="dxf_gen"):
            try:
                from cad_dxf_generator_dz import (
                    generate_floor_plan, generate_elevation, generate_grid_plan,
                )
                out_dir = os.path.join(VAULT_DIR, "cad_generated")
                if dxf_kind.startswith("🏗️"):
                    path_dxf = generate_floor_plan(out_dir, dxf_w, dxf_d, dxf_t, dxf_rooms, dxf_door)
                elif dxf_kind.startswith("🪟"):
                    path_dxf = generate_elevation(out_dir, dxf_w, dxf_d, dxf_t)
                else:
                    path_dxf = generate_grid_plan(out_dir, dxf_w, dxf_d, 1000)
                st.session_state["dxf_last"] = path_dxf
                st.success("✅ تم توليد المخطط.")
            except Exception as exc:
                st.error(f"تعذّر التوليد: {type(exc).__name__}: {exc}")

        _last_dxf = st.session_state.get("dxf_last")
        if _last_dxf and os.path.exists(_last_dxf):
            with open(_last_dxf, "rb") as fh:
                st.download_button(
                    "⬇️ تحميل ملف DXF",
                    fh.read(),
                    file_name=os.path.basename(_last_dxf),
                    mime="application/dxf",
                    key="dxf_download",
                )
            st.caption(f"آخر ملف: {os.path.basename(_last_dxf)} · {os.path.getsize(_last_dxf):,} بايت")

    # ═══ الحالة في session_state ═══
    for k in ["cad_raw", "cad_norm", "cad_scale_info", "cad_est", "cad_frames", "cad_title", "cad_overlay"]:
        if k not in st.session_state:
            st.session_state[k] = None

    # ── 1) رفع الصورة ──
    col_up, col_set = st.columns([2, 1])

    with col_up:
        uploaded = st.file_uploader(
            "📎 ارفع صورة المخطط أو المنتج:",
            type=["png", "jpg", "jpeg", "webp"],
            key="cad_img_upload_v25",
        )
        if uploaded:
            st.image(uploaded, caption="📷 الصورة الأصلية", use_container_width=True)

    with col_set:
        st.markdown("#### ⚙️ الإعدادات")
        mode_label = st.radio("نوع الصورة:", [
            "🏗️ مخطط هندسي (مباني/طرق/مساحة)",
            "🪑 منتج / جسم (كرسي، باب، قطعة...)",
        ], key="cad_mode_v25")
        mode = "blueprint" if mode_label.startswith("🏗️") else "product"

        _engine_opts = [
            _PRO_LABEL,
            "🎯 تتبع OpenCV (الطريقة القديمة — أقل دقة)",
            "🤖 ذكاء اصطناعي فقط (تخمين الإحداثيات — أقل دقة)",
        ]
        _def_idx = 0 if (mode == "blueprint" and pro is not None) else (1 if has_cv else 2)
        engine_label = st.radio("طريقة التحويل:", _engine_opts, index=_def_idx, key="cad_engine_v2520")
        use_pro = engine_label == _PRO_LABEL
        use_cv = engine_label.startswith("🎯")
        detail, snap, ai_text = 2, True, False
        pro_cfg = {}
        if use_pro:
            if pro is None:
                st.warning(f"⚠️ CAD-Pro غير جاهز: {_PRO_ERR}")
                if st.button("📦 ثبّت المتطلبات (OpenCV + ezdxf)", key="cad_install_pro"):
                    with st.spinner("جاري التثبيت..."):
                        r = subprocess.run([sys.executable, "-m", "pip", "install", "opencv-python-headless",
                                            "numpy", "ezdxf", "--quiet"], capture_output=True, text=True, timeout=900)
                    st.success("✅ تم. أعد تشغيل المنصة.") if r.returncode == 0 else st.error(r.stderr[-300:])
            else:
                _ocr_opts, _has_paddle, _has_tess = _ocr_options()
                _ocr_choice = st.selectbox("قراءة الأبعاد والنصوص (OCR):", list(_ocr_opts.keys()),
                                           format_func=lambda k: _ocr_opts[k], key="cad_pro_ocr")
                _real = _resolve_ocr(_ocr_choice, _has_paddle, _has_tess)
                if _real == "none" and _ocr_choice != "none":
                    st.warning("⚠️ لا يوجد OCR مثبّت: سيُرسم الشكل لكن بلا أبعاد ولا مقياس حقيقي. "
                               "ثبّت PaddleOCR (زر بالأسفل).")
                if _real == "paddle" and not _has_paddle:
                    st.warning("⚠️ PaddleOCR غير مثبّت.")
                _lang_lbl = st.radio("لغة نصوص المخطط:", ["لاتينية (فرنسية/إنجليزية)", "عربية"],
                                     horizontal=True, key="cad_pro_lang")
                _unit = st.selectbox("وحدة أرقام الأبعاد في المخطط:", ["auto", "m", "cm", "mm"],
                                     format_func=lambda k: {"auto": "تلقائي", "m": "متر (3.60)", "cm": "سنتيمتر (360)",
                                                            "mm": "مليمتر (3600)"}[k], key="cad_pro_unit")
                if not _has_paddle and st.button("📦 ثبّت PaddleOCR (مرة واحدة، يحتاج إنترنت)", key="cad_install_paddle"):
                    with st.spinner("جاري التثبيت... قد يستغرق دقائق"):
                        r = subprocess.run([sys.executable, "-m", "pip", "install", "paddlepaddle", "paddleocr",
                                            "--quiet"], capture_output=True, text=True, timeout=1800)
                    st.success("✅ تم. أعد تشغيل المنصة (أول تشغيل يحمّل النماذج من الإنترنت).") \
                        if r.returncode == 0 else st.error(r.stderr[-300:])
                pro_cfg = {"ocr_backend": _real, "ocr_lang": "ar" if _lang_lbl == "عربية" else "en",
                           "dimension_unit": _unit}
                st.caption("ℹ️ يعمل حالياً على المخططات الإنشائية (محاور، أعمدة، قواعد، جسور). "
                           "مخططات التشطيبات والمعمارية التفصيلية لم تُضبط بعد.")
        elif use_cv and not has_cv:
            st.warning("⚠️ OpenCV غير مثبت. اضغط التثبيت أو نفّذ: pip install opencv-python-headless numpy")
            if st.button("📦 ثبّت OpenCV الآن", key="cad_install_cv"):
                with st.spinner("جاري التثبيت..."):
                    r = subprocess.run([sys.executable, "-m", "pip", "install", "opencv-python-headless", "numpy", "--quiet"],
                                       capture_output=True, text=True, timeout=900)
                st.success("✅ تم. أعد تشغيل المنصة.") if r.returncode == 0 else st.error(r.stderr[-300:])
        elif use_cv:
            detail = st.select_slider("حساسية التفاصيل:", options=[1, 2, 3], value=2,
                                      format_func=lambda v: {1: "رئيسية فقط", 2: "متوازنة", 3: "كل التفاصيل"}[v],
                                      key="cad_detail_v258")
            snap = st.checkbox("📐 اجعل الخطوط شبه المستقيمة أفقية/رأسية تماماً", value=(mode == "blueprint"),
                               key="cad_snap_v258")
            ai_text = st.checkbox("🔤 اقرأ النصوص بالذكاء (طلب واحد)", value=False, disabled=not has_ai,
                                  key="cad_aitext_v258")

        model_keys = ["auto"] + list(cad.VISION_MODELS.keys())
        model_key = st.selectbox(
            "نموذج التحليل:",
            model_keys,
            format_func=lambda k: "🤖 تلقائي (ينجح دائماً)" if k == "auto"
                                  else cad.VISION_MODELS[k]["label"],
            index=0, key="cad_model_sel_v25",
        )
        eff_model = "gemini-flash" if model_key == "auto" else model_key

        st.markdown("#### 📝 مواصفات الشيء في الصورة")
        specs = st.text_area(
            "اكتب وصفاً يساعد البحث والتحليل:",
            placeholder="مثال: كرسي خشبي للطعام، مقعد مربع، مسند ظهر بقضبان أفقية...",
            height=90, key="cad_specs_v25",
            label_visibility="collapsed",
        )

        st.markdown("#### 📏 المقاسات")
        strategy = st.radio("طريقة تحديد المقاس:", [
            "بدون مقاسات (وحدات رسم نسبية)",
            "✋ إدخال المقاسات يدوياً",
            "🤖 الذكاء الاصطناعي يبحث ويقدّر تقريبياً",
        ], key="cad_dim_strategy_v25")

        manual_w = manual_h = None
        if strategy.startswith("✋"):
            c1, c2 = st.columns(2)
            manual_w = c1.number_input("العرض (مم):", min_value=1.0, value=450.0, key="cad_mw_v25")
            manual_h = c2.number_input("الارتفاع (مم):", min_value=1.0, value=900.0, key="cad_mh_v25")

        st.info("💡 **نصائح:** صورة واضحة، خلفية بيضاء، بدون ميلان — دقة 1000px فأكثر.")

        convert = st.button("🚀 تحليل وتحويل إلى DXF", type="primary",
                            use_container_width=True, key="cad_convert_btn_v25")
        quota_guard_dz.caption("cad", 1)

    st.write("---")

    # ── 2) التحليل ──
    if uploaded and convert and not quota_guard_dz.gate_or_block("cad", 1):
        st.stop()
    if uploaded and convert:
        mime = {"png": "image/png", "jpg": "image/jpeg",
                "jpeg": "image/jpeg", "webp": "image/webp"}.get(
                uploaded.name.split(".")[-1].lower(), "image/png")

        st.session_state["cad_pro"] = None
        if use_pro:
            if pro is None:
                st.error("❌ CAD-Pro غير جاهز (ثبّت المتطلبات من الزر في الإعدادات أو اختر طريقة أخرى).")
                st.stop()
            with st.spinner("🏗️ CAD-Pro: يعدّل الميلان، يقرأ النصوص، يتتبع الخطوط، يحسب المقياس... "
                            "(قد يستغرق دقيقة؛ أول تشغيل لـ PaddleOCR يحمّل النماذج)"):
                result = pro.analyze_pro(uploaded.getvalue(), mime, pro.PipelineConfig(**pro_cfg))
        elif use_cv and has_cv:
            with st.spinner("🎯 يتتبع الخطوط بدقة البكسل..."):
                result = cad.analyze_precise(uploaded.getvalue(), mime, mode, specs, detail, ai_text, snap, eff_model)
        else:
            if not has_ai:
                st.error("❌ لا يوجد مفتاح ذكاء ولا OpenCV. ثبّت OpenCV (مجاني) أو أضف GOOGLE_GEMINI_API_KEY / OPENROUTER_API_KEY.")
                st.stop()
            with st.spinner("🔍 الذكاء الاصطناعي يقرأ الصورة ويستخرج العناصر... (30-90 ثانية)"):
                result = cad.analyze_drawing_image(
                    uploaded.getvalue(), mime, eff_model,
                    mode=mode, specs=specs, auto_product_fallback=True)

        if not result["success"]:
            st.error(f"❌ {result['error']}")
            st.info("💡 جرّب وضع 'تلقائي' أو وضع 'منتج/جسم'.")
            st.stop()

        data = result["data"]
        n = cad.count_entities(data)
        if n == 0:
            st.error("❌ لم يتمكن النموذج من استخراج أي عناصر من هذه الصورة.")
            st.info("💡 جرّب: صورة أوضح / وضع 'منتج/جسم' / نموذج GPT-4o.")
            st.stop()

        st.session_state["cad_raw"] = data
        if result.get("mode") == "blueprint_pro":
            st.session_state["cad_pro"] = {
                "dxf": result["dxf_bytes"], "stats": result.get("stats", {}), "warnings": result.get("warnings", []),
                "columns": result.get("column_centers", []), "name": getattr(uploaded, "name", "plan"),
            }
        # A3: تُحتسب الحصة بعد نجاح الاستخراج الفعلي فقط
        quota_guard_dz.consume("cad", 1, meta=str(result.get("model_used", ""))[:80])
        st.session_state["cad_overlay"] = result.get("overlay_png")
        st.session_state["cad_title"] = data.get("title", "")
        st.session_state["cad_norm"] = None
        st.session_state["cad_scale_info"] = None
        st.session_state["cad_est"] = None
        st.session_state["cad_frames"] = None

        st.success(f"✅ تم استخراج **{n} عنصراً** عبر {result['model_used']}")
        if result.get("auto_switched"):
            st.info("🔄 الصورة ليست مخططاً — تم التحويل تلقائياً لوضع 'منتج/جسم' (تتبع الكونتور).")

    raw = st.session_state["cad_raw"]

    if raw:
        report = cad.build_extraction_report(raw, "extracted")
        c = report["counts"]
        m1, m2, m3, m4, m5, m6 = st.columns(6)
        m1.metric("📏 خطوط", c["lines"])
        m2.metric("〰️ Polylines", c["polylines"])
        m3.metric("⭕ دوائر", c["circles"])
        m4.metric("🌈 أقواس", c["arcs"])
        m5.metric("📝 نصوص", c["texts"])
        m6.metric("🗂️ طبقات", c["layers"])

        if st.session_state.get("cad_overlay"):
            with st.expander("🔍 تحقق بصري: ما اكتشفه التتبع فوق صورتك", expanded=True):
                st.image(st.session_state["cad_overlay"], use_container_width=True)
                if st.session_state.get("cad_pro"):
                    st.caption("🔴 محاور · 🟢 أعمدة/قواعد (أخضر) · 🔵 جسور وجدران · 🟡 أبعاد ونصوص. "
                               "قارنها بصورتك: ما لا يظهر هنا لن يظهر في DXF.")
                else:
                    st.caption("🔴 جدران سميكة · 🟢 خطوط رفيعة · 🟠 كونتور · 🟣 دوائر — "
                               "إن فاتك خط فارفع «حساسية التفاصيل»، وإن ظهرت خطوط زائدة فخفّضها.")

        _pro_res = st.session_state.get("cad_pro")
        if _pro_res:
            _render_pro_result(_pro_res, VAULT_DIR, uploaded)
            _render_guide()
            return

        # ── 3) تطبيق المقاسات ──
        st.markdown("### 📏 تطبيق المقاسات الحقيقية")
        target_w = target_h = None

        if strategy.startswith("✋"):
            target_w, target_h = manual_w, manual_h
            st.info(f"✋ سيتم تطبيق مقاساتك: العرض {target_w} مم × الارتفاع {target_h} مم")

        elif strategy.startswith("🤖"):
            st.markdown("**🤖 البحث عن أبعاد تقريبية من الإنترنت**")
            if st.button("🔎 ابحث وقدّر الأبعاد الآن", key="cad_est_btn_v25"):
                with st.spinner("🌐 يبحث في الإنترنت عن الأبعاد النموذجية..."):
                    est = cad.search_and_estimate(specs or st.session_state["cad_title"] or "object")
                st.session_state["cad_est"] = est

            est = st.session_state["cad_est"]
            if est:
                if not est.get("success"):
                    st.error(f"❌ {est.get('error')}")
                else:
                    st.success(f"📐 تقدير: العرض {est.get('width_mm')} مم × "
                               f"الارتفاع {est.get('height_mm')} مم × "
                               f"العمق {est.get('depth_mm')} مم — ثقة: {est.get('confidence')} "
                               f"({'بحث ويب ✓' if est.get('searched_web') else 'من معرفة النموذج'})")
                    st.caption(f"ملاحظة: {est.get('note', '')}")
                    ec1, ec2 = st.columns(2)
                    ew = ec1.number_input("عدّل العرض (مم):", min_value=1.0,
                                          value=float(est.get("width_mm") or 450), key="cad_ew_v25")
                    eh = ec2.number_input("عدّل الارتفاع (مم):", min_value=1.0,
                                          value=float(est.get("height_mm") or 900), key="cad_eh_v25")
                    target_w, target_h = ew, eh

        if st.button("⚖️ تطبيق المقياس وبناء الجداول القابلة للتعديل",
                     key="cad_apply_scale_v25", use_container_width=True):
            res = cad.normalize_and_scale(raw, target_w, target_h)
            st.session_state["cad_norm"] = res["__data__"]
            st.session_state["cad_scale_info"] = res["__info__"]
            st.session_state["cad_frames"] = None
            st.balloons()

        info = st.session_state["cad_scale_info"]
        if info:
            st.caption(f"⚖️ معامل القياس: {info['scale_applied']:.4f} | "
                       f"الوحدات: {info['units']} | تم نقل الرسم للأصل (0,0)")

    # ── 4) جداول التعديل والإلحاق ──
    if st.session_state["cad_norm"]:
        st.markdown("---")
        st.markdown("### ✏️ تعديل / إلحاق العناصر (كل شيء قابل للتحرير)")
        st.info("💡 عدّل الأرقام مباشرة، احذف صفاً، أو أضف صفاً جديداً بالضغط على + ثم املأه. "
                "Polylines: النقاط بالصيغة x,y;x,y;x,y")

        if st.session_state["cad_frames"] is None:
            st.session_state["cad_frames"] = data_to_frames(st.session_state["cad_norm"])

        frames = st.session_state["cad_frames"]

        t1, t2 = st.tabs(["📏 خطوط", "〰️ Polylines"])
        with t1:
            frames["lines"] = st.data_editor(
                frames["lines"], num_rows="dynamic", use_container_width=True,
                key="ed_lines_v25")
        with t2:
            frames["polylines"] = st.data_editor(
                frames["polylines"], num_rows="dynamic", use_container_width=True,
                key="ed_polys_v25")

        t3, t4, t5 = st.tabs(["⭕ دوائر", "🌈 أقواس", "📝 نصوص"])
        with t3:
            frames["circles"] = st.data_editor(
                frames["circles"], num_rows="dynamic", use_container_width=True,
                key="ed_circles_v25")
        with t4:
            frames["arcs"] = st.data_editor(
                frames["arcs"], num_rows="dynamic", use_container_width=True,
                key="ed_arcs_v25")
        with t5:
            frames["texts"] = st.data_editor(
                frames["texts"], num_rows="dynamic", use_container_width=True,
                key="ed_texts_v25")

        review_default = "\n".join(
            st.session_state["cad_norm"].get("review", []) or [])
        review_text = st.text_area("⚠️ عناصر تحتاج مراجعة (سطر لكل عنصر):",
                                   value=review_default, height=80,
                                   key="cad_review_v25")

        # ── 5) بناء DXF النهائي ──
        st.markdown("---")
        if st.button("🔨 بناء ملف DXF النهائي من الجداول المعدّلة",
                     type="primary", use_container_width=True, key="cad_build_v25"):
            review_items = [l.strip() for l in review_text.split("\n") if l.strip()]
            final_data = frames_to_data(frames, st.session_state["cad_title"], review_items)
            n_final = cad.count_entities(final_data)
            if n_final == 0:
                st.error("❌ الجداول فارغة — أضف عناصر قبل البناء.")
                st.stop()

            with st.spinner("🔨 يبني ملف DXF..."):
                dxf_bytes = cad.build_dxf(final_data, scale=1.0)
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            fname = f"DZCAD_{ts}.dxf"
            st.session_state["cad_dxf"] = (dxf_bytes, fname, n_final)
            st.success(f"✅ تم بناء {fname} — يحتوي على {n_final} عنصراً "
                       f"({len(dxf_bytes):,} بايت)")

        if st.session_state.get("cad_dxf"):
            dxf_bytes, fname, n_final = st.session_state["cad_dxf"]
            d1, d2 = st.columns(2)
            with d1:
                st.download_button("📥 تحميل DXF (يفتح في AutoCAD)",
                                   dxf_bytes, fname, "application/dxf",
                                   use_container_width=True, key="cad_dl_v25")
            with d2:
                if st.button("💾 حفظ في خزنة المنصة", use_container_width=True,
                             key="cad_save_v25"):
                    os.makedirs(VAULT_DIR, exist_ok=True)
                    with open(os.path.join(VAULT_DIR, fname), "wb") as f:
                        f.write(dxf_bytes)
                    st.success(f"💾 تم الحفظ: {fname}")

            st.markdown("### 🖥️ معاينة الرسم الناتج")
            with st.spinner("🎨 يتم توليد المعاينة..."):
                preview = cad.render_preview_png(dxf_bytes)
            if preview:
                pc1, pc2 = st.columns(2)
                with pc1:
                    if uploaded:
                        st.image(uploaded, caption="الصورة الأصلية",
                                 use_container_width=True)
                with pc2:
                    st.image(preview, caption="الرسم CAD المستخرج",
                             use_container_width=True)
            else:
                st.info("ℹ️ المعاينة تتطلب ezdxf+matplotlib — الملف DXF جاهز للتحميل.")

            st.info("💡 في AutoCAD: كل عنصر في طبقته، قابل للتحديد والتعديل. "
                    "إذا بدا الرسم صغيراً اكتب Z ثم E (Zoom Extents).")

    _render_guide()


# ───────────────────────── نتيجة CAD-Pro (v25.20) ─────────────────────────
def _render_pro_result(pr: dict, VAULT_DIR, uploaded):
    stats, warns = pr.get("stats", {}), pr.get("warnings", [])
    per = stats.get("per_layer", {})
    W, H = (stats.get("size_px") or [0, 0])[:2]
    st.markdown("### 🏗️ نتيجة CAD-Pro")
    st.success(f"✅ {stats.get('lines', 0)} خط ({per.get('AXES', 0)} محور) · {stats.get('columns', 0)} عمود · "
               f"{stats.get('footings', 0)} قاعدة · {stats.get('bubbles', 0)} فقاعة محور · {stats.get('texts', 0)} نص")
    if W and max(W, H) < _LOW_RES_PX:
        st.warning(f"⚠️ الصورة صغيرة ({W}×{H} بكسل). لقراءة الأبعاد وتمييز النصوص الصغيرة ارفع الصورة الأصلية "
                   f"بدقة {_LOW_RES_PX}+ بكسل (لا لقطة شاشة).")
    if stats.get("scale_verified"):
        st.success(f"📏 المقياس مؤكَّد: {stats.get('mm_per_px', 0):.3f} مم/بكسل — طريقة «{stats.get('scale_method', '')}» "
                   f"(قراءات متفقة {stats.get('scale_support', '')}). الرسم بالمليمتر الحقيقي.")
    else:
        st.error("📏 المقياس غير مؤكَّد: الرسم بوحدة البكسل وليس بالمليمتر. السبب غالباً عدم قراءة أرقام الأبعاد "
                 "(OCR غير مثبّت أو الصورة صغيرة). لا تعتمد الأبعاد الناتجة.")
    for w in warns:
        st.warning(f"⚠️ {w}")

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    fname = f"DZCAD_PRO_{ts}.dxf"
    d1, d2 = st.columns(2)
    with d1:
        st.download_button("📥 تحميل DXF (طبقات AXES / COLUMNS_FOOTINGS / BEAMS_WALLS / TEXT_DIMENSIONS)",
                           pr["dxf"], fname, "application/dxf", use_container_width=True, key="cad_pro_dl")
    with d2:
        if st.button("💾 حفظ في خزنة المنصة", use_container_width=True, key="cad_pro_save"):
            os.makedirs(VAULT_DIR, exist_ok=True)
            with open(os.path.join(VAULT_DIR, fname), "wb") as f:
                f.write(pr["dxf"])
            st.success(f"💾 تم الحفظ: {fname}")

    cols = pr.get("columns") or []
    if cols:
        with st.expander(f"🧱 مراكز الأعمدة والقواعد ({len(cols)}) — بنفس إحداثيات DXF"):
            rows = [{"النوع": "قاعدة" if c.get("kind") == "footing" else "عمود",
                     "X": round(float(c.get("x_mm", 0)), 1), "Y": round(float(c.get("y_mm", 0)), 1),
                     "العرض": round(float(c.get("w_mm", 0)), 1), "الارتفاع": round(float(c.get("h_mm", 0)), 1),
                     "المقطع": c.get("label") or ""} for c in cols]
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    st.markdown("### 🖥️ معاينة الرسم الناتج")
    with st.spinner("🎨 يتم توليد المعاينة..."):
        preview = cad.render_preview_png(pr["dxf"])
    if preview:
        pc1, pc2 = st.columns(2)
        with pc1:
            if uploaded:
                st.image(uploaded, caption="الصورة الأصلية", use_container_width=True)
        with pc2:
            st.image(preview, caption="الرسم CAD المستخرج (من ملف DXF نفسه)", use_container_width=True)
    else:
        st.info("ℹ️ المعاينة تتطلب ezdxf+matplotlib — ملف DXF جاهز للتحميل.")
    st.info("💡 للتعديل افتح الملف في AutoCAD أو LibreCAD: كل نوع عنصر في طبقته. اكتب Z ثم E لإظهار كامل الرسم.")


def _render_guide():
    with st.expander("📖 دليل الاستخدام"):
        st.markdown("""
        **الخطوات:**
        1. 🏗️ اختر نوع الصورة: مخطط هندسي أو منتج/جسم
        2. 🏗️ للمخططات الإنشائية اختر **CAD-Pro** (الافتراضي): يقرأ الأبعاد ويحسب المقياس ويرسم على طبقات منظمة
        3. 🚀 حلّل ← قارن صورة التحقق بمخططك ← حمّل DXF
        4. للمنتجات والأجسام: استعمل الطرق الأخرى ثم عدّل الجداول وابنِ DXF

        **لأفضل نتيجة مع CAD-Pro:**
        - صورة أصلية بعرض 2000 بكسل فأكثر (لا لقطة شاشة)، بلا ظلال ولا ميلان كبير
        - ثبّت PaddleOCR مرة واحدة ليقرأ الأبعاد ويحسب المقياس الحقيقي

        **⚠️ صدق معك:**
        - التحويل من صورة إلى رسم لا يعطي «نسخة طبق الأصل» مضمونة: ما لم يظهر في صورة التحقق لن يكون في DXF
        - خطوط الجسور المتجاورة والأعمدة المهشّرة بكثافة قد تُفوَّت
        - AI لا يخترع عناصر غير واضحة — يسجّلها في قائمة المراجعة
        """)
