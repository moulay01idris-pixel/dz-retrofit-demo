# -*- coding: utf-8 -*-
# ui_3d_telepathy.py — DZ-RetroFit v25.43 — 3D Telepathy
# ★ v25.43: تبويب «صورة ← قطع منفصلة» — فصل محلي بـu2net/OpenCV ثم لكل قطعة مجسم عبر السيرفر المجاني
# ★ v25.14: تحذير صادق عند تعذّر التلوين + عرض السبب (لا «ملوّن» كاذب) + تحديث نص الضمان
# ★ v25.13: ضمان ألوان المجسم (اختيار الملف الملوّن + تلوين بألوان الصورة إن بلا خامة) + تمرير الصورة للتلوين
# ★ v25.11: لوحة مفاتيح داخل المنصة (حفظ + اختبار بدون رصيد) لكل المحركات
# ★ v25.10: إصلاح خطأ CONFIG_ERROR (سيرفرا TRELLIS القديمان معطّلان) + فحص السيرفرات + خانة HF_TOKEN + اختيار الجودة
# ★ v25.9: تبويب جديد صورة→مجسم حقيقي (TRELLIS مجاني + عارض GLB + OBJ/STL) وهو الأول
# ★ v25.7: عدة صور بزوايا مختلفة | بحث مقاسات الويب | خانة محادثة لتعديل المجسم بنسخ وتراجع | عارض يُظهر الأسود
# ★ جديد: مجسم ثلاثي الأبعاد حقيقي وملوّن (محرك Primitives) + عارض تفاعلي + تحميل DXF/OBJ/STL
# المحركات السحابية (Tripo3D / Meshy / Hunyuan / Colab) صارت تبويباً مستقلاً
import os
import re
import sys
import json
import subprocess
import importlib
from datetime import datetime
import streamlit as st
import streamlit.components.v1 as components
import modules_3d_engine_dz as dz3d
import parts_split_3d_dz as parts3d  # v25.43 — صورة ← قطع منفصلة بمجسمات 3D
import modules_3d_primitives_dz as prim
import web_lookup_dz as webl
import quota_guard_dz  # A3 — حصص الاستخدام (كل مجسم ناجح يُحتسب)

try:
    import llm_hub_dz as hub
except Exception:
    hub = None


# ═══════════════════════════════════════════════════════════════
# 2) العارض التفاعلي ثلاثي الأبعاد (three.js) — يُدار بالفأرة
# ═══════════════════════════════════════════════════════════════
_VIEWER_TPL = """
<div id="v" style="width:100%;height:__H__px;background:#2B303B;border-radius:12px;position:relative;overflow:hidden;">
  <div id="msg" style="color:#8B949E;font-family:sans-serif;padding:20px;">⏳ جاري تحميل العارض...</div>
</div>
<script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>
<script>
(function(){
  var PARTS = __DATA__;
  var el = document.getElementById('v');
  if (typeof THREE === 'undefined') {
    el.innerHTML = '<p style="color:#F85149;padding:20px;font-family:sans-serif">تعذّر تحميل العارض (يلزم اتصال بالإنترنت). حمّل ملفات OBJ/DXF بدلاً منه.</p>';
    return;
  }
  el.innerHTML = '';
  var w = el.clientWidth, h = el.clientHeight;
  var scene = new THREE.Scene(); scene.background = new THREE.Color(0x2B303B);
  var camera = new THREE.PerspectiveCamera(40, w / h, 1, 200000);
  var renderer = new THREE.WebGLRenderer({antialias: true});
  renderer.setSize(w, h); el.appendChild(renderer.domElement);
  scene.add(new THREE.AmbientLight(0xffffff, 0.7));
  var d1 = new THREE.DirectionalLight(0xffffff, 0.8); d1.position.set(1, 2, 1.5); scene.add(d1);
  var d2 = new THREE.DirectionalLight(0xffffff, 0.35); d2.position.set(-1.5, -1, -1); scene.add(d2);
  scene.add(new THREE.HemisphereLight(0xffffff, 0x445066, 0.6));
  var group = new THREE.Group();
  PARTS.forEach(function(p){
    var c = p.center || [0, 0, 0], geo;
    if (p.primitive === 'cylinder') { geo = new THREE.CylinderGeometry(p.radius, p.radius, p.height, 40); }
    else { var s = p.size || [100, 100, 10]; geo = new THREE.BoxGeometry(s[0], s[2], s[1]); }
    var mat = new THREE.MeshStandardMaterial({color: new THREE.Color(p.color || '#808080'), roughness: 0.6, metalness: 0.15});
    var mesh = new THREE.Mesh(geo, mat);
    if (p.primitive === 'cylinder') {
      if (p.axis === 'x') mesh.rotation.z = Math.PI / 2;
      else if (p.axis === 'y') mesh.rotation.x = Math.PI / 2;
    }
    mesh.position.set(c[0], c[2], -c[1]);
    mesh.add(new THREE.LineSegments(new THREE.EdgesGeometry(geo),
      new THREE.LineBasicMaterial({color: 0x9AA4B2, transparent: true, opacity: 0.5})));
    group.add(mesh);
  });
  scene.add(group);
  var box = new THREE.Box3().setFromObject(group);
  var ctr = box.getCenter(new THREE.Vector3()), size = box.getSize(new THREE.Vector3());
  group.position.set(-ctr.x, -box.min.y, -ctr.z);
  var grid = new THREE.GridHelper(Math.max(size.x, size.z) * 2.2, 20, 0x555555, 0x222222); scene.add(grid);
  var target = new THREE.Vector3(0, size.y / 2, 0);
  var theta = 0.8, phi = 1.15, dist = Math.max(size.x, size.y, size.z) * 2.6;
  function upd() {
    camera.position.set(target.x + dist * Math.sin(phi) * Math.sin(theta),
                        target.y + dist * Math.cos(phi),
                        target.z + dist * Math.sin(phi) * Math.cos(theta));
    camera.lookAt(target); renderer.render(scene, camera);
  }
  var drag = false, lx = 0, ly = 0;
  function move(x, y) {
    theta -= (x - lx) * 0.01; phi = Math.min(Math.max(phi - (y - ly) * 0.01, 0.1), 3.0);
    lx = x; ly = y; upd();
  }
  el.addEventListener('mousedown', function(e){ drag = true; lx = e.clientX; ly = e.clientY; });
  window.addEventListener('mouseup', function(){ drag = false; });
  window.addEventListener('mousemove', function(e){ if (drag) move(e.clientX, e.clientY); });
  el.addEventListener('touchstart', function(e){ drag = true; lx = e.touches[0].clientX; ly = e.touches[0].clientY; });
  el.addEventListener('touchmove', function(e){ if (drag) { e.preventDefault(); move(e.touches[0].clientX, e.touches[0].clientY); } }, {passive: false});
  el.addEventListener('touchend', function(){ drag = false; });
  el.addEventListener('wheel', function(e){ e.preventDefault(); dist *= (e.deltaY > 0 ? 1.1 : 0.9); upd(); }, {passive: false});
  var light = false, btn = document.createElement('button');
  btn.textContent = '☀️ / 🌙 الخلفية';
  btn.style.cssText = 'position:absolute;top:8px;left:8px;z-index:5;padding:4px 10px;border-radius:8px;border:1px solid #888;background:#fff;cursor:pointer;font-size:12px;';
  btn.addEventListener('mousedown', function(e){ e.stopPropagation(); });
  btn.onclick = function(){ light = !light; var c = light ? 0xE9ECF1 : 0x2B303B;
    scene.background = new THREE.Color(c); el.style.background = light ? '#E9ECF1' : '#2B303B'; upd(); };
  el.appendChild(btn);
  upd();
})();
</script>
"""


