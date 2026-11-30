# cad_dxf_generator_dz.py — DZ-RetroFit v25.16 — مولّد DXF حقيقي (Parametric)
# ─────────────────────────────────────────────────────────────────────────────
# ما تغيّر: النسخة السابقة كانت تُنتج **مربعاً ثابتاً 100×100** بلا أي علاقة بالمدخلات.
# هذه النسخة تُولّد مخططاً هندسياً فعلياً بالأبعاد المطلوبة، بوحدات المليمتر،
# على طبقات (WALLS / OPENINGS / DIM / TEXT)، ويُقرأ مباشرة في AutoCAD / LibreCAD.
# لا تحتاج أي مكتبة خارجية (كاتب DXF نصّي قياسي — AC1015).
# ─────────────────────────────────────────────────────────────────────────────
"""
الاستخدام:
    from cad_dxf_generator_dz import generate_floor_plan, generate_sample_dxf
    path = generate_floor_plan("cad_outputs", width_mm=7000, depth_mm=5000, rooms=2)

كل الأبعاد بالمليمتر. $INSUNITS = 4 (مليمتر) مثبّت في الترويسة.
"""

import os
import uuid

_MIN_MM, _MAX_MM = 1000.0, 50000.0


# ═══════════════════════ أدوات بناء DXF ═══════════════════════

def _pairs(*items) -> str:
    return "".join(f"{code}\n{value}\n" for code, value in items)


def _header(width: float, depth: float) -> str:
    return (
        _pairs((0, "SECTION"), (2, "HEADER"))
        + _pairs((9, "$ACADVER"), (1, "AC1015"))
        + _pairs((9, "$INSUNITS"), (70, 4))          # 4 = مليمتر
        + _pairs((9, "$EXTMIN"), (10, 0.0), (20, 0.0), (30, 0.0))
        + _pairs((9, "$EXTMAX"), (10, width), (20, depth), (30, 0.0))
        + _pairs((0, "ENDSEC"))
    )


def _tables() -> str:
    layers = [("0", 7), ("WALLS", 7), ("OPENINGS", 3), ("DIM", 1), ("TEXT", 2)]
    out = [_pairs((0, "SECTION"), (2, "TABLES")), _pairs((0, "TABLE"), (2, "LAYER"), (70, len(layers)))]
    for name, color in layers:
        out.append(_pairs((0, "LAYER"), (2, name), (70, 0), (62, color), (6, "CONTINUOUS")))
    out.append(_pairs((0, "ENDTAB"), (0, "ENDSEC")))
    return "".join(out)


def _line(layer: str, x1: float, y1: float, x2: float, y2: float) -> str:
    return _pairs(
        (0, "LINE"), (100, "AcDbEntity"), (8, layer), (100, "AcDbLine"),
        (10, float(x1)), (20, float(y1)), (30, 0.0),
        (11, float(x2)), (21, float(y2)), (31, 0.0),
    )


def _polyline(layer: str, points, closed: bool = True) -> str:
    flag = 1 if closed else 0
    out = [_pairs((0, "LWPOLYLINE"), (100, "AcDbEntity"), (8, layer),
                  (100, "AcDbPolyline"), (90, len(points)), (70, flag))]
    for x, y in points:
        out.append(_pairs((10, float(x)), (20, float(y))))
    return "".join(out)


def _text(layer: str, x: float, y: float, height: float, value: str) -> str:
    return _pairs(
        (0, "TEXT"), (100, "AcDbEntity"), (8, layer), (100, "AcDbText"),
        (10, float(x)), (20, float(y)), (30, 0.0),
        (40, float(height)), (1, str(value)),
    )


def _rectangle(x0: float, y0: float, x1: float, y1: float, inset: float = 0.0):
    """أربع زوايا مستطيل (مع إزاحة داخلية اختيارية)."""
    return [(x0 + inset, y0 + inset), (x1 - inset, y0 + inset),
            (x1 - inset, y1 - inset), (x0 + inset, y1 - inset)]


