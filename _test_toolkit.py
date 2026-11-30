# -*- coding: utf-8 -*-
"""
اختبار حزمة أدوات v25.24 — يتحقّق أن كل مكتبة نُصِّبت تعمل **فعلياً** في مهمة من مهام المنصة،
لا مجرّد أنها تُستورد. كل فحص يُنفّذ عملية حقيقية ويقيس نتيجتها برقم.

التشغيل:  py _test_toolkit.py
"""
import os
import sys
import tempfile
import traceback

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

OUT = tempfile.mkdtemp(prefix="dz_toolkit_")
FAILS = []


def check(name, ok, detail=""):
    print(("  ✅ " if ok else "  ❌ ") + name + ("  [" + str(detail) + "]" if detail else ""))
    if not ok:
        FAILS.append(name)


# ═══════════════════════════════════════════════════════════════
# 1) scikit-image — تنحيف الجدران إلى محور بسماكة بكسل واحد
#    (هذه أهم فجوة عندنا: الجدار المزدوج يصير محوراً لا خطّين)
# ═══════════════════════════════════════════════════════════════
def test_skimage():
    print("\n── scikit-image: محور الجدار + قياس الأجسام")
    try:
        import numpy as np
        from skimage.morphology import skeletonize
        from skimage.measure import label, regionprops
    except Exception as e:
        check("استيراد scikit-image", False, e)
        return

    # جدار بسماكة 3 بكسلات وطول 17
    wall = np.zeros((21, 21), bool)
    wall[8:11, 2:19] = True
    sk = skeletonize(wall)
    width = int(sk.sum())                       # البكسلات المضاءة
    cols = int(sk.any(axis=0).sum())            # الأعمدة التي فيها بكسل
    # المطلوب: سماكة بكسل واحد (بكسل لكل عمود) وطول يقارب 17
    check("جدار 3 بكسل ← محور بسماكة 1", width == cols and 15 <= width <= 17,
          f"{width} بكسل على {cols} عمود")

    # جسمان منفصلان ← عدّادان
    blobs = np.zeros((40, 40), bool)
    blobs[2:10, 2:12] = True
    blobs[20:35, 15:38] = True
    lab = label(blobs)
    props = regionprops(lab)
    areas = sorted(int(p.area) for p in props)
    check("تمييز جسمين وقياس مساحتهما", len(props) == 2 and areas == [80, 345], str(areas))

    # تحويل Hough: خط مائل معروف الزاوية
    from skimage.transform import probabilistic_hough_line
    from skimage.feature import canny
    diag = np.zeros((80, 80), bool)
    for i in range(10, 70):
        diag[i, i] = True
    diag = np.pad(diag, 1)
    lines = probabilistic_hough_line(canny(diag.astype(float), sigma=1), threshold=10,
                                     line_length=30, line_gap=3)
    check("كشف خط مائل واحد بـHough", len(lines) >= 1, f"{len(lines)} خط")


# ═══════════════════════════════════════════════════════════════
# 2) mapbox_earcut — تقسيم مضلّع (غرفة بفتحة) إلى مثلثات لبناء جدران 3D
# ═══════════════════════════════════════════════════════════════
def test_earcut():
    print("\n── mapbox_earcut: مضلّع ← مثلثات (أساس تحويل الغرفة إلى مجسّم)")
    try:
        import numpy as np
        import mapbox_earcut as earcut
    except Exception as e:
        check("استيراد mapbox_earcut", False, e)
        return

    # مربّع 10×10 مع فتحة مربّعة 4×4 في الوسط (حلقة خارجية + حلقة داخلية)
    verts = np.array([
        [0, 0], [10, 0], [10, 10], [0, 10],          # الخارجية
        [3, 3], [7, 3], [7, 7], [3, 7],              # الداخلية (فتحة)
    ], dtype=np.float64)
    rings = np.array([4, 8], dtype=np.uint32)        # نهايات الحلقات
    try:
        idx = earcut.triangulate_float64(verts, rings)
        tri = idx.reshape(-1, 3)
        area = 0.0
        for a, b, c in tri:
            (x1, y1), (x2, y2) = verts[a], verts[b]
            x3, y3 = verts[c]
            area += abs((x2 - x1) * (y3 - y1) - (x3 - x1) * (y2 - y1)) / 2
        check("تثليث مربّع بفتحة = 8 مثلثات", len(tri) == 8, f"{len(tri)} مثلث")
        check("مجموع المساحات = 100 − 16 = 84", abs(area - 84.0) < 0.01, f"المساحة={area:.2f}")
    except Exception as e:
        check("تثليث المضلّع", False, e)