def build_viewer_html(spec: dict, height: int = 460) -> str:
    keys = ("name", "primitive", "color", "size", "radius", "height", "axis", "center")
    parts = [{k: p.get(k) for k in keys} for p in spec.get("parts", [])]
    return _VIEWER_TPL.replace("__DATA__", json.dumps(parts)).replace("__H__", str(height))


# ═══════════════════════════════════════════════════════════════
# 3) عرض نتيجة المجسم الملوّن
# ═══════════════════════════════════════════════════════════════
def _show_result(res: dict):
    spec = res.get("spec", {})
    ov = res.get("overall") or {}
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("النوع", res.get("object_type", "-"))
    c2.metric("عدد الأجزاء", res.get("parts_count", 0))
    c3.metric("الأبعاد (مم)", f"{ov.get('width', '?')}×{ov.get('depth', '?')}×{ov.get('height', '?')}")
    c4.metric("قراءة الصورة", "✅ بالذكاء" if res.get("vision_used") else "⚠️ قياسي")
    if res.get("vision_used"):
        st.caption(f"🧠 المحرك: {spec.get('_vision_engine', 'OpenRouter')}")
    for w in res.get("warnings", []):
        if w:
            st.warning(w)

    st.markdown("##### 🖥️ العارض التفاعلي — اسحب بالفأرة للتدوير، والعجلة للتقريب")
    components.html(build_viewer_html(spec), height=480, scrolling=False)

    chips = "".join(
        f'<span style="display:inline-block;margin:3px;padding:4px 10px;border-radius:14px;'
        f'background:{c};color:#fff;text-shadow:0 0 3px #000;font-size:0.8rem;">{n}</span>'
        for n, c in (res.get("colors") or {}).items() if prim._hex_to_rgb(c))
    if chips:
        st.markdown("**🎨 الألوان المستخرجة من الصورة:**<br>" + chips, unsafe_allow_html=True)

    paths = res.get("paths", {})
    if paths.get("dxf_error"):
        st.warning(f"تعذّر إنشاء DXF: {paths['dxf_error']}")
    items = [("dxf", "📐 DXF ثلاثي", "application/dxf"), ("obj", "🧊 OBJ ملوّن", "text/plain"),
             ("stl", "🖨️ STL للطباعة", "model/stl"), ("preview", "🖼️ معاينة PNG", "image/png")]
    cols = st.columns(len(items) + 1)
    for col, (k, label, mime) in zip(cols, items):
        p = paths.get(k)
        if p and os.path.exists(p):
            with open(p, "rb") as f:
                col.download_button(label, f.read(), os.path.basename(p), mime,
                                    key=f"dl_{k}", use_container_width=True)
        else:
            col.button(f"{label} ✖", disabled=True, key=f"dlx_{k}", use_container_width=True)
    cols[-1].download_button("🐍 كود البناء (.py)", res.get("python_code", ""),
                             os.path.basename(res.get("code_path", "builder.py")), "text/x-python",
                             key="dl_code", use_container_width=True)
    if paths.get("obj"):
        st.caption(f"📁 الملفات محفوظة في: {os.path.dirname(paths['obj'])}")

    with st.expander("💡 كيف أرى الألوان والمجسم في AutoCAD؟"):
        st.markdown("""
        1. افتح ملف **DXF** في AutoCAD.
        2. اكتب الأمر `VSCURRENT` واختر **Shaded** (أو من زاوية النافذة: 2D Wireframe ← Shaded).
        3. اضغط على مكعب **ViewCube** (أعلى اليمين) لتدوير المجسم.
        4. الألوان محفوظة على **الطبقات (Layers)** — يمكنك تغيير لون أي طبقة من لوحة Layers.
        """)
    with st.expander("🐍 كود بايثون التنفيذي (يعمل لوحده بدون المنصة)"):
        st.code(res.get("python_code", ""), language="python")


# ═══════════════════════════════════════════════════════════════
# 3) تبويب المجسم الحقيقي: عدة صور + مقاسات الويب + تعديل بالمحادثة (v25.7)
# ═══════════════════════════════════════════════════════════════
ANGLES = {"أمام": "front", "خلف": "back", "يمين": "right side", "يسار": "left side",
          "أعلى": "top", "أسفل": "bottom", "زاوية 3/4": "three-quarter"}
_MIME = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp"}
EDIT_EXAMPLES = ["اجعل الارتفاع أكبر بـ 20%", "لوّن الغطاء بالأحمر", "أضف مقبضاً معدنياً في الأمام",
                 "احذف الأرجل الخلفية", "اجعل الجسم أكثر سماكة"]


def _mime_of(name: str) -> str:
    return _MIME.get(name.rsplit(".", 1)[-1].lower(), "image/png")