def _fmt(v: float) -> str:
    return f"{v:.0f}" if abs(v - round(v)) < 1e-9 else f"{v:.1f}"


def _clamp(name: str, value: float, lo: float = _MIN_MM, hi: float = _MAX_MM) -> float:
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} يجب أن يكون رقماً")
    if not (lo <= v <= hi):
        raise ValueError(f"{name} خارج النطاق المسموح ({lo:.0f}–{hi:.0f} ملم)")
    return v


# ═══════════════════════ المولّدات ═══════════════════════

def generate_floor_plan(output_dir="cad_outputs", width_mm=6000, depth_mm=4000,
                        wall_mm=200, rooms=1, door_mm=900) -> str:
    """
    مخطط أفقي (Plan): جدران خارجية بسماكة حقيقية + فتحة باب + قواطع داخلية
    حسب عدد الغرف + أبعاد مكتوبة. يُرجع مسار الملف.
    """
    w = _clamp("العرض", width_mm)
    d = _clamp("العمق", depth_mm)
    t = _clamp("سماكة الجدار", wall_mm, 50, 1000)
    door = _clamp("عرض الباب", door_mm, 500, 3000)
    rooms = max(1, min(int(rooms or 1), 6))

    if t * 2 >= min(w, d) * 0.5:
        raise ValueError("سماكة الجدار كبيرة جداً بالنسبة لأبعاد المخطط")
    if door >= min(w, d) * 0.6:
        raise ValueError("عرض الباب أكبر من المسموح")

    ents = []
    # الجدار الخارجي: خطّان متوازيان (خارجي + داخلي)
    ents.append(_polyline("WALLS", _rectangle(0, 0, w, d, 0)))
    ents.append(_polyline("WALLS", _rectangle(0, 0, w, d, t)))

    # فتحة الباب على الجدار الجنوبي (الجهة السفلية)
    door_x0 = (w - door) / 2.0
    door_x1 = door_x0 + door
    ents.append(_line("OPENINGS", door_x0, 0.0, door_x0, t))       # عضادة يسرى
    ents.append(_line("OPENINGS", door_x1, 0.0, door_x1, t))       # عضادة يمنى
    ents.append(_line("OPENINGS", door_x0, t, door_x1, t))         # عتبة داخلية

    # قواطع داخلية عمودية توزّع الغرف على العرض
    if rooms > 1:
        inner_w = w - 2 * t
        step = inner_w / rooms
        y0, y1 = t, d - t
        for i in range(1, rooms):
            x = t + step * i
            ents.append(_line("WALLS", x, y0, x, y1))
            ents.append(_text("TEXT", x, y1 / 2, max(80, t / 2), _fmt(x)))

    # أبعاد خارجية + عناوين الغرف
    ents.append(_text("DIM", w / 2, -t * 0.9, max(100, t / 2), f"{_fmt(w)} mm"))
    ents.append(_text("DIM", -t * 1.6, d / 2, max(100, t / 2), f"{_fmt(d)} mm"))
    ents.append(_text("TEXT", t * 0.5, d - t * 1.5, max(100, t / 2), "DZ-RetroFit"))

    inner_w = w - 2 * t
    step = inner_w / rooms
    for i in range(rooms):
        cx = t + step * i + step / 2
        ents.append(_text("TEXT", cx, d / 2, max(90, t / 2), f"ROOM {i + 1}"))

    return _write(output_dir, "plan", ents)


