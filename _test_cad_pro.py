# -*- coding: utf-8 -*-
# _test_cad_pro.py — اختبار خط cad_pro_dz بمخطط إنشائي اصطناعي معلوم الحقيقة (1 بكسل = 10 مم)
# التشغيل:  python _test_cad_pro.py        (يحتاج opencv + numpy + ezdxf؛ لا يحتاج إنترنت ولا PaddleOCR)
import math
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cad_pro_dz import PipelineConfig, convert_image_to_dxf
from cad_pro_dz.ocr_engine import NullBackend

TRUE_MM_PER_PX = 10.0
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_test_out")
os.makedirs(OUT, exist_ok=True)


# ───────────────────────── مولّد المخطط ─────────────────────────
def draw_text(img, text, cx, cy, h_px, vertical=False):
    """يرسم نصاً مركزه (cx,cy) وارتفاع حرفه h_px. يعيد (عرض النص، ارتفاعه)."""
    scale = h_px / 22.0
    (tw, th), base = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, scale, 1)
    pad = 4
    tile = np.full((th + base + 2 * pad, tw + 2 * pad), 255, np.uint8)
    cv2.putText(tile, text, (pad, pad + th), cv2.FONT_HERSHEY_SIMPLEX, scale, 0, 1, cv2.LINE_AA)
    if vertical:
        tile = cv2.rotate(tile, cv2.ROTATE_90_COUNTERCLOCKWISE)      # يُقرأ من الأسفل للأعلى
    hh, ww = tile.shape
    x0, y0 = int(cx - ww / 2), int(cy - hh / 2)
    roi = img[y0:y0 + hh, x0:x0 + ww]
    roi[:] = np.minimum(roi, tile)
    return tw, th