def _dims_panel(default_name: str):
    """البحث عن مقاسات المنتج في الويب أو إدخالها يدوياً. يعيد known_dims بالمم."""
    with st.expander("📏 المقاسات الحقيقية — ابحث في الويب أو أدخلها يدوياً", expanded=True):
        st.caption("إن كان الشيء منتجاً معروفاً (مثل خرطوشة Panasonic KX-MB1900) يبحث النظام عن مقاساته. "
                   "تأكد منها من ورقة المنتج قبل الاعتماد — 0 تعني «غير معروف».")
        q = st.text_input("اسم/موديل المنتج للبحث:", value=default_name, key="dim_query")
        b1, b2 = st.columns(2)
        if b1.button("🌐 ابحث عن المقاسات في الويب", key="dim_search", use_container_width=True):
            with st.spinner("🌐 جاري البحث وقراءة الصفحات..."):
                st.session_state["dz_dim_search"] = webl.find_product_dimensions(q)
        res = st.session_state.get("dz_dim_search")
        if res:
            if not res["ok"]:
                st.warning(res["error"])
            else:
                labels = [f"{c['w']:g} × {c['d']:g} × {c['h']:g} مم — ظهر {c['count']} مرة — "
                          f"{(c['sources'][0] if c['sources'] else '')[:60]}" for c in res["candidates"]]
                pick = st.radio("المرشّحون (الترتيب: عرض × عمق × ارتفاع):", range(len(labels)),
                                format_func=lambda i: labels[i], key="dim_pick")
                if st.button("✅ استخدم هذا المقاس", key="dim_use"):
                    c = res["candidates"][pick]
                    st.session_state["prim_w"], st.session_state["prim_d"], st.session_state["prim_h"] = \
                        float(c["w"]), float(c["d"]), float(c["h"])
                if b2.button("🧠 اطلب من الذكاء اختيار الأرجح", key="dim_llm", use_container_width=True):
                    ai = webl.ask_llm_for_dimensions(q, res.get("snippets", []))
                    if ai:
                        st.session_state["prim_w"], st.session_state["prim_d"], st.session_state["prim_h"] = \
                            ai["w"], ai["d"], ai["h"]
                        st.success(f"اقترح {ai['w']:g}×{ai['d']:g}×{ai['h']:g} مم ({ai['confidence']}) — {ai['notes']}")
                    else:
                        st.info("لم يستطع الذكاء تحديد مقاس واضح من النتائج.")
                with st.expander("📄 مقتطفات البحث"):
                    for sn in res.get("snippets", []):
                        st.caption(sn)
        d1, d2, d3 = st.columns(3)
        w = d1.number_input("العرض (مم):", min_value=0.0, step=5.0, key="prim_w")
        d = d2.number_input("العمق (مم):", min_value=0.0, step=5.0, key="prim_d")
        h = d3.number_input("الارتفاع (مم):", min_value=0.0, step=5.0, key="prim_h")
    return {"width": w, "depth": d, "height": h}


def _push_version(res: dict, label: str):
    vs = st.session_state.setdefault("dz_prim_versions", [])
    vs.append({"res": res, "label": label})
    st.session_state["dz_prim_result"] = res


def _edit_panel(VAULT_DIR):
    """خانة المحادثة تحت المجسم: كل طلب يعدّل المواصفات ثم يعيد البناء والتصدير."""
    versions = st.session_state.get("dz_prim_versions", [])
    if not versions:
        return
    cur = versions[-1]["res"]
    st.markdown("---")
    st.markdown("#### 💬 عدّل المجسم بالحديث مع الذكاء الاصطناعي حتى تصل للنموذج النهائي")
    st.caption(f"النسخة الحالية: **{len(versions)}** — كل تعديل ينتج نسخة جديدة ويمكنك التراجع عنها.")

    for m in st.session_state.get("dz_prim_chat", []):
        with st.chat_message("user" if m["role"] == "user" else "assistant"):
            st.markdown(m["text"])

    pending = st.session_state.pop("dz_prim_pending", None)
    with st.form("prim_edit_form", clear_on_submit=True):
        text = st.text_area("✍️ ماذا تريد أن يتغير؟", height=80, key="prim_edit_text",
                            placeholder="مثال: أضف زراً أخضر على الغطاء، واجعل الجسم أطول بـ 20%")
        submit = st.form_submit_button("✏️ طبّق التعديل", type="primary")
    instr = (pending or (text if submit else "") or "").strip()

    cols = st.columns(len(EDIT_EXAMPLES))
    for i, ex in enumerate(EDIT_EXAMPLES):
        if cols[i].button(ex, key=f"prim_ex_{i}", use_container_width=True):
            st.session_state["dz_prim_pending"] = ex
            st.rerun()

    if instr:
        chat = st.session_state.setdefault("dz_prim_chat", [])
        recent = [m["text"] for m in chat if m["role"] == "user"][-3:]
        with st.spinner("🧠 الذكاء يعدّل المجسم..."):
            r = prim.edit_spec_with_ai(cur["spec"], instr, recent)
        chat.append({"role": "user", "text": instr})
        if not r["success"]:
            chat.append({"role": "assistant", "text": f"⚠️ {r['error']}"})
        else:
            n = len(versions) + 1
            base = st.session_state.get("dz_prim_base", "dz_model")
            with st.spinner("🧱 إعادة البناء والتصدير..."):
                new = prim.finish_pipeline(r["spec"], "", os.path.join(VAULT_DIR, "models_3d"),
                                           f"{base}_v{n}", True)
            if new.get("success"):
                _push_version(new, f"v{n}: {instr[:40]}")
                d = r["diff"]
                summary = (f"➕ {len(d['added'])}  ➖ {len(d['removed'])}  ✏️ {len(d['changed'])}")
                chat.append({"role": "assistant",
                             "text": f"✅ {r['explanation'] or 'تم التعديل'}  \n`{summary}` — بواسطة {r['source']}"})
            else:
                chat.append({"role": "assistant", "text": f"⚠️ تعذّر البناء: {new.get('error')}"})
        st.rerun()

    st.markdown("##### 📏 ضبط المقاسات بدقة (بدون ذكاء — فوري)")
    ov = cur.get("overall") or {}
    e1, e2, e3, e4 = st.columns([1, 1, 1, 1])
    nw = e1.number_input("العرض", min_value=0.0, value=float(ov.get("width") or 0), step=5.0, key=f"edit_w_{len(versions)}")
    nd = e2.number_input("العمق", min_value=0.0, value=float(ov.get("depth") or 0), step=5.0, key=f"edit_d_{len(versions)}")
    nh = e3.number_input("الارتفاع", min_value=0.0, value=float(ov.get("height") or 0), step=5.0, key=f"edit_h_{len(versions)}")
    if e4.button("📐 طبّق المقاسات", key="edit_apply_dims", use_container_width=True):
        n = len(versions) + 1
        base = st.session_state.get("dz_prim_base", "dz_model")
        new = prim.finish_pipeline(cur["spec"], "", os.path.join(VAULT_DIR, "models_3d"), f"{base}_v{n}", True,
                                   known_dims={"width": nw, "depth": nd, "height": nh})
        if new.get("success"):
            _push_version(new, f"v{n}: مقاسات {nw:g}×{nd:g}×{nh:g}")
            st.session_state.setdefault("dz_prim_chat", []).append(
                {"role": "assistant", "text": f"📏 ضُبطت المقاسات إلى {nw:g} × {nd:g} × {nh:g} مم"})
            st.rerun()
        else:
            st.error(new.get("error"))

    u1, u2 = st.columns(2)
    if len(versions) > 1 and u1.button("↩️ تراجع إلى النسخة السابقة", key="prim_undo", use_container_width=True):
        versions.pop()
        st.session_state["dz_prim_result"] = versions[-1]["res"]
        if st.session_state.get("dz_prim_chat"):
            st.session_state["dz_prim_chat"].append({"role": "assistant", "text": "↩️ تم التراجع للنسخة السابقة"})
        st.rerun()
    u2.success("✅ حين يعجبك النموذج حمّل ملفاته من الأزرار أعلاه — هذه هي النسخة النهائية.")