def generate_elevation(output_dir="cad_outputs", width_mm=6000, height_mm=3000,
                       wall_mm=200) -> str:
    """واجهة (Elevation): مستطيل الواجهة + منسوب الأرضية + ارتفاع."""
    w = _clamp("العرض", width_mm)
    h = _clamp("الارتفاع", height_mm, 1000, 20000)
    t = _clamp("سماكة الجدار", wall_mm, 50, 1000)

    ents = [
        _polyline("WALLS", _rectangle(0, 0, w, h, 0)),
        _line("DIM", 0, 0, w, 0),                          # منسوب الأرضية
        _line("OPENINGS", w * 0.35, 0, w * 0.35, h * 0.6),  # حافة باب
        _line("OPENINGS", w * 0.55, 0, w * 0.55, h * 0.6),
        _line("OPENINGS", w * 0.35, h * 0.6, w * 0.55, h * 0.6),
        _text("DIM", w / 2, -t * 0.9, max(100, t / 2), f"{_fmt(w)} mm"),
        _text("DIM", -t * 2.2, h / 2, max(100, t / 2), f"{_fmt(h)} mm"),
        _text("TEXT", t * 0.5, h - t, max(100, t / 2), "ELEVATION"),
    ]
    return _write(output_dir, "elev", ents)


def generate_grid_plan(output_dir="cad_outputs", width_mm=6000, depth_mm=4000,
                       grid_mm=1000) -> str:
    """شبكة محاور (Grid): أعمدة إنشائية بمحاور مرقّمة — للأساسات والهياكل."""
    w = _clamp("العرض", width_mm)
    d = _clamp("العمق", depth_mm)
    g = _clamp("تباعد المحاور", grid_mm, 500, 10000)
    nom = _clamp("سماكة العمود", max(200.0, g * 0.2), 100, 2000)

    ents = [_polyline("WALLS", _rectangle(0, 0, w, d, 0), closed=True)]
    steps_x = max(1, int(w // g))
    steps_y = max(1, int(d // g))
    for i in range(steps_x + 1):
        x = min(i * g, w)
        ents.append(_line("DIM", x, 0, x, d))
        ents.append(_text("TEXT", x, -g * 0.6, max(90, g * 0.15), f"A{i + 1}"))
    for j in range(steps_y + 1):
        y = min(j * g, d)
        ents.append(_line("DIM", 0, y, w, y))
        ents.append(_text("TEXT", -g * 0.7, y, max(90, g * 0.15), f"B{j + 1}"))
    # أعمدة عند التقاطعات
    for i in range(steps_x + 1):
        for j in range(steps_y + 1):
            x, y = min(i * g, w), min(j * g, d)
            ents.append(_polyline("WALLS", [
                (x - nom / 2, y - nom / 2), (x + nom / 2, y - nom / 2),
                (x + nom / 2, y + nom / 2), (x - nom / 2, y + nom / 2),
            ]))
    return _write(output_dir, "grid", ents)


def _write(output_dir: str, tag: str, entities) -> str:
    os.makedirs(output_dir, exist_ok=True)
    filename = f"dz_{tag}_{uuid.uuid4().hex[:8]}.dxf"
    filepath = os.path.join(output_dir, filename)
    body = (
        _header(_MAX_MM, _MAX_MM)
        + _tables()
        + _pairs((0, "SECTION"), (2, "ENTITIES"))
        + "".join(entities)
        + _pairs((0, "ENDSEC"), (0, "EOF"))
    )
    tmp = filepath + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(body)
    os.replace(tmp, filepath)          # كتابة ذرّية: لا ملفات مبتورة
    return filepath


# ═══════════════════════ واجهة متوافقة مع الاستدعاء القديم ═══════════════════════

def generate_sample_dxf(output_dir="cad_outputs", shape_type="floor_plan", **kwargs) -> str:
    """
    اسم قديم محفوظ للتوافق. يوزّع على المولّد المناسب.
    shape_type: floor_plan | elevation | grid
    """
    if shape_type == "elevation":
        return generate_elevation(output_dir, **kwargs)
    if shape_type == "grid":
        return generate_grid_plan(output_dir, **kwargs)
    return generate_floor_plan(output_dir, **kwargs)


if __name__ == "__main__":
    out = generate_sample_dxf("cad_outputs", "floor_plan", width_mm=7000, depth_mm=5000,
                              rooms=2)
    print("DONE:", out)
