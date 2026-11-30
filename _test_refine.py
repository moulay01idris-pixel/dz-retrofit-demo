# -*- coding: utf-8 -*-
# _test_refine.py — v25.23 — اختبار طبقة التقوية الإنشائية + قارئ مخططات CAD المرجعية
# التشغيل:  python _test_refine.py        (يحتاج numpy + opencv + ezdxf — لا إنترنت)
import os
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:                                # وحدة التحكم في ويندوز قد تكون cp1252 فتفشل العربية في الطباعة
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
from cad_pro_dz import PipelineConfig                              # noqa: E402
from cad_pro_dz.dxf_reader import (read_dxf, scan_folder, summarize, write_report,   # noqa: E402
                                   find_oda, dwg_to_dxf)
from cad_pro_dz.dxf_writer import build_dxf, convert_dxf_to_dwg    # noqa: E402
from cad_pro_dz.geometry import Line, Vectors                      # noqa: E402
from cad_pro_dz.structure_refine import refine_structure           # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_test_out")
os.makedirs(OUT, exist_ok=True)
FAILS = []


def check(name, cond, detail=""):
    print(("  ✅ " if cond else "  ❌ ") + name + (f"  [{detail}]" if detail else ""))
    if not cond:
        FAILS.append(name)


# ═══════════════════════════════════════════════════════════════
#  1) اختبار التقوية على صورة اصطناعية معلومة
# ═══════════════════════════════════════════════════════════════
def build_case():
    """ينشئ صورة حبر 300×300 وخطوطاً مطابقة لها، مع 6 عيوب معروفة يجب أن تُصلَح."""
    W = H = 300
    ink = np.zeros((H, W), np.uint8)
    ink[50:54, 20:121] = 255            # خط مزدوج ممتلئ بينه (حافتا خط سميك)
    ink[100, 20:121] = 255              # جسر: حافتان رفيعتان بـ18 بكسل وفراغ بينهما
    ink[118, 20:121] = 255
    ink[60:251, 200] = 255              # جدار رأسي
    ink[200, 150:198] = 255             # جدار أفقي بفجوة 3 بكسل عن الجدار الرأسي
    ink[280, 20:281] = 255              # محور متقطع (مغطى جزئياً أدناه)
    ink[280, 60:120] = 0                # شرطة-فجوة: تغطية ~78%

    V = Vectors()
    V.stroke_w = 2.0
    V.lines = [
        Line(20, 50, 120, 50), Line(20, 53, 120, 53),          # مزدوج ← يجب أن يُدمج
        Line(20, 100, 120, 100), Line(20, 118, 120, 118),      # جسر ← يجب ألا يُدمج
        Line(200, 60, 200, 250),                               # رأسي
        Line(150, 200, 197, 200),                              # أفقي بفجوة ← تُغلق
        Line(20, 250, 40, 270),                                # قطري قصير ← يُحذف
        Line(30, 30, 180, 180),                                # قطري طويل معزول بلا حبر ← يُحذف
        Line(130, 160, 170, 160),                              # خط بلا حبر تحته ← يُحذف
    ]
    axis = Line(20, 280, 280, 280, layer="AXES", role="axis", dashed=True)
    V.lines.append(axis)
    return ink, V, float(max(H, W))