def _tab_primitives(VAULT_DIR):
    st.markdown("#### 🧊 مجسم ثلاثي الأبعاد حقيقي وملوّن — مجاني وبدون كرت شاشة قوي")
    st.info("ارفع صورة واحدة أو عدة صور من زوايا مختلفة (أمام/جانب/أعلى)، أو اكتب اسم منتج معروف. "
            "ثم عدّل المجسم بالحديث مع الذكاء حتى يصبح نهائياً.")
    rep = prim.get_primitives_engine_report()
    missing = [n for n in ("trimesh", "ezdxf") if not rep.get(n)]
    if missing:
        st.error(f"⚠️ مكتبات ناقصة: {', '.join(missing)}")
        if st.button("📦 تثبيت المكتبات الناقصة الآن", key="prim_install"):
            with st.spinner("جاري التثبيت (دقيقة تقريباً)..."):
                r = subprocess.run([sys.executable, "-m", "pip", "install", "trimesh", "numpy",
                                    "ezdxf", "matplotlib", "--quiet"],
                                   capture_output=True, text=True, timeout=900)
            importlib.invalidate_caches()
            if r.returncode == 0:
                st.success("✅ تم التثبيت. اضغط 'تحويل' من جديد، وإن ظهر الخطأ أعد تشغيل المنصة.")
            else:
                st.error(r.stderr[-400:])
    if hub is None or not hub.available(vision=True):
        st.warning("⚠️ لا يوجد مفتاح لتحليل الصور (GOOGLE_GEMINI_API_KEY أو OPENROUTER_API_KEY). "
                   "سيُبنى مجسم قياسي من الوصف فقط.")

    left, right = st.columns([2, 1])
    images = []
    with left:
        ups = st.file_uploader("📎 ارفع صورة أو عدة صور للشيء (حتى 6 زوايا):",
                               type=["png", "jpg", "jpeg", "webp"], accept_multiple_files=True, key="prim_imgs")
        ups = list(ups or [])[:6]
        if ups:
            names = list(ANGLES)
            for i, u in enumerate(ups):
                c1, c2 = st.columns([1, 2])
                c1.image(u, width=110)
                ang = c2.selectbox(f"زاوية الصورة {i + 1}:", names, index=min(i, len(names) - 1),
                                   key=f"prim_ang_{i}")
                images.append((u.getvalue(), _mime_of(u.name), ANGLES[ang]))
            if len(ups) > 1:
                st.caption("📸 سيُحلَّل كل شيء معاً: الأمام للعرض والارتفاع، الجانب للعمق، الأعلى للمسقط.")
    with right:
        name = st.text_input("🏷️ اسم المجسم / موديل المنتج:", placeholder="Panasonic KX-MB1900 toner",
                             key="prim_name")
        notes = st.text_area("📏 ملاحظات (اختياري):", placeholder="لون خشب جوز، بدون أرجل",
                             height=90, key="prim_notes")
        owns_image = st.checkbox(
            "أقرّ بأنني أملك الصور المرفوعة أو حق استخدامها.", key="prim_owns",
            help="رفع صورة لا تملكها قد ينتهك حق المؤلف. أنت المسؤول عن الصور التي ترفعها.",
        )
        go = st.button("🚀 حوّل إلى مجسم 3D", key="prim_go", type="primary", use_container_width=True)
        quota_guard_dz.caption("model3d", 1)

    known = _dims_panel(name)

    if go:
        if not images and not name.strip():
            st.warning("⚠️ ارفع صورة أو اكتب اسم المنتج أولاً")
        elif images and not owns_image:
            st.error("⛔ لا يمكن بناء مجسم من صور قبل الإقرار بملكيتها.")
        elif not quota_guard_dz.gate_or_block("model3d", 1):
            pass
        else:
            os.makedirs(VAULT_DIR, exist_ok=True)
            if ups:
                with open(os.path.join(VAULT_DIR, "TELEPATHY_" + os.path.basename(ups[0].name)), "wb") as f:
                    f.write(ups[0].getbuffer())
            base = "dz_" + (re.sub(r"[^A-Za-z0-9_]+", "_", name).strip("_") or "model") + \
                   "_" + datetime.now().strftime("%H%M%S")
            with st.spinner("🧠 تحليل الصور وبناء المجسم..."):
                res = prim.multi_image_to_3d_pipeline(
                    images, f"{name} {notes}".strip(), os.path.join(VAULT_DIR, "models_3d"), base, known)
            st.session_state["dz_prim_versions"] = []
            st.session_state["dz_prim_chat"] = []
            st.session_state["dz_prim_base"] = base
            if res.get("success"):
                # A3: تُحتسب الحصة بعد نجاح البناء فقط
                quota_guard_dz.consume("model3d", 1, meta="primitives")
                _push_version(res, "v1: النسخة الأولى")
            else:
                st.session_state["dz_prim_result"] = res

    res = st.session_state.get("dz_prim_result")
    if res:
        if res.get("success"):
            st.success("✅ تم بناء المجسم ثلاثي الأبعاد الملوّن")
            _show_result(res)
            _edit_panel(VAULT_DIR)
        else:
            st.error(f"❌ {res.get('error', 'خطأ غير معروف')}")
            for w in res.get("warnings", []):
                if w:
                    st.warning(w)



# ═══════════════════════════════════════════════════════════════
# 4) صورة → مجسم حقيقي (مثل Meshy) — v25.9: محرك مجاني TRELLIS + عارض GLB + OBJ/STL
# ═══════════════════════════════════════════════════════════════
QUALITY_LABELS = {"⚖️ متوازنة (موصى بها)": "balanced", "🏆 عالية (أبطأ)": "high", "⚡ سريعة": "fast"}
CLOUD_ENGINES = {"🆓 مجاني: TRELLIS / TRELLIS.2 / Hunyuan3D (تلقائي)": "trellis_free", "🤖 تلقائي (Tripo إن وُجد مفتاح، وإلا مجاني)": "auto",
                 "🎯 Tripo3D (مفتاح — 2000 رصيد مجاني لأول مرة)": "tripo3d", "🚀 Meshy (مفتاح مدفوع)": "meshy",
                 "🐉 Replicate (مفتاح + اسم النموذج)": "hunyuan3d", "🏠 TripoSR محلي (يحتاج GPU)": "triposr_local",
                 "☁️ Colab (سكربت)": "colab"}


