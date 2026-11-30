# -*- coding: utf-8 -*-
# cad_trace_cv_dz.py — DZ-RetroFit v25.8 — تتبع دقيق للصور بـ OpenCV (مجاني، بدون إنترنت ولا مفتاح)
# المشكلة القديمة: النموذج كان «يخمّن» الإحداثيات على شبكة 0..1000 فتخرج الخطوط مائلة ومتقطعة.
# الحل: الهندسة (خطوط/دوائر/كونتور) تُقاس من البكسلات نفسها، والذكاء الاصطناعي يبقى للنصوص فقط (اختياري).
#
# الإحداثيات الناتجة: شبكة 0..1000 بنفس نسبة الصورة (دون تشويه)، الأصل أسفل اليسار — نفس صيغة cad_converter_dz
# فيعمل معها normalize_and_scale وبناء DXF والجداول القابلة للتعديل كما هي.
import math
from typing import Dict, List, Optional, Tuple

try:
    import cv2
    import numpy as np
    HAS_CV = True
except Exception:          # المكتبة غير مثبتة
    cv2 = None
    np = None
    HAS_CV = False

MAX_ENTITIES = 1500        # حدّ للحفاظ على سرعة الجداول (يُحتفظ بالأطول)

# حساسية التفاصيل: 1 = مخطط نظيف بخطوط رئيسية فقط، 3 = كل التفاصيل الصغيرة
_DETAIL = {
    1: {"min_len": 0.030, "eps": 0.012},
    2: {"min_len": 0.015, "eps": 0.006},
    3: {"min_len": 0.007, "eps": 0.003},
}


def engine_available() -> bool:
    return HAS_CV


