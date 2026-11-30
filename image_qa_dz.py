# image_qa_dz.py — DZ-RetroFit v25.15 — بوابة جودة الصور (Image Quality Gate)
# ★ v25.15: فحص تلقائي لكل صورة مولَّدة قبل عرضها على المستخدم.
#    الهدف: عدم عرض صورة فارغة/بيضاء/مسطّحة (نفس مشكلة v25.12) بشكل صامت.
#
# يقيس (بلا أي مفتاح وبلا شبكة):
#   • نسبة البكسلات البيضاء والسوداء (صورة فارغة)
#   • الانتروبيا (تشتت الن tonal) — صورة مسطّحة = صورة فاشلة
#   • كثافة الحواف (Sobel مبسّط) — صورة بلا تفاصيل = بلا فائدة
#   • التشبّع اللوني وعدد الألوان المتمايزة
#   • التباين العام (std)
#
# الحكم:  ok | weak | reject   + سبب بالعربية + نصيحة لإصلاحه.
#
# مبني على Pillow + NumPy فقط (موجودان أصلاً) — بلا أي تكلفة.

import io
import math
import os
from typing import Dict, List, Optional

# ══════════════════════════════════════════════════════════════════════
# إعدادات الكشف
# ══════════════════════════════════════════════════════════════════════
MIN_FILE_BYTES = 1500          # أصغر حجم مقبول (أقل = ملف مبتور غالباً)
BLANK_WHITE_PCT = 95.0         # نسبة بيضاء عالية + تباين منخفض ⇒ فارغة
BLANK_BLACK_PCT = 95.0
FLAT_STD = 5.0                 # تباين شبه معدوم ⇒ صورة مسطّحة تماماً
FLAT_STD_SOFT = 9.0            # تباين منخفض ⇒ إشارة ضعيفة
LOW_ENTROPY = 3.0              # إنتروبيا منخفضة ⇒ بلا تفاصيل
LOW_EDGES = 0.010              # كثافة حواف منخفضة ⇒ صورة بلا بنية
LOW_COLORS = 10                # ألوان متمايزة قليلة
LOW_SATURATION = 0.020         # تشبّع شبه معدوم (صورة رمادية فاشلة)

# أنماط «المخطط الهندسي» تُقبل بتشبّع منخفض إذا كانت الحواف كثيفة
BLUEPRINT_MODES = ("blueprint",)


# ══════════════════════════════════════════════════════════════════════
# 1) أدوات
# ══════════════════════════════════════════════════════════════════════
def _open_image(data: Optional[bytes] = None, path: str = ""):
    """يفتح الصورة من bytes أو من مسار."""
    try:
        from PIL import Image
    except Exception:
        return None
    try:
        if data:
            return Image.open(io.BytesIO(data)).convert("RGB")
        if path and os.path.exists(path):
            return Image.open(path).convert("RGB")
    except Exception:
        return None
    return None


def _entropy(hist) -> float:
    """إنتروبيا شانون المُطبَّعة (0..8)."""
    total = sum(hist)
    if total <= 0:
        return 0.0
    acc = 0.0
    for c in hist:
        if c <= 0:
            continue
        p = c / total
        acc -= p * math.log(p, 2)
    return acc


def _edge_density(arr) -> float:
    """كثافة الحواف (Sobel مبسّط على الإضاءة) — 0..1."""
    try:
        import numpy as np
        gray = arr.mean(axis=2)
        gx = np.abs(np.diff(gray, axis=1)).mean()
        gy = np.abs(np.diff(gray, axis=0)).mean()
        # تطبيع على مدى 0..255 ⇒ نسبة تقريبية
        return float(min(1.0, (gx + gy) / 255.0 * 3.2))
    except Exception:
        return 0.0


def _saturation(arr) -> float:
    """متوسط التشبّع (0..1)."""
    try:
        import numpy as np
        mx = arr.max(axis=2)
        mn = arr.min(axis=2)
        sat = (mx - mn) / np.maximum(mx, 1.0)
        return float(sat.mean())
    except Exception:
        return 0.0