def test_refine():
    print("\n── طبقة التقوية الإنشائية")
    ink, V, m = build_case()
    cfg = PipelineConfig()
    st = refine_structure(V, ink, [], m, cfg)
    print("  عدّادات:", st)

    check("عدد الخطوط قبل = 10", st["before"] == 10, str(st["before"]))
    check("حُذف قطري قصير واحد", st["diag_removed"] >= 1, str(st["diag_removed"]))
    check("حُذف قطري معزول", st["diag_isolated"] >= 1, str(st["diag_isolated"]))
    check("حُذف الخط بلا حبر", st["weak_dropped"] == 1, str(st["weak_dropped"]))
    check("دُمج زوج مزدوج واحد فقط (الجسر لم يُدمج)", st["merged_pairs"] == 1, str(st["merged_pairs"]))
    check("أُغلقت فجوة واحدة", st["gaps_closed"] == 1, str(st["gaps_closed"]))
    check("المحور المتقطع نجا", any(l.dashed for l in V.lines))
    check("لم يبق أي خط قطري", all(l.orient != "d" for l in V.lines))

    ys = sorted(round(l.y1, 1) for l in V.lines if l.orient == "h" and l.length > 50)
    check("محور الازدواج في الوسط تقريباً (51.5)", any(abs(y - 51.5) < 0.6 for y in ys), str(ys))
    check("حافتا الجسر ما زالتا خطين (100 و118)", 100.0 in ys and 118.0 in ys, str(ys))

    wall = [l for l in V.lines if l.orient == "h" and 195 < l.y1 < 205]
    check("الجدار الأفقي امتدّ إلى x=200", bool(wall) and abs(wall[0].x2 - 200) < 0.5,
          str(wall[0].x2) if wall else "لا يوجد")
    check("العدّاد after مطابق لطول القائمة", st["after"] == len(V.lines), f"{st['after']}/{len(V.lines)}")
    check("سُجّلت الإحصاءات في V.stats", "refine" in V.stats)

    # حماية: كل الخطوط قطرية
    V2 = Vectors()
    V2.lines = [Line(0, 0, 50, 50), Line(0, 50, 50, 0)]
    refine_structure(V2, np.zeros((100, 100), np.uint8), [], 100.0, PipelineConfig())
    check("لا يُفرّغ الرسم إن كان كله قطراً", len(V2.lines) >= 1, str(len(V2.lines)))

    # حماية: قائمة فارغة
    V3 = Vectors()
    st3 = refine_structure(V3, np.zeros((10, 10), np.uint8), [], 10.0, PipelineConfig())
    check("قائمة فارغة لا تُعطّل الدالة", st3["after"] == 0)


# ═══════════════════════════════════════════════════════════════
#  2) اختبار قارئ مخططات CAD
# ═══════════════════════════════════════════════════════════════
def make_sample_dxf(path):
    import ezdxf
    from ezdxf import units
    doc = ezdxf.new("R2018", setup=True)
    doc.units = units.MM
    doc.layers.add("AXES", color=1)
    doc.layers.add("COLUMNS", color=3)
    msp = doc.modelspace()
    msp.add_line((0, 0), (3600, 0), dxfattribs={"layer": "AXES"})
    msp.add_line((0, 0), (0, 4200), dxfattribs={"layer": "AXES"})
    msp.add_lwpolyline([(0, 0), (400, 0), (400, 400), (0, 400)], close=True,
                       dxfattribs={"layer": "COLUMNS"})
    msp.add_lwpolyline([(1000, 0), (3000, 0), (3000, 500)], dxfattribs={"layer": "COLUMNS"})
    msp.add_text("30x30", height=2.5, dxfattribs={"layer": "COLUMNS"}).set_placement((120, 120))
    blk = doc.blocks.new(name="COL")
    blk.add_lwpolyline([(0, 0), (300, 0), (300, 300), (0, 300)], close=True)
    msp.add_blockref("COL", (2000, 2000))
    doc.saveas(path)