def _install_libs_button(key: str, pkgs):
    if st.button("📦 تثبيت المكتبات الناقصة الآن", key=key):
        with st.spinner("جاري التثبيت (دقيقة تقريباً)..."):
            r = subprocess.run([sys.executable, "-m", "pip", "install", *pkgs, "--quiet"],
                               capture_output=True, text=True, timeout=900)
        importlib.invalidate_caches()
        if r.returncode == 0:
            st.success("✅ تم التثبيت. أعد تشغيل المنصة (أغلق نافذة الأوامر وشغّل Launch من جديد) ثم جرّب.")
        else:
            st.error(r.stderr[-400:])


def _store_cloud_result(glb_path: str, engine: str, name: str, height_mm: float):
    conv = dz3d.convert_glb(glb_path, height_mm)
    st.session_state["dz_cloud_result"] = {"glb": glb_path, "conv": conv, "engine": engine, "name": name}


def _show_cloud_result():
    res = st.session_state.get("dz_cloud_result")
    if not res or not os.path.exists(res["glb"]):
        return
    conv = res["conv"]
    st.success("✅ المجسم جاهز — اسحب بالفأرة للتدوير")
    c1, c2, c3 = st.columns(3)
    c1.metric("المحرك", str(res["engine"]).upper())
    c2.metric("عدد الوجوه", f"{conv.get('faces', 0):,}" if conv.get("faces") else "-")
    sz = conv.get("size_mm")
    c3.metric("الأبعاد (مم)", f"{sz[0]:g}×{sz[1]:g}×{sz[2]:g}" if sz else "-")
    components.html(dz3d.glb_viewer_html(res["glb"], 520), height=600, scrolling=False)
    items = [("glb", "📦 GLB (ملوّن)", "model/gltf-binary"), ("obj", "🧊 OBJ", "text/plain"), ("stl", "🖨️ STL للطباعة", "model/stl")]
    for col, (k, label, mime) in zip(st.columns(len(items)), items):
        path = conv.get(k) or (res["glb"] if k == "glb" else "")
        if path and os.path.exists(path):
            with open(path, "rb") as f:
                col.download_button(label, f.read(), os.path.basename(path), mime,
                                    key=f"cdl_{k}_{os.path.basename(path)}", use_container_width=True)
        else:
            col.button(f"{label} ✖", disabled=True, key=f"cdlx_{k}", use_container_width=True)
    if conv.get("error"):
        st.warning(conv["error"])
        _install_libs_button("cloud_install_trimesh", ["trimesh", "numpy"])
    st.caption(f"📁 محفوظ في: {os.path.dirname(res['glb'])} — GLB يفتح في Blender/Windows 3D Viewer، "
               f"و STL للطباعة ثلاثية الأبعاد، و OBJ لبرامج التعديل.")


KEY_FIELDS = [("HF_TOKEN", "🆓 Hugging Face (يرفع حصة المحرك المجاني)", True),
              ("TRIPO3D_API_KEY", "🎯 Tripo3D", True),
              ("MESHY_API_KEY", "🚀 Meshy (الـ API للخطط المدفوعة)", True),
              ("REPLICATE_API_TOKEN", "🐉 Replicate", True),
              ("REPLICATE_3D_MODEL", "🐉 نموذج Replicate (اختياري، الافتراضي firtoz/trellis)", False)]


def _keys_panel():
    """حفظ المفاتيح في .env + اختبارها بدون استهلاك رصيد + فحص السيرفرات المجانية. لا تُعرض المفاتيح أبداً."""
    st.caption("ألصق المفتاح مرة واحدة ← «احفظ». يُخزَّن في ملف .env على جهازك فقط ولا يظهر هنا. "
               "اترك الخانة فارغة لإبقاء المفتاح الحالي.")
    cols = st.columns(2)
    for i, (env, label, secret) in enumerate(KEY_FIELDS):
        have = bool(dz3d._load_env_key(env))
        with cols[i % 2]:
            val = st.text_input(f"{label} {'✅ محفوظ' if have else '— غير موجود'}", type="password" if secret else "default",
                                key=f"keyin_{env}")
            if st.button("💾 احفظ", key=f"keysave_{env}"):
                if val.strip():
                    if dz3d.save_env_key(env, val.strip()):
                        st.success("✅ تم الحفظ")
                        st.rerun()
                    else:
                        st.error("تعذّر الحفظ — أضفه يدوياً في .env")
                else:
                    st.warning("الخانة فارغة")
    b1, b2 = st.columns(2)
    if b1.button("🧪 اختبر المفاتيح (بدون استهلاك رصيد)", key="cloud_test_keys", use_container_width=True):
        with st.spinner("جاري الاختبار..."):
            for r_ in dz3d.test_keys():
                if not r_["has_key"]:
                    st.info(f"➖ {r_['engine']}: لا يوجد مفتاح")
                else:
                    (st.success if r_["ok"] else st.error)(f"{'✅' if r_['ok'] else '❌'} {r_['engine']}: {r_['detail']}")
    if b2.button("🩺 افحص السيرفرات المجانية", key="cloud_check_spaces", use_container_width=True):
        with st.spinner("جاري الفحص..."):
            for r_ in dz3d.check_free_spaces():
                (st.success if r_["ok"] else st.error)(f"{'✅' if r_['ok'] else '❌'} {r_['space']} — {r_['stage']}")