# ══════════════════════════════════════════════════════════════════════
# 2) التحليل
# ══════════════════════════════════════════════════════════════════════
def analyze(data: Optional[bytes] = None, path: str = "") -> Dict:
    """يقيس مؤشرات جودة الصورة. يعيد قاموس metrics (بلا حكم)."""
    out: Dict = {
        "ok": False,
        "size_bytes": len(data) if data else (os.path.getsize(path) if path and os.path.exists(path) else 0),
        "width": 0, "height": 0,
        "mean_rgb": [0, 0, 0],
        "std": 0.0,
        "white_pct": 0.0,
        "black_pct": 0.0,
        "entropy": 0.0,
        "edge_density": 0.0,
        "saturation": 0.0,
        "unique_colors": 0,
        "error": "",
    }
    im = _open_image(data=data, path=path)
    if im is None:
        out["error"] = "تعذّر فتح الصورة (ملف تالف أو صيغة غير مدعومة)."
        return out
    try:
        import numpy as np
        arr = np.asarray(im).astype("float32")
        if arr.ndim != 3 or arr.shape[0] < 16 or arr.shape[1] < 16:
            out["error"] = "أبعاد الصورة صغيرة جداً."
            return out
        out["ok"] = True
        out["width"], out["height"] = int(arr.shape[1]), int(arr.shape[0])
        out["mean_rgb"] = [round(float(arr.reshape(-1, 3)[:, i].mean()), 1) for i in range(3)]
        out["std"] = round(float(arr.std()), 2)
        out["white_pct"] = round(float((arr > 235).all(axis=2).mean()) * 100.0, 1)
        out["black_pct"] = round(float((arr < 20).all(axis=2).mean()) * 100.0, 1)
        lum = (arr[:, :, 0] * 0.299 + arr[:, :, 1] * 0.587 + arr[:, :, 2] * 0.114)
        hist = [int((lum >= i).sum()) for i in range(0, 256, 4)]   # 64 صندوقاً
        out["entropy"] = round(_entropy(hist), 2)
        out["edge_density"] = round(_edge_density(arr), 4)
        out["saturation"] = round(_saturation(arr), 3)
        q = (arr // 32).astype("int32")
        packed = (q[:, :, 0] * 1024 + q[:, :, 1] * 32 + q[:, :, 2]).ravel()
        out["unique_colors"] = int(len(set(packed.tolist())))
    except Exception as e:
        out["error"] = f"خطأ في التحليل: {str(e)[:120]}"
        out["ok"] = False
    return out


# ══════════════════════════════════════════════════════════════════════
# 3) الحكم
# ══════════════════════════════════════════════════════════════════════
def judge(metrics: Dict, mode: str = "auto") -> Dict:
    """يحوّل المؤشرات إلى حكم: ok / weak / reject + سبب + نصيحة.

    منطق من درجتين:
      • إخفاق قاطع (hard) ⇒ reject  (صورة تالفة/فارغة/مسطّحة تماماً)
      • إشارات ضعف (soft) ⇒ weak فقط إذا اجتمعت إشارتان فأكثر
    """
    reasons: List[str] = []
    advice: List[str] = []
    hard: List[str] = []
    soft: List[str] = []
    soft_advice: List[str] = []
    score = 100

    if not metrics.get("ok"):
        return {
            "verdict": "reject",
            "score": 0,
            "reasons_ar": [metrics.get("error") or "تعذّر تحليل الصورة."],
            "advice_ar": ["أعد المحاولة أو جرّب محركاً آخر."],
            "metrics": metrics,
        }

    size = metrics.get("size_bytes", 0)
    std = metrics.get("std", 0.0)
    white_pct = metrics.get("white_pct", 0.0)
    black_pct = metrics.get("black_pct", 0.0)
    is_blueprint = mode in BLUEPRINT_MODES

    # ── إخفاقات قاطعة ──
    if size and size < MIN_FILE_BYTES:
        hard.append(f"حجم الملف صغير جداً ({int(size/1024)} كيلوبايت) — غالباً ملف ناقص/مبتور.")
        advice.append("أعد التوليد؛ المحرك غالباً أعاد ملفاً مبتوراً.")
    if std < FLAT_STD:
        hard.append(f"الصورة مسطّحة تماماً (تباين {std}) — بلا أي عمق بصري.")
        advice.append("أضف وصفاً أوضح (مادة/إضاءة/منظور) ليخرج الموضوع من التسطيح.")
    if white_pct > BLANK_WHITE_PCT and std < FLAT_STD_SOFT:
        hard.append(f"الصورة فارغة ({(round(white_pct))}% بكسلات بيضاء بلا تباين).")
        advice.append("المحرك أعاد خلفية فارغة — جرّب محركاً آخر أو أعد التوليد ببذرة مختلفة.")
    if black_pct > BLANK_BLACK_PCT and std < FLAT_STD_SOFT:
        hard.append(f"الصورة فارغة ({(round(black_pct))}% بكسلات سوداء بلا تباين).")
        advice.append("المحرك أعاد إطاراً أسود — أعد التوليد ببذرة أخرى.")

    # ── إشارات ضعف ──
    if metrics.get("entropy", 0) < LOW_ENTROPY:
        soft.append(f"تفاصيل قليلة (إنتروبيا {metrics['entropy']}).")
        soft_advice.append("أضف تفاصيل دقيقة (لحامات، براغي، خشونة) لرفع الوضوح.")
    if metrics.get("edge_density", 0) < LOW_EDGES:
        soft.append(f"بنية الصورة ضعيفة (كثافة حواف {metrics['edge_density']}).")
        soft_advice.append("حدّد «منظور أمامي/ثلاثي الأبعاد» ليظهر الموضوع بوضوح.")
    if (not is_blueprint) and metrics.get("unique_colors", 0) < LOW_COLORS:
        soft.append(f"ألوان متمايزة قليلة ({metrics['unique_colors']}).")
        soft_advice.append("أضف عنصرين بلونين مختلفين (لون الجدار + لون العنصر).")
    sat = metrics.get("saturation", 0)
    if (not is_blueprint) and sat < LOW_SATURATION and metrics.get("edge_density", 0) < 0.03:
        soft.append(f"الصورة باهتة/رمادية (تشبّع {sat}).")
        soft_advice.append("حدّد اللون صراحةً («داكن»، «أبيض»، «خشبي») مع كود لوني hex.")
    if std < FLAT_STD_SOFT:
        soft.append(f"تباين منخفض (std={std}).")
        soft_advice.append("أضف إضاءة محدّدة (اتجاه + شدّة) لرفع التباين.")

    verdict = "ok"
    if hard:
        verdict = "reject"
        score = 0
        reasons.extend(hard)
    elif len(soft) >= 2:
        verdict = "weak"
        score -= 12 * len(soft)
        reasons.extend(soft[:4])
        advice.extend(soft_advice[:3])

    # ── ملاحظات إيجابية (تُعرض دائماً) ──
    positives: List[str] = []
    if metrics.get("width", 0) >= 768:
        positives.append(f"أبعاد محترمة ({metrics['width']}×{metrics['height']}).")
    if metrics.get("entropy", 0) >= 4.5:
        positives.append("تفاصيل وتدرّجات جيدة.")
    if metrics.get("edge_density", 0) >= 0.05:
        positives.append("بنية خطوط واضحة (حواف كثيفة).")
    if is_blueprint and metrics.get("edge_density", 0) >= 0.05:
        positives.append("نمط مخطط: بنية هندسية سليمة.")

    if not reasons:
        reasons.append("كل المؤشرات ضمن الحدود الجيدة: تفاصيل وتباين ولون سليم.")
    if not advice:
        advice.append("لا حاجة لتعديل — الصورة صالحة للعرض.")

    score = max(0, min(100, score))
    return {
        "verdict": verdict,
        "score": score,
        "reasons_ar": reasons[:4],
        "advice_ar": advice[:3],
        "positives_ar": positives[:3],
        "soft_count": len(soft),
        "metrics": metrics,
    }


def check(data: Optional[bytes] = None, path: str = "", mode: str = "auto") -> Dict:
    """تحليل + حكم في خطوة واحدة."""
    return judge(analyze(data=data, path=path), mode=mode)


def verdict_ar(verdict: str) -> str:
    return {"ok": "✅ سليمة", "weak": "⚠️ ضعيفة", "reject": "❌ مرفوضة"}.get(verdict, verdict)


def summary_line(report: Dict) -> str:
    """سطر ملخّص عربي قصير للواجهة."""
    if not report:
        return ""
    m = report.get("metrics", {})
    v = report.get("verdict", "ok")
    icon = {"ok": "✅", "weak": "⚠️", "reject": "❌"}.get(v, "•")
    return (f"{icon} الجودة {report.get('score', 0)}/100 · "
            f"{m.get('width', 0)}×{m.get('height', 0)} · "
            f"تباين {m.get('std', 0)} · حواف {m.get('edge_density', 0)} · "
            f"لون {m.get('saturation', 0)}")


if __name__ == "__main__":  # فحص سريع يدوي
    import json
    import sys
    if len(sys.argv) > 1:
        print(json.dumps(check(path=sys.argv[1]), ensure_ascii=False, indent=2))