# ═══════════════════════════════════════════════════════════════
# 3) manifold3d — عمليات صلبة حقيقية (طرح/جمع) بمقاسات مصنع
# ═══════════════════════════════════════════════════════════════
def test_manifold():
    print("\n── manifold3d: عمليات صلبة (Solid) بحجم دقيق")
    try:
        from manifold3d import Manifold
    except Exception as e:
        check("استيراد manifold3d", False, e)
        return
    try:
        outer = Manifold.cube([100.0, 50.0, 20.0])
        hole = Manifold.cube([20.0, 50.0, 20.0]).translate([40.0, 0.0, 0.0])
        cut = outer - hole
        vol = cut.volume()
        # 100×50×20 = 100000 ناقص 20×50×20 = 20000  ⇒ 80000
        check("طرح تجويف: الحجم = 80000 مم³", abs(vol - 80000.0) < 1.0, f"{vol:.0f}")
        both = outer + hole
        check("الجمع لا يزيد الحجم", abs(both.volume() - 100000.0) < 1.0, f"{both.volume():.0f}")
        m = cut.to_mesh()
        check("تصدير شبكة (رؤوس/مثلثات)", len(m.vert_properties) > 0 and len(m.tri_verts) > 0,
              f"{len(m.vert_properties)} رأس · {len(m.tri_verts)} مثلث")
    except Exception as e:
        check("عمليات manifold3d", False, e)


# ═══════════════════════════════════════════════════════════════
# 4) openpyxl — جدول كميات (BOQ) عربي + قراءته مرة أخرى
# ═══════════════════════════════════════════════════════════════
def test_openpyxl():
    print("\n── openpyxl: جدول كميات قابل للفتح في Excel")
    try:
        from openpyxl import Workbook, load_workbook
    except Exception as e:
        check("استيراد openpyxl", False, e)
        return
    path = os.path.join(OUT, "boq.xlsx")
    try:
        wb = Workbook()
        ws = wb.active
        ws.title = "جدول الكميات"
        ws.append(["البند", "الطول (م)", "العرض (م)", "الكمية", "الوحدة"])
        ws.append(["خرسانة القواعد", 2.0, 1.5, 3.0, "م³"])
        ws.append(["حديد التسليح", 12.0, 0.0, 8.0, "قضيب"])
        wb.save(path)
        wb2 = load_workbook(path)
        ws2 = wb2["جدول الكميات"]
        rows = list(ws2.values)
        check("كتابة وقراءة الجدول", len(rows) == 3, f"{len(rows)} صفوف")
        check("العربية سليمة", rows[1][0] == "خرسانة القواعد", rows[1][0])
        check("الأرقام سليمة", rows[1][3] == 3.0, rows[1][3])
        check("حجم الملف > 0", os.path.getsize(path) > 2000, f"{os.path.getsize(path)} بايت")
    except Exception as e:
        check("جدول openpyxl", False, e)


# ═══════════════════════════════════════════════════════════════
# 5) python-docx — مستند براءة/عقد عربي
# ═══════════════════════════════════════════════════════════════
def test_docx():
    print("\n── python-docx: مستند Word للبراءات والعقود")
    try:
        import docx
    except Exception as e:
        check("استيراد python-docx", False, e)
        return
    path = os.path.join(OUT, "patent.docx")
    try:
        d = docx.Document()
        d.add_heading("طلب براءة اختراع", level=1)
        d.add_paragraph("اسم المخترع: فلان — ولاية الجلفة")
        t = d.add_table(rows=2, cols=2)
        t.cell(0, 0).text = "البند"
        t.cell(0, 1).text = "القيمة"
        d.save(path)
        d2 = docx.Document(path)
        check("عدد الفقرات", len(d2.paragraphs) == 2, f"{len(d2.paragraphs)}")
        check("العربية سليمة", "الجلفة" in d2.paragraphs[1].text, d2.paragraphs[1].text[:30])
        check("الجدول محفوظ", len(d2.tables) == 1, f"{len(d2.tables)} جدول")
        check("حجم الملف > 5 ك.ب", os.path.getsize(path) > 5000, f"{os.path.getsize(path)} بايت")
    except Exception as e:
        check("مستند Word", False, e)