def _tab_cloud(VAULT_DIR):
    st.markdown("#### 🚀 حوّل صورة إلى مجسم 3D حقيقي بجودة تشبه Meshy — مجاناً")
    st.info("المحرك المجاني سلسلة **TRELLIS / TRELLIS.2 / trellis-community / Hunyuan3D** تعمل على سيرفرات سحابية "
            "فيها GPU، فلا تحتاج كرت شاشة قوياً. "
            "أفضل النتائج: **جسم واحد، خلفية سادة، إضاءة واضحة**. الجودة قريبة من Meshy لكنها ليست مطابقة دائماً.")
    rep = dz3d.get_system_3d_report()
    cards = [("🆓 TRELLIS / Hunyuan3D", rep["trellis_free"], "جاهز" if rep["trellis_free"] else "ثبّت gradio_client"),
             ("🎯 Tripo3D", rep["tripo3d_api"], "مفتاح موجود" if rep["tripo3d_api"] else "بدون مفتاح"),
             ("🚀 Meshy", rep["meshy_api"], "مفتاح موجود" if rep["meshy_api"] else "مدفوع"),
             ("🐉 Replicate", rep["hunyuan3d_api"], "جاهز" if rep["hunyuan3d_api"] else "غير مُعدّ"),
             ("🏠 TripoSR", rep["triposr_local_possible"], f"{rep['vram_gb']:.1f}GB VRAM")]
    for col, (label, ok, note) in zip(st.columns(5), cards):
        col.markdown(f"<div style='text-align:center;border:1px solid {'#3FB950' if ok else '#F85149'};"
                     f"border-radius:10px;padding:8px;'><b style='color:#FFD700'>{label}</b><br>"
                     f"<span style='font-size:0.75rem;color:#8B949E'>{note}</span></div>", unsafe_allow_html=True)
    if not rep["trellis_free"]:
        st.error("⚠️ مكتبة gradio_client ناقصة (لازمة للمحرك المجاني).")
        _install_libs_button("cloud_install_gradio", ["-U", "gradio_client", "trimesh", "numpy"])
    elif not rep["hf_token"]:
        st.caption("💡 لو ظهر خطأ «انتهت الحصة»: أنشئ حساباً مجانياً في huggingface.co وأضف في ملف .env سطر HF_TOKEN=مفتاحك.")
    st.caption("🎨 **ضمان الألوان (v25.14):** إن أعاد السيرفر مجسماً بلا خامة (أبيض/رمادي)، نختار الملف الذي يحمل "
               "الخامة، ثم نلوّن رؤوس المجسم بألوان صورتك المرفوعة. وإن تعذّر التلوين تظهر لك **السبب** — "
               "لا نقول «ملوّن» ومجسمك رمادي.")

    with st.expander("🔑 مفاتيح المحركات + 🩺 فحص السيرفرات (مرة واحدة فقط)"):
        _keys_panel()
    left, right = st.columns([2, 1])
    with left:
        up = st.file_uploader("📎 ارفع صورة الجسم (واحد، خلفية سادة):", type=["png", "jpg", "jpeg", "webp"], key="cloud_img")
        if up:
            st.image(up, width=320)
            st.caption("🎨 ألوان المجسم تُؤخذ من الصورة المرفوعة — لتغيير اللون ولّد الصورة من تبويب "
                       "«🎨 Image Studio» (برومبت الألوان) ثم ارفعها هنا.")
    with right:
        name = st.text_input("🏷️ اسم النموذج:", key="cloud_name")
        label = st.selectbox("⚙️ المحرك:", list(CLOUD_ENGINES), key="cloud_engine")
        engine = CLOUD_ENGINES[label]
        quality = QUALITY_LABELS[st.selectbox("🎚️ الجودة:", list(QUALITY_LABELS), key="cloud_quality")]
        hmm = st.number_input("📏 الارتفاع الحقيقي بالمم (اختياري، 0 = بدون):", min_value=0.0, step=5.0, key="cloud_hmm")
        owns_image = st.checkbox(
            "أقرّ بأنني أملك هذه الصورة أو حق استخدامها.", key="cloud_owns",
            help="توليد مجسم من صورة لا تملكها قد ينتهك حق المؤلف. أنت المسؤول عن الصورة التي ترفعها.",
        )
        go = st.button("🚀 حوّل إلى 3D", key="cloud_go", type="primary", use_container_width=True)
        quota_guard_dz.caption("model3d", 1)

    if go:
        if not up:
            st.warning("⚠️ ارفع صورة أولاً")
        elif not owns_image:
            st.error("⛔ لا يمكن التوليد قبل الإقرار بملكية الصورة (أو حق استخدامها).")
        elif not quota_guard_dz.gate_or_block("model3d", 1):
            pass
        else:
            os.makedirs(VAULT_DIR, exist_ok=True)
            out_dir = os.path.join(VAULT_DIR, "models_3d")
            img_path = os.path.join(VAULT_DIR, "TELEPATHY_" + os.path.basename(up.name))
            with open(img_path, "wb") as f:
                f.write(up.getbuffer())
            mname = name or "dz_model"
            bar = st.progress(0, text="⏳ بدء المعالجة...")

            def cb(p, t):
                bar.progress(max(0, min(int(p), 100)) / 100, text=f"⏳ {t}")

            result = dz3d.generate_3d_unified(img_path, mname, engine, out_dir, cb, quality)
            if not result.get("success"):
                bar.empty()
                if result.get("errors"):
                    st.error("❌ لم ينجح أي سيرفر مجاني:")
                    for e_ in result["errors"]:
                        st.caption(f"• {e_}")
                else:
                    st.error(f"❌ {result.get('error', 'فشل غير معروف')}")
                if result.get("need_install"):
                    _install_libs_button("cloud_install_gradio2", ["-U", "gradio_client", "trimesh", "numpy"])
                else:
                    st.info("💡 افتح «🩺 فحص السيرفرات» أعلاه، أو أضف HF_TOKEN، أو أعد المحاولة بعد دقائق. "
                            "لو كان gradio_client قديماً اضغط تثبيت المكتبات (يحدّثه).")
            elif result.get("is_colab"):
                bar.empty()
                st.success("✅ تم إنشاء سكربت Google Colab")
                with st.expander("📋 انسخ هذا الكود إلى Google Colab", expanded=True):
                    st.code(result["colab_code"][:3000] + "\n# ... (الصورة مضمّنة في الملف المحمّل)", language="python")
                if result.get("colab_script_path") and os.path.exists(result["colab_script_path"]):
                    with open(result["colab_script_path"], "r", encoding="utf-8") as f:
                        st.download_button("📥 تحميل سكربت Colab", f.read(), f"dz_colab_{result['task_id']}.py", "text/x-python")
            else:
                actual = result.get("actual_engine", result.get("engine"))
                model_url = result.get("model_url", "")
                if not model_url:   # محرك غير متزامن (Tripo / Meshy / Replicate) → ننتظر النتيجة
                    st.session_state.setdefault("dz3d_tasks", []).append(
                        {"task_id": result["task_id"], "engine": actual, "model_name": mname,
                         "status": "processing", "created": datetime.now().isoformat()})
                    st_ = dz3d.wait_for_model(result["task_id"], actual, timeout=300, interval=4, on_progress=cb)
                    if dz3d.is_done(st_):
                        model_url = st_["model_url"]
                    elif st_.get("timeout"):
                        bar.empty()
                        st.warning(f"⏱️ لم تنتهِ المهمة بعد. تابعها من تبويب 🔄 بالمعرّف: {result['task_id']}")
                    else:
                        bar.empty()
                        st.error(f"❌ {st_.get('error') or st_.get('status', 'فشل')}")
                color_notes = []
                glb = (dz3d.download_model(model_url, out_dir, mname, img_path, color_notes)
                       if model_url else "")
                if glb:
                    bar.progress(1.0, text="✅ اكتمل")
                    # A3: تُحتسب الحصة بعد تنزيل ملف مجسم فعلي فقط
                    quota_guard_dz.consume("model3d", 1, meta=str(engine)[:40])
                    # ★ v25.14: نفحص الملف نفسه (كل المحركات) لا رسالة المحرك فقط
                    if not dz3d.glb_has_real_color(glb):
                        reason = (result.get("color_note")
                                  or (color_notes[0] if color_notes else "")
                                  or "الصورة أو الهندسة لا تسمح بالتلوين")
                        st.warning(f"🎨 المجسم بلا ألوان: {reason} — جرّب صورة بخلفية سادة وألوان واضحة.")
                    _store_cloud_result(glb, actual, mname, hmm)
                elif model_url:
                    bar.empty()
                    st.error("❌ تعذّر تنزيل ملف النموذج.")
                    st.markdown(f"[🔗 رابط النموذج]({model_url})")
    _show_cloud_result()