def make_plan(skew_deg=0.0, noise=False):
    W, H = 1900, 1500
    img = np.full((H, W), 255, np.uint8)
    xs = [200, 560, 980, 1340]            # محاور رأسية: A B C D  (3.60, 4.20, 3.60 م)
    ys = [250, 610, 1030]                 # محاور أفقية: 1 2 3     (3.60, 4.20 م)
    texts = []                            # (نص، cx، cy، ارتفاع، رأسي؟)
    # محاور شرطة-نقطة
    def dashdot(p0, p1):
        (x0, y0), (x1, y1) = p0, p1
        L = math.hypot(x1 - x0, y1 - y0)
        ux, uy = (x1 - x0) / L, (y1 - y0) / L
        t = 0.0
        while t < L:
            a, b = t, min(L, t + 70)
            cv2.line(img, (int(x0 + ux * a), int(y0 + uy * a)), (int(x0 + ux * b), int(y0 + uy * b)), 0, 1)
            c = min(L, b + 9)
            cv2.circle(img, (int(x0 + ux * c), int(y0 + uy * c)), 1, 0, -1)
            t = c + 9
    for i, x in enumerate(xs):
        dashdot((x, ys[0] - 120), (x, ys[-1] + 120))
        cv2.circle(img, (x, ys[0] - 150), 26, 0, 1)
        draw_text(img, "ABCD"[i], x, ys[0] - 150, 20)
        texts.append(("ABCD"[i], x, ys[0] - 150, 20, False))
    for j, y in enumerate(ys):
        dashdot((xs[0] - 120, y), (xs[-1] + 120, y))  # الفقاعة عند الطرف الأيمن
        cv2.circle(img, (xs[-1] + 150, y), 26, 0, 1)
        draw_text(img, str(j + 1), xs[-1] + 150, y, 20)
        texts.append((str(j + 1), xs[-1] + 150, y, 20, False))
    # جسور بخطين رفيعين ±9 من المحور، بين أوجه الأعمدة (لا تخترق الأعمدة)
    for y in ys:
        for a, b in zip(xs, xs[1:]):
            for k in (-9, 9):
                cv2.line(img, (a + 15, y + k), (b - 15, y + k), 0, 2)
    for x in xs:
        for a, b in zip(ys, ys[1:]):
            for k in (-9, 9):
                cv2.line(img, (x + k, a + 15), (x + k, b - 15), 0, 2)
    # أعمدة مفرغة 30x30، منها 25x45 ومصمت
    for x in xs:
        for y in ys:
            if (x, y) == (560, 610):
                continue
            w, h = (25, 45) if (x, y) == (200, 250) else (30, 30)
            if (x, y) == (1340, 1030):
                cv2.rectangle(img, (x - 15, y - 15), (x + 15, y + 15), 0, -1)
            else:
                cv2.rectangle(img, (x - w // 2, y - h // 2), (x + w // 2, y + h // 2), 0, 2)
    # قاعدة 90x90 حول عمود (560,610)
    cv2.rectangle(img, (515, 565), (605, 655), 0, 2)
    cv2.rectangle(img, (545, 595), (575, 625), 0, 2)
    # جدار سميك مصمت (7px) قصير
    cv2.line(img, (700, 770), (900, 770), 0, 7)
    # مقاطع الأعمدة
    for (t, cx, cy) in [("20x40", 200, 205), ("30x30", 560, 700), ("30x30", 980, 290)]:
        draw_text(img, t, cx, cy, 16)
        texts.append((t, cx, cy, 16, False))
    # سلسلة أبعاد سفلية: خط + علامات مائلة 45° + خطوط امتداد + نصوص فوق الخط
    yd = 1250
    cv2.line(img, (xs[0], yd), (xs[-1], yd), 0, 1)
    for x in xs:
        cv2.line(img, (x - 7, yd + 7), (x + 7, yd - 7), 0, 1)
        cv2.line(img, (x, ys[-1] + 130), (x, yd + 10), 0, 1)
    for (a, b, t) in [(0, 1, "3.60"), (1, 2, "4.20"), (2, 3, "3.60")]:
        cx = (xs[a] + xs[b]) / 2
        draw_text(img, t, cx, yd - 14, 16)
        texts.append((t, cx, yd - 14, 16, False))
    yd2 = 1310
    cv2.line(img, (xs[0], yd2), (xs[-1], yd2), 0, 1)
    for x in (xs[0], xs[-1]):
        cv2.line(img, (x - 7, yd2 + 7), (x + 7, yd2 - 7), 0, 1)
        cv2.line(img, (x, yd + 10), (x, yd2 + 10), 0, 1)
    draw_text(img, "11.40", (xs[0] + xs[-1]) / 2, yd2 - 14, 16)
    texts.append(("11.40", (xs[0] + xs[-1]) / 2, yd2 - 14, 16, False))
    # أبعاد رأسية يسارية (نص رأسي يُقرأ من الأسفل للأعلى)
    xd = 70
    cv2.line(img, (xd, ys[0]), (xd, ys[-1]), 0, 1)
    for y in ys:
        cv2.line(img, (xd - 7, y + 7), (xd + 7, y - 7), 0, 1)
        cv2.line(img, (xd, y), (xs[0] - 30, y), 0, 1)
    for (a, b, t) in [(0, 1, "3.60"), (1, 2, "4.20")]:
        cy = (ys[a] + ys[b]) / 2
        draw_text(img, t, xd - 14, cy, 16, vertical=True)
        texts.append((t, xd - 14, cy, 16, True))
    # إطار اللوحة
    cv2.rectangle(img, (6, 6), (W - 7, H - 7), 0, 3)

    truth = {"axes_v": 4, "axes_h": 3, "columns": 11 + 1, "footing": 1, "texts": texts, "W": W, "H": H}
    if skew_deg:
        M = cv2.getRotationMatrix2D((W / 2, H / 2), skew_deg, 1.0)
        img = cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_CUBIC, borderValue=255)
    if noise:
        rng = np.random.default_rng(3)
        yy, xx = np.mgrid[0:H, 0:W]
        light = 0.82 + 0.18 * (xx / W)                            # إضاءة غير منتظمة
        f = img.astype(np.float32) * light + rng.normal(0, 6, img.shape)
        img = np.clip(cv2.GaussianBlur(f, (3, 3), 0.6), 0, 255).astype(np.uint8)
    return img, truth


class OracleOCR:
    """OCR وهمي بمواضع معلومة (يحاكي PaddleOCR) — للمخطط غير المائل فقط."""
    def __init__(self, truth):
        self.t = truth

    def read(self, bgr):
        H0, W0 = self.t["H"], self.t["W"]
        Hn, Wn = bgr.shape[:2]
        rotated = (Hn, Wn) == (W0, H0)
        out = []
        for text, cx, cy, h, vert in self.t["texts"]:
            w = len(text) * h * 0.62
            if not rotated and not vert:
                out.append((np.array([[cx - w / 2, cy - h / 2], [cx + w / 2, cy - h / 2],
                                      [cx + w / 2, cy + h / 2], [cx - w / 2, cy + h / 2]], np.float32), text, 0.97))
            elif rotated and vert:
                rx, ry = (H0 - 1) - cy, cx                      # (x',y') بعد تدوير 90° مع عقارب الساعة
                out.append((np.array([[rx - w / 2, ry - h / 2], [rx + w / 2, ry - h / 2],
                                      [rx + w / 2, ry + h / 2], [rx - w / 2, ry + h / 2]], np.float32), text, 0.97))
        return out


def png(img):
    return cv2.imencode(".png", img)[1].tobytes()


# ───────────────────────── الفحوص ─────────────────────────
FAILS = []


def check(name, cond, detail=""):
    print(("  ✅ " if cond else "  ❌ ") + name + (f"  [{detail}]" if detail else ""))
    if not cond:
        FAILS.append(name)


def run_case(title, img, truth, backend, cfg=None, tag="a"):
    print(f"\n── {title}")
    cv2.imwrite(os.path.join(OUT, f"input_{tag}.png"), img)
    r = convert_image_to_dxf(png(img), cfg or PipelineConfig(ocr_rotated_pass=True), backend)
    if not r.success:
        check("نجاح التحويل", False, r.error)
        return None
    st = r.stats
    open(os.path.join(OUT, f"result_{tag}.dxf"), "wb").write(r.dxf_bytes)
    open(os.path.join(OUT, f"overlay_{tag}.png"), "wb").write(r.overlay_png)
    print("  إحصاءات:", {k: st[k] for k in ("skew_deg", "lines", "per_layer", "dashed_axes", "columns", "footings",
                                          "bubbles", "texts", "mm_per_px", "scale_support", "total_s")})
    print("  تحذيرات:", r.warnings)
    return r


def verify_dxf(path):
    import ezdxf
    doc = ezdxf.readfile(path)
    msp = doc.modelspace()
    kinds = {}
    per_layer = {}
    for e in msp:
        kinds[e.dxftype()] = kinds.get(e.dxftype(), 0) + 1
        per_layer[e.dxf.layer] = per_layer.get(e.dxf.layer, 0) + 1
    return doc, kinds, per_layer


def test_oracle():
    img, truth = make_plan(0.0, False)
    r = run_case("A) مخطط نظيف + OCR وهمي (يتحقق من الهندسة والمعايرة)", img, truth, OracleOCR(truth), tag="a")
    if not r:
        return
    st = r.stats
    check("لا ميلان", abs(st["skew_deg"]) < 0.3, str(st["skew_deg"]))
    check("المقياس صحيح ±2٪", abs(st["mm_per_px"] - TRUE_MM_PER_PX) / TRUE_MM_PER_PX < 0.02, str(st["mm_per_px"]))
    check("المقياس مؤكَّد", st["scale_verified"], st["scale_support"])
    check("النصوص نُقلت كلها", st["texts"] == len(truth["texts"]), f"{st['texts']}/{len(truth['texts'])}")
    check("محاور ≥ 7 (4 رأسية + 3 أفقية)", st["per_layer"].get("AXES", 0) >= 7, str(st["per_layer"].get("AXES")))
    check("أعمدة = 12", st["columns"] == 12, str(st["columns"]))
    check("قاعدة = 1", st["footings"] == 1, str(st["footings"]))
    check("فقاعات المحاور = 7", st["bubbles"] == 7, str(st["bubbles"]))
    doc, kinds, per_layer = verify_dxf(os.path.join(OUT, "result_a.dxf"))
    check("الطبقات الأربع موجودة", all(n in doc.layers for n in ("AXES", "COLUMNS_FOOTINGS", "BEAMS_WALLS", "TEXT_DIMENSIONS")))
    check("النصوص MTEXT حقيقية", kinds.get("MTEXT", 0) == len(truth["texts"]) and kinds.get("TEXT", 0) == 0, str(kinds))
    check("الأعمدة بوليلاين مغلقة", kinds.get("LWPOLYLINE", 0) == 13 and
          all(e.closed for e in doc.modelspace().query("LWPOLYLINE")), str(kinds.get("LWPOLYLINE")))
    check("لا ثقوب DXF (audit)", st["dxf"]["audit_errors"] == 0, str(st["dxf"]))
    # لا «حروف مرسومة بخطوط»: عدد خطوط TEXT_DIMENSIONS معقول (خطوط أبعاد/امتداد/علامات فقط)
    check("لا خطوط حروف في طبقة النص", per_layer.get("TEXT_DIMENSIONS", 0) - len(truth["texts"]) < 40, str(per_layer))
    # مراكز الأعمدة: أول عمود (200,250) بقياس 10 مم/بكسل — نقارن مسافات نسبية
    cc = {(round(c["x_mm"]), round(c["y_mm"])): c for c in r.column_centers_mm()}
    raw_x = sorted(c["x_mm"] for c in r.column_centers_mm())
    xs = []
    for v in raw_x:                                  # تجميع أعمدة المحور الواحد (±150 مم)
        if not xs or v - xs[-1] > 150:
            xs.append(v)
    check("تباعد المحاور الرأسية 3.60/4.20/3.60 م", len(xs) == 4 and
          abs((xs[1] - xs[0]) - 3600) < 80 and abs((xs[2] - xs[1]) - 4200) < 80 and abs((xs[3] - xs[2]) - 3600) < 80,
          str([round(b - a) for a, b in zip(xs, xs[1:])]))
    big = [c for c in r.column_centers_mm() if c["kind"] == "footing"]
    check("أبعاد القاعدة ≈ 900×900 مم", bool(big) and abs(big[0]["w_mm"] - 900) < 60, str(big[:1]))
    lab = [c for c in r.column_centers_mm() if c["label"]]
    check("ربط مقاطع الأعمدة بالنص", len(lab) >= 2, str([c["label"] for c in lab]))
    return r


def test_skew_tesseract():
    import shutil
    if not shutil.which("tesseract"):
        print("\n── B) تخطّي: Tesseract غير مثبت")
        return
    img, truth = make_plan(1.7, True)
    cfg = PipelineConfig(ocr_backend="tesseract", ocr_min_conf=0.3, ocr_rotated_pass=True)
    r = run_case("B) ميلان 1.7° + ضجيج + إضاءة غير منتظمة + قراءة حقيقية بـ Tesseract", img, truth, None, cfg, tag="b")
    if not r:
        return
    st = r.stats
    check("الميلان صُحّح (≈ -1.7 أو +1.7 حسب الاتجاه)", abs(abs(st["skew_deg"]) - 1.7) < 0.35, str(st["skew_deg"]))
    check("المحاور ≥ 6", st["per_layer"].get("AXES", 0) >= 6, str(st["per_layer"].get("AXES")))
    check("أعمدة ≥ 9", st["columns"] >= 9, str(st["columns"]))
    if st["scale_verified"]:
        check("المقياس ±3٪", abs(st["mm_per_px"] - TRUE_MM_PER_PX) / TRUE_MM_PER_PX < 0.03, str(st["mm_per_px"]))
    else:
        print("  ⚠️ المقياس غير مؤكَّد مع Tesseract (متوقع أحياناً):", r.scale.note)
    # الخطوط يجب أن تكون أفقية/رأسية تماماً بعد التصحيح
    ortho = sum(1 for l in r.lines if l.orient in ("h", "v"))
    check("أغلب الخطوط متعامدة تماماً", ortho >= 0.9 * len(r.lines), f"{ortho}/{len(r.lines)}")


def test_no_ocr():
    img, truth = make_plan(0.0, False)
    cfg = PipelineConfig(ocr_backend="none", manual_ref=(360.0, 3600.0))
    r = run_case("C) بلا OCR + معايرة يدوية (360 بكسل = 3600 مم)", img, truth, NullBackend(), cfg, tag="c")
    if r:
        check("المقياس اليدوي مطبَّق", abs(r.stats["mm_per_px"] - 10.0) < 1e-6, str(r.stats["mm_per_px"]))


if __name__ == "__main__":
    test_oracle()
    test_skew_tesseract()
    test_no_ocr()
    print("\n" + ("✅ كل الفحوص نجحت" if not FAILS else f"❌ فشل {len(FAILS)}: {FAILS}"))
    sys.exit(1 if FAILS else 0)