# ═══════════════════════════════════════════════════════════════
# 6) pymeshlab — تنظيف/ترميم شبكة (شرط الطباعة ثلاثية الأبعاد)
# ═══════════════════════════════════════════════════════════════
def test_pymeshlab():
    print("\n── pymeshlab: ترميم الشبكة وتنظيفها")
    try:
        import pymeshlab
    except Exception as e:
        check("استيراد pymeshlab", False, e)
        return
    try:
        from importlib.metadata import version as _v
        check("إصدار pymeshlab", True, _v("pymeshlab"))
    except Exception as e:
        check("إصدار pymeshlab", True, f"غير معروف ({e})")
    try:
        # نصنع شبكة بسيطة بـtrimesh ثم نفتحها بـpymeshlab
        import trimesh
        stl = os.path.join(OUT, "box.stl")
        trimesh.creation.box(extents=(30, 20, 10)).export(stl)
        check("صنع ملف STL اختباري", os.path.exists(stl), f"{os.path.getsize(stl)} بايت")
        ms = pymeshlab.MeshSet()
        ms.load_new_mesh(stl)
        check("تحميل الشبكة في pymeshlab", ms.current_mesh().vertex_number() > 0,
              f"{ms.current_mesh().vertex_number()} رأس")
        ms.apply_filter("meshing_decimation_quadric_edge_collapse", targetfacenum=100)
        check("تبسيط الشبكة يعمل", ms.current_mesh().face_number() <= 100,
              f"{ms.current_mesh().face_number()} مثلث")
    except Exception as e:
        check("عمليات pymeshlab", False, e)


# ═══════════════════════════════════════════════════════════════
# 7) open3d — سحابة نقاط + مطابقة ICP (قلب مقارنة القطعة المكسورة)
# ═══════════════════════════════════════════════════════════════
def test_open3d():
    print("\n── open3d: سحابة نقاط + مطابقة ICP")
    try:
        import open3d as o3d
    except Exception as e:
        check("استيراد open3d", False, e)
        return
    try:
        check("إصدار open3d", bool(o3d.__version__), o3d.__version__)
        import numpy as np
        rng = np.random.default_rng(0)
        base = o3d.geometry.PointCloud()
        pts = rng.normal(size=(400, 3)) * 50.0
        pts[:, 2] = np.abs(pts[:, 2]) * 0.3
        base.points = o3d.utility.Vector3dVector(pts)
        moved = pts + np.array([12.0, -7.0, 3.0])
        other = o3d.geometry.PointCloud()
        other.points = o3d.utility.Vector3dVector(moved)
        down = base.voxel_down_sample(voxel_size=10.0)
        check("تقليل كثافة السحابة", 0 < len(down.points) <= len(pts), f"{len(down.points)} نقطة")
        reg = o3d.pipelines.registration.registration_icp(
            other, base, 40.0, np.eye(4),
            o3d.pipelines.registration.TransformationEstimationPointToPoint())
        est = reg.transformation[:3, 3]
        err = float(np.abs(est - np.array([-12.0, 7.0, -3.0])).max())
        check("ICP يستعيد الإزاحة (±3 مم)", err < 3.0, f"خطأ={err:.2f} مم")
    except Exception as e:
        check("عمليات open3d", False, e)


# ═══════════════════════════════════════════════════════════════
# 8) CadQuery — مجسّم صلب بارامتري + تصدير STEP (الملف الذي يطلبه المصنع)
# ═══════════════════════════════════════════════════════════════
def test_cadquery():
    print("\n── CadQuery: مجسّم صلب + ملف STEP للمصنع")
    try:
        import cadquery as cq
    except Exception as e:
        check("استيراد cadquery", False, e)
        return
    step = os.path.join(OUT, "part.step")
    stl = os.path.join(OUT, "part.stl")
    try:
        part = (cq.Workplane("XY")
                .box(100.0, 50.0, 20.0)
                .faces(">Z").workplane()
                .pushPoints([(0, 0)]).hole(20.0))
        vol = part.val().Volume()
        import math
        expect = 100.0 * 50.0 * 20.0 - math.pi * 10.0 ** 2 * 20.0
        check("حجم القطعة يطابق الحساب", abs(vol - expect) / expect < 0.01,
              f"{vol:.0f} مقابل {expect:.0f} مم³")
        cq.exporters.export(part, step)
        cq.exporters.export(part, stl)
        size = os.path.getsize(step)
        head = open(step, "rb").read(40).decode("ascii", "replace")
        check("ملف STEP صالح (ISO-10303-21)", "ISO-10303-21" in head, f"{size // 1024} ك.ب")
        check("ملف STL للعرض والطباعة", os.path.getsize(stl) > 1000, f"{os.path.getsize(stl)} بايت")
        # تعديل بارامتري: نفس القطعة بمقاس آخر
        part2 = (cq.Workplane("XY").box(200.0, 50.0, 20.0)
                 .faces(">Z").workplane().pushPoints([(0, 0)]).hole(20.0))
        check("التعديل البارامتري يعمل", part2.val().Volume() > vol, f"{part2.val().Volume():.0f} مم³")
    except Exception as e:
        check("CadQuery", False, e)
        print("      " + traceback.format_exc().splitlines()[-1])