def _tab_tracking(VAULT_DIR):
    st.markdown("#### 🔄 متابعة المهام والتحقق من الحالة")
    tasks = st.session_state.get("dz3d_tasks", [])[-10:]
    manual = "— إدخال يدوي —"
    mapping = {f"{t['task_id']} · {t['engine']}": (t["task_id"], t["engine"]) for t in tasks}
    pick = st.selectbox("اختر من مهامك الأخيرة:", [manual] + list(mapping), key="trk_pick")
    if pick == manual:
        c1, c2 = st.columns([3, 1])
        task_id = c1.text_input("معرّف المهمة (Task ID):", key="trk_id").strip()
        engine = c2.selectbox("المحرك:", ["tripo3d", "trellis_free", "meshy", "hunyuan3d", "triposr_local", "colab", "dzai"],
                              key="trk_engine")
    else:
        task_id, engine = mapping[pick]

    if st.button("🔍 التحقق من الحالة", key="trk_btn") and task_id:
        if not re.fullmatch(r"[A-Za-z0-9_\-]{8,}", task_id):
            st.warning("⚠️ هذا ليس معرّف مهمة صحيحاً. انسخه من رسالة النجاح بعد التحويل.")
            return
        if task_id.startswith("colab_"):
            st.info("☁️ مهمة Colab: شغّل الكود في Google Colab، لا يوجد تحقق تلقائي.")
            files = [f for f in (os.listdir(VAULT_DIR) if os.path.isdir(VAULT_DIR) else [])
                     if f.startswith(task_id) and f.endswith(".py")]
            if files:
                with open(os.path.join(VAULT_DIR, files[0]), "r", encoding="utf-8") as f:
                    st.code(f.read(), language="python")
            return
        with st.spinner("جاري التحقق..."):
            status = dz3d.check_3d_status_unified(task_id, engine)
        if not status.get("success"):
            st.error(f"❌ {status.get('error', 'فشل التحقق')}")
            return
        progress = status.get("progress", 0) or 0
        if progress > 0:
            st.progress(min(progress, 100) / 100, text=f"التقدم: {progress}%")
        st.info(f"📊 الحالة: **{str(status.get('status', '')).upper()}** — المحرك: **{engine.upper()}**")
        if status.get("credits"):
            st.caption(f"💳 الرصيد المستهلك في هذه المهمة: {status['credits']}")
        if status.get("model_url") and dz3d.is_done(status):
            st.success("🎉 النموذج جاهز!")
            if status.get("preview_url"):
                st.image(status["preview_url"], caption="معاينة النموذج", use_container_width=True)
            glb = dz3d.download_model(status["model_url"], os.path.join(VAULT_DIR, "models_3d"), f"task_{task_id[:8]}")
            if glb:
                _store_cloud_result(glb, engine, f"task_{task_id[:8]}", 0.0)
                _show_cloud_result()
            else:
                st.markdown(f"[🔗 رابط النموذج GLB]({status['model_url']})")
        else:
            st.info("⏳ قيد المعالجة... تحقق مرة أخرى بعد قليل.")