# ═══════════════════════════════════════════════════════════════
# 1) قراءة الصورة وتجهيزها
# ═══════════════════════════════════════════════════════════════
def _decode(image_bytes: bytes):
    arr = np.frombuffer(image_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("تعذّر قراءة الصورة (صيغة غير مدعومة أو ملف تالف)")
    return img


def _resize(img):
    h, w = img.shape[:2]
    m = max(h, w)
    if m > 2200:
        f = 2200.0 / m
        return cv2.resize(img, (int(w * f), int(h * f)), interpolation=cv2.INTER_AREA)
    if m < 900:
        f = min(2.0, 1100.0 / m)
        return cv2.resize(img, (int(w * f), int(h * f)), interpolation=cv2.INTER_CUBIC)
    return img


def _gray_light_bg(img):
    """رمادي بخلفية فاتحة وخطوط داكنة دائماً (يعكس صور الخلفية الداكنة)."""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    border = np.concatenate([gray[0, :], gray[-1, :], gray[:, 0], gray[:, -1]])
    if float(np.median(border)) < 110:
        gray = 255 - gray
    return gray


# ═══════════════════════════════════════════════════════════════
# 2) كشف القطع المستقيمة ثم دمجها وتنظيفها
# ═══════════════════════════════════════════════════════════════
def _detect_segments(gray) -> "np.ndarray":
    """LSD (دقة تحت-البكسل) وإلا Hough. يعيد مصفوفة N×4."""
    try:
        lsd = cv2.createLineSegmentDetector(cv2.LSD_REFINE_STD)
        lines = lsd.detect(gray)[0]
        if lines is not None and len(lines):
            return lines.reshape(-1, 4).astype(float)
    except Exception:
        pass
    edges = cv2.Canny(gray, 60, 160)
    hl = cv2.HoughLinesP(edges, 1, np.pi / 180, threshold=60,
                         minLineLength=max(20, int(0.02 * max(gray.shape))), maxLineGap=6)
    return hl.reshape(-1, 4).astype(float) if hl is not None else np.zeros((0, 4))


def _merge_segments(segs: "np.ndarray", dist_tol: float, gap_tol: float,
                    angle_tol_deg: float = 2.0) -> List[List[float]]:
    """يدمج القطع المتوازية المتقاربة والمتصلة في خط واحد طويل (الخط الأطول هو المرجع)."""
    if len(segs) == 0:
        return []
    lens = np.hypot(segs[:, 2] - segs[:, 0], segs[:, 3] - segs[:, 1])
    order = np.argsort(-lens)
    sin_tol = math.sin(math.radians(angle_tol_deg))
    clusters: List[Dict] = []        # كل عنقود: p0, d(unit), tmin, tmax
    for i in order:
        x1, y1, x2, y2 = segs[i]
        L = lens[i]
        if L < 1e-6:
            continue
        d = np.array([(x2 - x1) / L, (y2 - y1) / L])
        best, best_perp = None, 1e18
        for c in clusters:
            if abs(c["d"][0] * d[1] - c["d"][1] * d[0]) > sin_tol:
                continue
            ra = np.array([x1, y1]) - c["p0"]
            rb = np.array([x2, y2]) - c["p0"]
            pa = abs(c["d"][0] * ra[1] - c["d"][1] * ra[0])
            pb = abs(c["d"][0] * rb[1] - c["d"][1] * rb[0])
            if pa > dist_tol or pb > dist_tol:
                continue
            ta, tb = float(ra @ c["d"]), float(rb @ c["d"])
            lo, hi = min(ta, tb), max(ta, tb)
            gap = max(lo - c["tmax"], c["tmin"] - hi, 0.0)
            if gap > gap_tol:
                continue
            if (pa + pb) < best_perp:
                best, best_perp, best_t = c, pa + pb, (lo, hi)
        if best is None:
            clusters.append({"p0": np.array([x1, y1]), "d": d, "tmin": 0.0, "tmax": float(L)})
        else:
            best["tmin"] = min(best["tmin"], best_t[0])
            best["tmax"] = max(best["tmax"], best_t[1])
    out = []
    for c in clusters:
        a = c["p0"] + c["d"] * c["tmin"]
        b = c["p0"] + c["d"] * c["tmax"]
        out.append([float(a[0]), float(a[1]), float(b[0]), float(b[1])])
    return out


def _snap_orthogonal(lines: List[List[float]], tol: float, ang_deg: float = 1.5) -> List[List[float]]:
    """يجعل شبه الأفقي/الرأسي أفقياً/رأسياً تماماً، ويوحّد الإحداثيات المتقاربة، ويغلق الزوايا."""
    H, V, other = [], [], []
    for x1, y1, x2, y2 in lines:
        ang = abs(math.degrees(math.atan2(y2 - y1, x2 - x1))) % 180
        if ang < ang_deg or ang > 180 - ang_deg:
            y = (y1 + y2) / 2
            H.append([min(x1, x2), y, max(x1, x2), y])
        elif abs(ang - 90) < ang_deg:
            x = (x1 + x2) / 2
            V.append([x, min(y1, y2), x, max(y1, y2)])
        else:
            other.append([x1, y1, x2, y2])

    def unify(vals: List[float]) -> Dict[float, float]:
        """يجمّع القيم المتقاربة (≤ tol) إلى وسيطها."""
        vs = sorted(set(round(v, 3) for v in vals))
        mapping, group = {}, []
        for v in vs:
            if group and v - group[-1] > tol:
                m = float(np.median(group))
                mapping.update({g: m for g in group})
                group = []
            group.append(v)
        if group:
            m = float(np.median(group))
            mapping.update({g: m for g in group})
        return mapping

    my = unify([l[1] for l in H])
    mx = unify([l[0] for l in V])
    for l in H:
        l[1] = l[3] = my[round(l[1], 3)]
    for l in V:
        l[0] = l[2] = mx[round(l[0], 3)]
    # إغلاق الزوايا: طرف الأفقي يلتصق بأقرب رأسي يقع قربه (والعكس)
    for h in H:
        for end in (0, 2):
            for v in V:
                if abs(h[end] - v[0]) <= tol and v[1] - tol <= h[1] <= v[3] + tol:
                    h[end] = v[0]
                    break
    for v in V:
        for end in (1, 3):
            for h in H:
                if abs(v[end] - h[1]) <= tol and h[0] - tol <= v[0] <= h[2] + tol:
                    v[end] = h[1]
                    break
    return H + V + other


# ═══════════════════════════════════════════════════════════════
# 3) سماكة الخط (لفصل الجدران السميكة عن التفاصيل الرفيعة)
# ═══════════════════════════════════════════════════════════════
def _stroke_thickness(gray, lines: List[List[float]]) -> List[float]:
    _, bw = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    dt = cv2.distanceTransform(bw, cv2.DIST_L2, 3)
    core = cv2.dilate(dt, np.ones((7, 7), np.uint8))        # أعلى نصف-سماكة بجوار الحافة
    H, W = gray.shape
    res = []
    for x1, y1, x2, y2 in lines:
        n = max(3, int(math.hypot(x2 - x1, y2 - y1) / 4))
        xs = np.clip(np.linspace(x1, x2, n).astype(int), 0, W - 1)
        ys = np.clip(np.linspace(y1, y2, n).astype(int), 0, H - 1)
        res.append(float(np.median(core[ys, xs])) * 2.0)
    return res


# ═══════════════════════════════════════════════════════════════
# 4) الدوائر (مع تحقق: لا تُقبل إلا إن كان محيطها محاطاً بحواف حقيقية)
# ═══════════════════════════════════════════════════════════════
def _refine_circle(edge_pts: "np.ndarray", x: float, y: float, r: float) -> Tuple[float, float, float]:
    """مطابقة دائرة (Kåsa) على نقاط الحواف القريبة من الدائرة المقترحة — تصحّح خطأ Hough في المركز/نصف القطر."""
    if edge_pts is None or len(edge_pts) == 0:
        return x, y, r
    d = np.hypot(edge_pts[:, 0] - x, edge_pts[:, 1] - y)
    sel = edge_pts[np.abs(d - r) <= max(6.0, 0.25 * r)]
    if len(sel) < 20:
        return x, y, r
    A = np.c_[2 * sel[:, 0], 2 * sel[:, 1], np.ones(len(sel))]
    b = sel[:, 0] ** 2 + sel[:, 1] ** 2
    try:
        a, bb, c = np.linalg.lstsq(A, b, rcond=None)[0]
        rr = math.sqrt(max(c + a * a + bb * bb, 0.0))
    except Exception:
        return x, y, r
    if abs(rr - r) > 0.4 * r or math.hypot(a - x, bb - y) > 0.4 * r:
        return x, y, r
    return float(a), float(bb), float(rr)


def _detect_circles(gray, max_side: int) -> List[Tuple[float, float, float]]:
    blur = cv2.medianBlur(gray, 5)
    c = cv2.HoughCircles(blur, cv2.HOUGH_GRADIENT, dp=1.2, minDist=max(10, int(max_side * 0.02)),
                         param1=120, param2=34, minRadius=max(4, int(max_side * 0.005)),
                         maxRadius=int(max_side * 0.15))
    if c is None:
        return []
    raw_edges = cv2.Canny(blur, 60, 160)
    ys, xs = np.nonzero(raw_edges)
    edge_pts = np.c_[xs, ys].astype(float)
    edges = cv2.dilate(raw_edges, np.ones((3, 3), np.uint8))
    H, W = gray.shape
    good = []
    for x, y, r in c[0][:60]:
        x, y, r = _refine_circle(edge_pts, float(x), float(y), float(r))
        th = np.linspace(0, 2 * np.pi, 120, endpoint=False)
        px = np.clip((x + r * np.cos(th)).astype(int), 0, W - 1)
        py = np.clip((y + r * np.sin(th)).astype(int), 0, H - 1)
        if float(np.mean(edges[py, px] > 0)) >= 0.72:
            good.append((float(x), float(y), float(r)))
    # ادمج الدوائر المكررة (نفس المركز تقريباً)
    uniq: List[Tuple[float, float, float]] = []
    for x, y, r in good:
        if not any(math.hypot(x - u[0], y - u[1]) < 0.3 * u[2] and abs(r - u[2]) < 0.3 * u[2] for u in uniq):
            uniq.append((x, y, r))
    return uniq


# ═══════════════════════════════════════════════════════════════
# 5) الدالة الرئيسية
# ═══════════════════════════════════════════════════════════════
def trace_image(image_bytes: bytes, mode: str = "blueprint", detail: int = 2,
                snap_ortho: bool = True, detect_circles: bool = True) -> Dict:
    """
    mode: "blueprint" (خطوط مستقيمة) | "product" (كونتور الجسم)
    يعيد {"success", "data", "info", "overlay_png", "stats"}
    """
    if not HAS_CV:
        return {"success": False, "error": "مكتبة OpenCV غير مثبتة — نفّذ: pip install opencv-python-headless numpy"}
    try:
        img = _resize(_decode(image_bytes))
    except Exception as e:
        return {"success": False, "error": str(e)}
    cfg = _DETAIL.get(int(detail), _DETAIL[2])
    H, W = img.shape[:2]
    m = max(H, W)
    g = 1000.0 / m
    gray = _gray_light_bg(img)
    gray_s = cv2.GaussianBlur(gray, (3, 3), 0)

    def X(x): return round(x * g, 2)
    def Y(y): return round((H - y) * g, 2)

    lines_out, polys_out, circles_out = [], [], []
    stats = {"segments_raw": 0, "lines": 0, "contours": 0, "circles": 0, "ortho_snapped": snap_ortho}
    circles = _detect_circles(gray_s, m) if detect_circles else []

    if mode == "blueprint":
        raw = _detect_segments(gray_s)
        stats["segments_raw"] = int(len(raw))
        dist_tol = max(2.0, 0.0035 * m)
        gap_tol = 0.012 * m
        min_len = cfg["min_len"] * m
        merged = _merge_segments(raw, dist_tol, gap_tol)
        if snap_ortho:
            merged = _snap_orthogonal(merged, dist_tol * 1.5)
            merged = _merge_segments(np.array(merged), dist_tol, gap_tol, 0.5) if merged else []
        merged = [l for l in merged if math.hypot(l[2] - l[0], l[3] - l[1]) >= min_len]
        # أسقط قطع الدوائر (طرفاها على محيط دائرة مُتحقَّق منها)
        def on_circle(l):
            for cx, cy, r in circles:
                da = abs(math.hypot(l[0] - cx, l[1] - cy) - r)
                db = abs(math.hypot(l[2] - cx, l[3] - cy) - r)
                tol_c = dist_tol * 2 + 0.12 * r
                if da < tol_c and db < tol_c and math.hypot(l[2] - l[0], l[3] - l[1]) < 1.6 * r:
                    return True
            return False
        merged = [l for l in merged if not on_circle(l)]
        merged.sort(key=lambda l: -math.hypot(l[2] - l[0], l[3] - l[1]))
        thick = _stroke_thickness(gray_s, merged) if merged else []
        # الجدار السميك مقابل الخط الرفيع: نقارن بأرفع خطوط الرسم (المئين 10) — وإن تشابهت السماكات فكلها «خطوط»
        ref = float(np.percentile(thick, 10)) if thick else 0.0
        mixed = bool(thick) and ref > 0 and (max(thick) / ref) >= 1.5
        for l, t in zip(merged[:MAX_ENTITIES], thick[:MAX_ENTITIES]):
            heavy = mixed and t >= max(3.0, 1.6 * ref)
            lines_out.append({"x1": X(l[0]), "y1": Y(l[1]), "x2": X(l[2]), "y2": Y(l[3]),
                              "layer": "A-WALL" if heavy else "A-LINES"})
        stats["lines"] = len(lines_out)
    else:   # product: كونتور الجسم
        border = np.concatenate([gray_s[0, :], gray_s[-1, :], gray_s[:, 0], gray_s[:, -1]])
        flag = cv2.THRESH_BINARY_INV if float(np.median(border)) > 127 else cv2.THRESH_BINARY
        _, bw = cv2.threshold(gray_s, 0, 255, flag + cv2.THRESH_OTSU)
        bw = cv2.morphologyEx(bw, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
        cnts, hier = cv2.findContours(bw, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
        min_area = 0.0006 * W * H
        for i, c in enumerate(cnts):
            if cv2.contourArea(c) < min_area:
                continue
            peri = cv2.arcLength(c, True)
            ap = cv2.approxPolyDP(c, cfg["eps"] * peri, True).reshape(-1, 2)
            if len(ap) < 3:
                continue
            is_hole = hier is not None and hier[0][i][3] != -1
            polys_out.append({"points": [[X(p[0]), Y(p[1])] for p in ap], "closed": True,
                              "layer": "DETAIL" if is_hole else "OUTLINE"})
        polys_out.sort(key=lambda p: -len(p["points"]))
        polys_out = polys_out[:MAX_ENTITIES]
        stats["contours"] = len(polys_out)

    for cx, cy, r in circles[:200]:
        circles_out.append({"cx": X(cx), "cy": Y(cy), "r": round(r * g, 2), "layer": "A-CIRCLES"})
    stats["circles"] = len(circles_out)

    layers = sorted({e["layer"] for e in lines_out + polys_out + circles_out})
    review = []
    if not (lines_out or polys_out or circles_out):
        review.append("لم يُكتشف أي عنصر — جرّب رفع حساسية التفاصيل أو صورة أوضح بخلفية بيضاء.")
    if len(lines_out) >= MAX_ENTITIES:
        review.append(f"عدد الخطوط كبير: حُفظ أطول {MAX_ENTITIES} خطاً فقط — خفّض حساسية التفاصيل.")
    review.append("النصوص والأبعاد لا يقرؤها التتبع الدقيق — فعّل «قراءة النصوص بالذكاء» أو أضفها يدوياً.")
    data = {"title": "", "units": "normalized", "scale_verified": False,
            "scale_note": "Scale Unverified — طبّق المقاس الحقيقي من الأسفل",
            "layers": layers, "lines": lines_out, "polylines": polys_out, "circles": circles_out,
            "arcs": [], "texts": [], "review": review}
    info = {"W": W, "H": H, "g": g, "engine": "OpenCV-LSD" if mode == "blueprint" else "OpenCV-Contours"}
    return {"success": True, "data": data, "info": info, "stats": stats,
            "overlay_png": render_overlay(img, data, info)}


# ═══════════════════════════════════════════════════════════════
# 6) صورة تحقق بصرية: الكيانات المكتشفة فوق الصورة الأصلية
# ═══════════════════════════════════════════════════════════════
def render_overlay(img, data: Dict, info: Dict) -> Optional[bytes]:
    try:
        H, W, g = info["H"], info["W"], info["g"]
        canvas = (img * 0.45 + 255 * 0.55).astype(np.uint8)       # الصورة الأصلية باهتة
        def P(x, y): return int(round(x / g)), int(round(H - y / g))
        for l in data["lines"]:
            col = (0, 0, 220) if l["layer"] == "A-WALL" else (0, 150, 0)
            cv2.line(canvas, P(l["x1"], l["y1"]), P(l["x2"], l["y2"]), col, 2, cv2.LINE_AA)
        for p in data["polylines"]:
            pts = np.array([P(*pt) for pt in p["points"]], np.int32)
            cv2.polylines(canvas, [pts], p.get("closed", False), (200, 120, 0), 2, cv2.LINE_AA)
        for c in data["circles"]:
            cv2.circle(canvas, P(c["cx"], c["cy"]), max(1, int(round(c["r"] / g))), (180, 0, 180), 2, cv2.LINE_AA)
        ok, buf = cv2.imencode(".png", canvas)
        return buf.tobytes() if ok else None
    except Exception:
        return None


# ═══════════════════════════════════════════════════════════════
# 7) دمج نصوص الذكاء الاصطناعي (اختياري) داخل نتيجة التتبع
# ═══════════════════════════════════════════════════════════════
def merge_ai_texts(cv_data: Dict, ai_data: Dict, info: Dict) -> int:
    """يضيف نصوص الذكاء (إحداثياته 0..1000 على المحورين) إلى شبكة التتبع المحافظة على النسبة. يعيد العدد."""
    W, H, g = info["W"], info["H"], info["g"]
    n = 0
    for t in (ai_data or {}).get("texts", []) or []:
        try:
            content = str(t.get("content", "")).strip()
            if not content:
                continue
            x = float(t["x"]) / 1000.0 * W * g
            y = float(t["y"]) / 1000.0 * H * g
            h = float(t.get("height", 12)) / 1000.0 * H * g
            cv_data["texts"].append({"x": round(x, 2), "y": round(y, 2), "height": round(max(h, 4.0), 2),
                                     "rotation": float(t.get("rotation", 0) or 0),
                                     "content": content, "layer": "A-TEXT"})
            n += 1
        except Exception:
            continue
    if n and "A-TEXT" not in cv_data["layers"]:
        cv_data["layers"].append("A-TEXT")
        cv_data["review"].append(f"أُضيف {n} نصاً بالذكاء — مواضعها تقريبية، راجعها في الجدول.")
    return n