def test_dxf_reader():
    print("\n── قارئ مخططات CAD المرجعية")
    import ezdxf                                                   # noqa: F401
    tmp = tempfile.mkdtemp(prefix="dz_cad_")
    sub = os.path.join(tmp, "projets")
    os.makedirs(sub)
    good = os.path.join(sub, "plan_fondation.dxf")
    make_sample_dxf(good)
    with open(os.path.join(sub, "vieux.dwg"), "wb") as f:
        f.write(b"AC1032-fake")

    r = read_dxf(good)
    print("  نتيجة القراءة:", {k: r[k] for k in ("units", "segments", "text_count", "block_count") if k in r})
    check("قُرئ الملف بنجاح", r["ok"], r.get("error", ""))
    check("الوحدات mm", r["units"] == "mm", r.get("units", ""))
    check("عدد القطع = 2 + 4 + 2", r["segments"] == 8, str(r.get("segments")))
    check("نص واحد مقروء", r["text_count"] == 1, str(r.get("text_count")))
    check("بلوك واحد مستدعى", r["block_count"] == 1, str(r.get("block_count")))
    check("الطبقات محفوظة", "AXES" in r["layers"] and "COLUMNS" in r["layers"])
    check("حدود الرسم صحيحة", abs(r["bbox"]["w"] - 3600) < 1 and abs(r["bbox"]["h"] - 4200) < 1,
          str(r.get("bbox")))

    recs = scan_folder(tmp)
    s = summarize(recs)
    print("  ملخّص المجلد:", s)
    check("وُجد ملفان", s["files"] == 2, str(s["files"]))
    check("DXF واحد مقروء", s["readable_dxf"] == 1, str(s["readable_dxf"]))
    check("DWG مصنَّف كيحتاج تحويلاً", s["dwg_needs_conversion"] == 1, str(s["dwg_needs_conversion"]))
    check("لم يُحصَ DWG كفشل", s["failed"] == 0, str(s["failed"]))

    rep = write_report(tmp, os.path.join(tmp, "report.json"))
    check("كُتب تقرير JSON", bool(rep.get("json_path")) and os.path.exists(rep["json_path"]),
          rep.get("json_path", ""))
    check("التقرير لا يحمل القطع الخام", all("_segments" not in f for f in rep["files"]))

    missing = scan_folder(os.path.join(tmp, "nope"))
    check("مجلد غير موجود يعطي رسالة لا استثناء", missing and not missing[0]["ok"])

    bad = os.path.join(tmp, "bad.dxf")
    with open(bad, "wb") as f:
        f.write(b"not a dxf at all")
    rb = read_dxf(bad)
    check("ملف تالف يعيد error بدل استثناء", (not rb["ok"]) and bool(rb["error"]), rb.get("error", ""))


# ═══════════════════════════════════════════════════════════════
#  3) الدورة الكاملة DXF → DWG → DXF (تحتاج ODA File Converter)
# ═══════════════════════════════════════════════════════════════
def test_dwg_roundtrip():
    print("\n── دورة DXF → DWG → DXF (ODA)")
    oda = find_oda()
    if not oda:
        print("  ⏭️  تُخطّي: ODA File Converter غير مثبّت (يُضبط المتغير ODA_CONVERTER)")
        return
    print("  محوّل ODA:", oda)
    model = {
        "lines": [("BEAMS_WALLS", 0, 0, 3600, 0), ("AXES", 0, -1000, 0, 5000),
                  ("BEAMS_WALLS", 0, 3000, 3600, 3000)],
        "polys": [("COLUMNS_FOOTINGS", [(0, -150), (300, -150), (300, 150), (0, 150)], True)],
        "circles": [("AXES", -500, -500, 250)],
        "texts": [("TEXT_DIMENSIONS", 1800, -300, 200, 0, "3.60")],
        "extent_mm": 6000.0,
    }
    dxf, info = build_dxf(model, PipelineConfig())
    check("بناء DXF بلا أخطاء audit", info["audit_errors"] == 0, str(info))
    dwg = convert_dxf_to_dwg(dxf, version="ACAD2018")
    check("أُنتج ملف DWG", bool(dwg), f"{len(dwg) if dwg else 0} bytes")
    if not dwg:
        return
    check("ترويسة DWG صحيحة (AC10xx)", dwg[:2] == b"AC" and dwg[2:4].isdigit(), str(dwg[:6]))

    tmp = os.path.join(OUT, "roundtrip.dwg")
    with open(tmp, "wb") as f:
        f.write(dwg)
    back = dwg_to_dxf(tmp)
    check("تحويل DWG عائداً إلى DXF", bool(back))
    if not back:
        return
    r = read_dxf(back)
    check("قُرئ DXF العائد", r["ok"], r.get("error", ""))
    check("عدد القطع = 3 خطوط + 4 أضلاع", r.get("segments") == 7, str(r.get("segments")))
    check("النص نجا من الدورة", r.get("text_count") == 1, str(r.get("text_count")))
    check("الطبقات الأربع نجت", len(r.get("per_layer", {})) == 4, str(r.get("per_layer")))
    check("الوحدات mm", r.get("units") == "mm", str(r.get("units")))


def main():
    print("═══ اختبار v25.23: التقوية الإنشائية + قارئ CAD ═══")
    test_refine()
    test_dxf_reader()
    test_dwg_roundtrip()
    print("\n" + ("✅ كل الفحوص نجحت" if not FAILS else f"❌ فشل {len(FAILS)}: {FAILS}"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    raise SystemExit(main())