# ═══════════════════════════════════════════════════════════════
# 4-ب) v25.43 — صورة واحدة ← قطع منفصلة (بدائل مجانية محلية + سيرفرات 3D الحالية)
# ═══════════════════════════════════════════════════════════════
def _tab_parts(VAULT_DIR):
    st.markdown("#### 🧩 صورة واحدة ← عدة قطع منفصلة بمجسمات 3D — مجاني")
    st.info("الفصل محلي تماماً: **u2net** لإزالة الخلفية ثم **GrabCut/watershed** من OpenCV لفصل القطع، "
            "ثم كل قطعة تُرسل وحدها إلى سيرفرات **TRELLIS / Hunyuan3D** المجانية الموجودة أصلاً في المنصة. "
            "لا حزم جديدة ولا PartCrafter (يحتاج كرت CUDA 8 ج.ب). "
            "**المقاس الحقيقي يحتاج مرجعاً في الصورة** — بدونه تُوسَّم النتيجة «غير قياسي».")

    rep = parts3d.get_parts_report()
    if not rep["cv2"] or not rep["numpy"]:
        st.error("⚠️ OpenCV أو NumPy غير مثبتين — لا يمكن الفصل.")
        _install_libs_button("parts_install_core", ["opencv-python-headless", "numpy"])
        return
    if not rep["gradio_client"] or not rep["trimesh"]:
        st.warning("⚠️ `gradio_client` أو `trimesh` ناقص — تحويل القطع إلى مجسمات لن يعمل.")
        _install_libs_button("parts_install_3d", ["-U", "gradio_client", "trimesh", "numpy"])
    if not rep["u2net"]:
        st.info("ℹ️ وزن u2net غير موجود محلياً ⇒ سيُستعمل GrabCut (أقل دقة). لا تنزيل تلقائي.")

    left, right = st.columns([2, 1])
    with left:
        up = st.file_uploader("📎 ارفع صورة الشيء المركّب (صورة واحدة):",
                              type=["png", "jpg", "jpeg", "webp"], key="parts_img")
        if up:
            st.image(up, width=330)
            if up.size > 8 * 1024 * 1024:
                st.error("الصورة أكبر من 8 م.ب — قلّل حجمها أولاً.")
    with right:
        name = st.text_input("🏷️ اسم المشروع:", placeholder="محرك سيارة", key="parts_name")
        maxp = int(st.number_input("🔢 أقصى عدد قطع:", min_value=2, max_value=10, value=6, step=1,
                                   key="parts_max"))
        use_rembg = st.checkbox("إزالة الخلفية بـu2net", value=bool(rep["u2net"]), key="parts_rembg")
        owns = st.checkbox("أقرّ بأنني أملك الصورة أو حق استخدامها.", key="parts_owns",
                           help="رفع صورة لا تملكها قد ينتهك حق المؤلف.")
        split_go = st.button("① افصل الصورة إلى قطع", key="parts_split_go", use_container_width=True)
        quota_guard_dz.caption("model3d", maxp)

    if split_go:
        if not up:
            st.warning("ارفع صورة أولاً.")
        elif up.size > 8 * 1024 * 1024:
            st.error("الصورة أكبر من 8 م.ب.")
        else:
            os.makedirs(VAULT_DIR, exist_ok=True)
            src = os.path.join(VAULT_DIR, "PARTS_" + re.sub(r"[^A-Za-z0-9_.-]+", "_", os.path.basename(up.name)))
            with open(src, "wb") as f:
                f.write(up.getbuffer())
            st.session_state["dz_parts_src"] = src
            with st.spinner("🧩 جاري فصل القطع ..."):
                seg = parts3d.segment_parts(src, os.path.join(VAULT_DIR, "models_3d"),
                                            max_parts=maxp, use_rembg=use_rembg and rep["u2net"])
            st.session_state["dz_parts_seg"] = seg
            st.session_state["dz_parts_final"] = None
            if seg.get("success"):
                st.success(f"✅ وُجدت {len(seg['parts'])} قطعة — اختر المرجع ثم حوّلها.")
            else:
                st.error(f"❌ {seg.get('error', 'فشل الفصل')}")

    seg = st.session_state.get("dz_parts_seg")
    if seg and seg.get("success"):
        st.caption(f"🔬 طريقة الفصل: {seg.get('method', '-')}")
        for w in seg.get("warnings", []):
            st.caption(f"• {w}")
        chunk_size = 4
        for start in range(0, len(seg["parts"]), chunk_size):
            chunk = seg["parts"][start:start + chunk_size]
            for col, p in zip(st.columns(len(chunk)), chunk):
                col.image(p["crop_path"], width=150,
                          caption=f"قطعة {p['index']:02d} · {p['pixel_w']}×{p['pixel_h']} بكسل")
        opts = ["لا يوجد — غير قياسي"] + [f"قطعة {p['index']:02d}" for p in seg["parts"]]
        ref_label = st.selectbox("📏 قطعة معلوم طولها الحقيقي (مرجع المقاس):", opts, key="parts_ref")
        ref_mm = 0.0
        if ref_label != opts[0]:
            ref_mm = st.number_input("طول هذه القطعة بالمم:", min_value=0.0, step=1.0, value=10.0,
                                     key="parts_ref_mm")
        if ref_mm > 0:
            st.caption("⚠️ الافتراض: كل القطع في نفس عمق الصورة — النتائج تقديرية وليست مقاسات هندسية معتمدة.")
        else:
            st.caption("⚠️ بلا مرجع: النسب فقط صحيحة، والأبعاد «غير قياسي» ولا تُستعمل للتصنيع.")
        go2 = st.button("② حوّل القطع إلى مجسمات 3D", key="parts_build_go", type="primary",
                        use_container_width=True)
        if go2:
            if not owns:
                st.error("⛔ أقرّ بملكية الصورة أولاً.")
            elif not quota_guard_dz.gate_or_block("model3d", len(seg["parts"])):
                pass
            else:
                bar = st.progress(0, text="⏳ بدء التحويل ...")

                def cb(pct, txt):
                    bar.progress(pct / 100.0, text=f"⏳ {txt}")

                with st.spinner("🧊 تحويل كل قطعة على حدة ..."):
                    final = parts3d.build_parts(
                        st.session_state.get("dz_parts_src", ""), os.path.join(VAULT_DIR, "models_3d"),
                        name or "dz_parts", max_parts=maxp,
                        reference_index=(int(ref_label.split()[1]) if ref_label != opts[0] else -1),
                        reference_mm=ref_mm, engine="trellis_free", use_rembg=False,
                        seg=seg, on_progress=cb)
                bar.empty()
                st.session_state["dz_parts_final"] = final
                if final["succeeded"]:
                    quota_guard_dz.consume("model3d", final["succeeded"], meta="parts_split")
                if not final["success"]:
                    st.error(f"❌ {final.get('error', 'لم ينجح أي قطعة')}")
                    for e in final["parts"]:
                        if e.get("error"):
                            st.caption(f"• قطعة {e['index']:02d}: {e['error'][:200]}")
                    st.info("💡 افتح «🩺 افحص السيرفرات المجانية» في التبويب الأول، أو أعد المحاولة بعد دقائق.")

    final = st.session_state.get("dz_parts_final")
    if final and final.get("success"):
        st.markdown(f"### ✅ النتيجة — {final['succeeded']}/{len(final['parts'])} قطعة")
        c1, c2, c3 = st.columns(3)
        c1.metric("حالة المقاس", final["scale_mode"])
        c2.metric("القطع الناجحة", f"{final['succeeded']}")
        c3.metric("المجلد", os.path.basename(final["parts_dir"]))
        st.warning(final["manifest"]["disclaimer"])
        for e in final["parts"]:
            title = f"🧊 قطعة {e['index']:02d} — " + ("جاهزة" if e["success"] else "فشلت")
            with st.expander(title, expanded=(e["index"] == 1)):
                if not e["success"]:
                    st.error(e.get("error", "خطأ غير معروف"))
                    continue
                st.caption(f"المحرك: {e['engine']} · وجوه: {e['faces']:,} · "
                           f"الحجم: {e['size_mm']} مم · الهدف: {e['target_mm'] or 'بدون'} مم")
                for key, label, mime in (("glb", "📦 GLB", "model/gltf-binary"),
                                         ("obj", "🧊 OBJ", "text/plain"),
                                         ("stl", "🖨️ STL", "model/stl")):
                    p = e.get(key)
                    if p and os.path.exists(p):
                        with open(p, "rb") as f:
                            st.download_button(label, f.read(), os.path.basename(p), mime,
                                               key=f"parts_dl_{e['index']}_{key}", use_container_width=True)
                if e["glb"] and os.path.exists(e["glb"]):
                    components.html(dz3d.glb_viewer_html(e["glb"], 360), height=420, scrolling=False)
        with open(final["manifest_path"], "r", encoding="utf-8") as f:
            st.download_button("📄 تحميل تقرير القطع (manifest.json)", f.read(), "manifest.json",
                               "application/json", key="parts_manifest_dl")


# ═══════════════════════════════════════════════════════════════
# 5) الواجهة الرئيسية
# ═══════════════════════════════════════════════════════════════
def render_3d_telepathy(VAULT_DIR):
    st.markdown("""
    <div style="text-align:center; padding:10px 0 20px 0;">
        <div style="font-size:3.5rem;">🎨</div>
        <h1 style="font-size:2rem;">3D Telepathy | تحويل الصور إلى نماذج ثلاثية الأبعاد</h1>
        <p style="color:#8B949E;">مجسم حقيقي من الصورة مجاناً + محركات احترافية</p>
    </div>
    """, unsafe_allow_html=True)
    t1, t2, t3, t4 = st.tabs(["🚀 صورة → مجسم حقيقي (مثل Meshy)", "🧩 صورة ← قطع منفصلة (جديد)",
                              "🧱 هيكل هندسي بسيط (أجزاء)", "🔄 متابعة المهام"])
    with t1:
        _tab_cloud(VAULT_DIR)
    with t2:
        _tab_parts(VAULT_DIR)
    with t3:
        _tab_primitives(VAULT_DIR)
    with t4:
        _tab_tracking(VAULT_DIR)