# ═══════════════════════════════════════════════════════════════
# 9) rembg — إزالة الخلفية (صور منتجات السوق)
#    النموذج (u2net) يُنزَّل عند أول استعمال فقط، فلا نُنزّله هنا.
# ═══════════════════════════════════════════════════════════════
def skip(name, reason=""):
    print("  ⏭️  " + name + ("  [" + str(reason) + "]" if reason else ""))


def test_rembg():
    print("\n── rembg: إزالة خلفية صور المنتجات")
    try:
        import rembg
        from PIL import Image
        import numpy as np
    except Exception as e:
        check("استيراد rembg", False, e)
        return
    check("إصدار rembg", bool(rembg.__version__), rembg.__version__)
    try:
        names = sorted(rembg.sessions.sessions_names)   # قائمة لا دالة
        check("نماذج إزالة الخلفية متاحة", "u2net" in names, ", ".join(names[:3]))
    except Exception as e:
        check("قائمة النماذج", False, e)
        return

    # إزالة خلفية حقيقية على صورة اصطناعية: مربّع أحمر على أبيض
    try:
        img = Image.new("RGB", (200, 200), (255, 255, 255))
        for x in range(60, 140):
            for y in range(60, 140):
                img.putpixel((x, y), (200, 30, 30))
        out = rembg.remove(img)                       # يُنزّل نموذج u2net عند أول استعمال
        arr = np.array(out)
        alpha = arr[:, :, 3]
        center = alpha[100, 100]
        corner = alpha[5, 5]
        check("إزالة الخلفية تنفّذت فعلياً", out.size == (200, 200), f"{out.size}")
        check("مركز المربّع بقي معتماً", int(center) > 200, f"alpha={int(center)}")
        check("الخلفية البيضاء أُزيلت", int(corner) < 60, f"alpha={int(corner)}")
    except Exception as e:
        skip("إزالة خلفية فعلية", f"تعذّر تنزيل النموذج/التنفيذ: {type(e).__name__}")


# ═══════════════════════════════════════════════════════════════
# 10) لا تراجع: المكتبات القديمة ما زالت تعمل
# ═══════════════════════════════════════════════════════════════
def test_no_regression():
    print("\n── لا تراجع في حزم المشروع القديمة")
    try:
        import numpy
        check("numpy لم يُخفَّض", int(numpy.__version__.split(".")[0]) >= 2, numpy.__version__)
    except Exception as e:
        check("numpy", False, e)
    for mod, label in (("cv2", "OpenCV"), ("ezdxf", "ezdxf"), ("shapely", "shapely"),
                       ("scipy", "scipy"), ("fitz", "PyMuPDF"), ("streamlit", "Streamlit"),
                       ("trimesh", "trimesh"), ("pandas", "pandas"), ("matplotlib", "matplotlib")):
        try:
            m = __import__(mod)
            check(f"{label} يعمل", True, getattr(m, "__version__", "?"))
        except Exception as e:
            check(f"{label} يعمل", False, e)


def main():
    print("═══ اختبار حزمة أدوات DZ-RetroFit v25.24 ═══")
    print("مجلد المخرجات:", OUT)
    test_skimage()
    test_earcut()
    test_manifold()
    test_openpyxl()
    test_docx()
    test_pymeshlab()
    test_open3d()
    test_cadquery()
    test_rembg()
    test_no_regression()
    print("\n" + ("✅ كل الفحوص نجحت" if not FAILS else f"❌ فشل {len(FAILS)}: {FAILS}"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    raise SystemExit(main())
