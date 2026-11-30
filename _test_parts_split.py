# -*- coding: utf-8 -*-
"""_test_parts_split.py — اختبارات وظيفية لمسار «صورة ← قطع منفصلة» v25.43.
بلا شبكة، بلا تنزيل، بلا تشغيل محرك 3D حقيقي (مُستبدل محلي بالكامل).
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile

import cv2
import numpy as np

import parts_split_3d_dz as ps

PASS = FAIL = SKIP = 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"✅ {name}")
    else:
        FAIL += 1
        print(f"❌ {name} {detail}")


def make_image(path, with_gap=True):
    img = np.full((320, 420, 3), 255, np.uint8)
    cv2.rectangle(img, (30, 40), (120, 150), (200, 60, 40), -1)
    if with_gap:
        cv2.rectangle(img, (170, 60), (270, 170), (40, 120, 200), -1)
        cv2.rectangle(img, (300, 90), (390, 190), (40, 180, 90), -1)
    else:
        cv2.rectangle(img, (100, 40), (200, 150), (40, 120, 200), -1)
    ok, buf = cv2.imencode(".png", img)
    buf.tofile(path)
    return path


def main():
    tmp = tempfile.mkdtemp(prefix="dz_parts_test_")
    try:
        rep = ps.get_parts_report()
        check("التقرير يحوي مفاتيح البيئة", all(k in rep for k in
              ("cv2", "numpy", "rembg", "u2net", "trimesh", "gradio_client")), rep)
        check("cv2 وnumpy متاحان", rep["cv2"] and rep["numpy"])
        check("u2net محفوظ محلياً", rep["u2net"], rep)

        # قراءة/كتابة بمسار عربي
        ar = os.path.join(tmp, "صورة_اختبار.png")
        make_image(ar)
        im = ps._imread(ar)
        check("قراءة مسار عربي", im is not None and im.shape[:2] == (320, 420))
        out_ar = os.path.join(tmp, "مخرَج_測驗.png")
        check("كتابة مسار عربي", ps._imwrite(out_ar, im) and ps._imread(out_ar) is not None)

        # فصل بـGrabCut (لا نموذج، لا شبكة)
        seg = ps.segment_parts(ar, tmp, use_rembg=False, max_parts=6)
        check("فصل ناجح", seg["success"], seg.get("error"))
        check("طريقة الفصل معلنة", bool(seg["method"]))
        check("≥ قطعتين في صورة بفجوات", len(seg.get("parts", [])) >= 2,
              f"found={len(seg.get('parts', []))}")
        check("كل قطعة لها صورة وقناع", all(
            os.path.exists(p["crop_path"]) and os.path.exists(p["mask_path"]) for p in seg.get("parts", [])))
        check("الخلفية بيضاء في صور القطع", all(
            tuple(ps._imread(p["crop_path"])[0, 0]) == (255, 255, 255) for p in seg.get("parts", [])))

        # مكوّنات ملتصقة (دائرتان عند نقطة التقاء) → watershed
        touch = os.path.join(tmp, "touch.png")
        im2 = np.full((300, 360, 3), 255, np.uint8)
        cv2.circle(im2, (110, 150), 45, (200, 60, 40), -1)
        cv2.circle(im2, (195, 150), 45, (40, 120, 200), -1)
        ok, buf2 = cv2.imencode(".png", im2)
        buf2.tofile(touch)
        seg2 = ps.segment_parts(touch, tmp, use_rembg=False, max_parts=6)
        check("فصل القطع الملتصقة ناجح", seg2["success"], seg2.get("error"))
        check("watershed يُعلَن عند استعماله", "watershed" in seg2["method"], seg2["method"])
        check("watershed أعاد قطعتين", len(seg2["parts"]) == 2, len(seg2["parts"]))

        # مكوّنات مباشرة
        m = np.zeros((60, 60), np.uint8)
        m[5:20, 5:20] = 255
        m[30:50, 30:50] = 255
        comps = ps._components(m, 50)
        check("_components يجد قطعتين", len(comps) == 2, len(comps))
        multi = ps._components_multi([m[5:20, 5:20], m[30:50, 30:50]], 50)
        check("_components_multi يجد قطعتين", len(multi) == 2, len(multi))

        # بناء بمحرك مُستبدل (بلا شبكة)
        real_gen = ps.dz3d.generate_3d_unified
        real_conv = ps.dz3d.convert_glb
        calls = {"n": 0}

        def fake_gen(path, mname, engine="trellis_free", out_dir="", on_progress=None, quality="balanced"):
            calls["n"] += 1
            if on_progress:
                on_progress(50, "محاكاة")
            g = os.path.join(out_dir, mname + ".glb")
            with open(g, "wb") as f:
                f.write(b"glTF")
            return {"success": True, "local_path": g, "actual_engine": "fake", "space": "fake-space"}

        def fake_conv(glb, real_height_mm=0.0):
            base = os.path.splitext(glb)[0]
            o, s = base + ".obj", base + ".stl"
            for p in (o, s):
                with open(p, "wb") as f:
                    f.write(b"x")
            return {"obj": o, "stl": s, "faces": 12,
                    "size_mm": [1.0, real_height_mm or 1.0, 1.0], "error": ""}

        ps.dz3d.generate_3d_unified = fake_gen
        ps.dz3d.convert_glb = fake_conv
        try:
            base = seg["parts"]
            ref_h = base[0]["pixel_h"]
            res = ps.build_parts(ar, tmp, name="اختبار", max_parts=6, reference_index=1,
                                 reference_mm=10.0, seg=seg)
            check("بناء ناجح", res["success"], res.get("error"))
            check("استُدعي المحرك لكل قطعة", calls["n"] == len(base), calls["n"])
            check("حالة المقاس مرجعية", res["scale_mode"] == "مرجعي (تقديري)", res["scale_mode"])
            check("القطعة المرجعية = 10 مم", abs(res["parts"][0]["target_mm"] - 10.0) < 1e-6)
            expect2 = round(10.0 * base[1]["pixel_h"] / ref_h, 2)
            check("تحجيم القطعة الثانية بالنسبة", abs(res["parts"][1]["target_mm"] - expect2) < 0.02,
                  (res["parts"][1]["target_mm"], expect2))
            check("ملفات GLB/OBJ/STL وُجدت", all(
                os.path.exists(e[k]) for e in res["parts"] for k in ("glb", "obj", "stl")))
            check("manifest مكتوب وصالح", os.path.exists(res["manifest_path"]) and
                  json.load(open(res["manifest_path"], encoding="utf-8"))["succeeded"] == len(base))
            check("manifest يحمل تنبيه الصدق", "تقديرية" in res["manifest"]["disclaimer"])

            calls["n"] = 0
            res0 = ps.build_parts(ar, tmp, name="اختبار2", max_parts=6, seg=seg)
            check("بلا مرجع ⇒ غير قياسي", res0["scale_mode"] == "غير قياسي", res0["scale_mode"])
            check("بلا مرجع ⇒ target_mm = 0", all(e["target_mm"] == 0 for e in res0["parts"]))
            check("تحذير «غير قياسي» موجود", any("غير قياسي" in w for w in res0["warnings"]))

            bad = ps.segment_parts(os.path.join(tmp, "missing.png"), tmp, use_rembg=False)
            check("ملف مفقود ⇒ فشل صريح", not bad["success"] and bool(bad["error"]))
            badbuild = ps.build_parts(ar, tmp, seg={"success": False, "error": "لا قطع", "parts": [],
                                                    "warnings": []})
            check("فشل الفصل يمنع البناء", not badbuild["success"] and "لا قطع" in badbuild["error"])
        finally:
            ps.dz3d.generate_3d_unified = real_gen
            ps.dz3d.convert_glb = real_conv

        # AppTest للتبويب الحقيقي (بلا شبكة وبلا تنزيل)
        try:
            from streamlit.testing.v1 import AppTest
            from unittest.mock import patch
            import ui_3d_telepathy as ui

            def fake_report():
                return {"cv2": True, "numpy": True, "rembg": True, "u2net": True,
                        "trimesh": True, "gradio_client": True}

            def no_seg(*a, **k):
                return {"success": False, "error": "لا صورة في الاختبار", "parts": [], "warnings": []}

            def no_quota(*a, **k):
                return None

            runner = os.path.join(tmp, "_ui_runner.py")
            seg_stub = {"success": True, "method": "اختبار", "warnings": [], "parts": [
                {"index": 1, "crop_path": ar, "mask_path": ar, "pixel_h": 100, "pixel_w": 90, "area_frac": .1},
                {"index": 2, "crop_path": ar, "mask_path": ar, "pixel_h": 80, "pixel_w": 70, "area_frac": .08},
            ]}
            with open(runner, "w", encoding="utf-8") as f:
                f.write("import streamlit as st\n"
                        "import ui_3d_telepathy as ui\n"
                        "st.session_state['dz_parts_seg'] = %r\n"
                        "ui._tab_parts(%r)\n" % (seg_stub, tmp))
            patches = (patch.object(ps, "get_parts_report", fake_report),
                       patch.object(ps, "segment_parts", no_seg),
                       patch.object(ui.quota_guard_dz, "caption", no_quota))
            for p_ in patches:
                p_.start()
            try:
                at = AppTest.from_file(runner)
                at.run()
                check("AppTest: تبويب القطع يُرسم بلا استثناء", not at.exception,
                      (at.exception[0].message if at.exception else "")[:200])
                check("AppTest: يظهر زرا الفصل والتحويل معاً", len(at.button) >= 2, len(at.button))
                check("AppTest: يظهر رافع صورة واحد", len(at.file_uploader) == 1, len(at.file_uploader))
                check("AppTest: يظهر اختيار المرجع", len(at.selectbox) >= 1, len(at.selectbox))
            finally:
                for p_ in reversed(patches):
                    p_.stop()
        except Exception as e:
            global SKIP
            SKIP += 1
            print(f"⏭️ AppTest مُتخطّى: {type(e).__name__}: {e}")

        print(f"\nالنتيجة: {PASS} ✅ · {FAIL} ❌ · {SKIP} ⏭️")
        return 0 if FAIL == 0 else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
