# -*- coding: utf-8 -*-
"""
parts_split_3d_dz.py — DZ-RetroFit v25.43
فصل صورة شيء مركّب إلى قطع منفصلة ← مجسمات 3D عبر المحركات المجانية الموجودة أصلاً.

═════════════════════════════ مواصفة (Elephant / Goldfish) ═════════════════════════════
الهدف:       من صورة واحدة لشيء ميكانيكي، استخراج عدة قطع منفصلة كملفات GLB/STL
             قابلة للتحميل، مع وسم صادق لحالة المقاس (مرجعي / غير قياسي).
المدخل:      صورة PNG/JPG (≤ 8 م.ب) + حد أقصى لعدد القطع + اختيارياً قطعة مرجعية
             وطولها الحقيقي بالمم. لا يُطلب أي ملف إضافي ولا مفتاح جديد.
المخرَج:     مجلد parts_split_<وقت>/ فيه part_XX.png + part_XX.glb/.obj/.stl
             + manifest.json بمنطق الفصل وحالة المقاس وعدد القطع الناجحة.
عتبة النجاح: ≥ قطعتين منفصلتين في الصور ذات الفجوات الواضحة؛ صفر ادّعاء مقاس بلا مرجع؛
             كل قطعة تُولَّد عبر محرك مجاني مُثبَّت أصلاً في modules_3d_engine_dz.
الحالات الحدّية: صورة < 400 بكسل · خلفية معقّدة · قطع ملتصقة · فشل كل سيرفر مجاني ·
             انقطاع شبكة · عدم توفر rembg (تراجع إلى GrabCut) · أسماء مسارات عربية.
ما لا نفعله: لا PartCrafter (يحتاج CUDA 8 ج.ب ورخصة نموذج غير تجاري)، لا حزم جديدة،
             لا رفع إلى سحابة غير سيرفرات 3D المعتمدة في المشروع، لا ادّعاء مقاس
             حقيقي من صورة بلا مرجع قياس — الناتج يُوسم «غير قياسي» صراحةً.
══════════════════════════════════════════════════════════════════════════════════════

البدائل المجانية المستعملة (كلها محلية أو ضمن سيرفرات المشروع الحالية):
  1) u2net عبر rembg (وزن 176 م.ب محفوظ محلياً في ~/.rembg/models/u2net) — إزالة الخلفية.
  2) OpenCV GrabCut + distance-transform watershed — فصل القطع المتقاربة بلا نموذج.
  3) سيرفرات Hugging Face المجانية (TRELLIS / Hunyuan3D) عبر generate_3d_unified — تحويل كل قطعة لمجسم.
المقاس: إعادة تحجيم صادقة عبر convert_glb عند وجود قطعة مرجعية معلومة الطول؛ وإلا بلا تحجيم.
"""

from __future__ import annotations

import json
import os
import re
import time
import uuid
from typing import Callable, Dict, List, Optional

import cv2
import numpy as np

import modules_3d_engine_dz as dz3d

__version__ = "v25.43"


# ────────────────────────────── أدوات صور محلية ──────────────────────────────
def _imread(path: str):
    """قراءة صورة بمسار عربي/بمسافات (cv2.imread يفشل على ويندوز مع Unicode)."""
    try:
        buf = np.fromfile(path, dtype=np.uint8)
        return cv2.imdecode(buf, cv2.IMREAD_COLOR)
    except Exception:
        return None


def _imwrite(path: str, img: np.ndarray) -> bool:
    ext = os.path.splitext(path)[1] or ".png"
    try:
        ok, buf = cv2.imencode(ext, img)
        if not ok:
            return False
        buf.tofile(path)
        return True
    except Exception:
        return False


def _safe_name(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "_", (text or "dz_parts")).strip("_") or "dz_parts"


def _fresh_dir(parent: str) -> str:
    path = os.path.join(parent, "parts_split_" + time.strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:4])
    os.makedirs(path, exist_ok=True)
    return path


# ────────────────────────────── 1) فصل القطع ──────────────────────────────
def segment_parts(image_path: str, out_dir: str = "", min_area_frac: float = 0.015,
                  max_parts: int = 8, use_rembg: bool = True) -> Dict:
    """
    تُعيد {"success", "parts":[{index,crop_path,mask_path,pixel_h,area_frac,bbox}],
           "method", "warnings", "dir", "image_size"}.
    لا تكتب سوى صور القطع داخل مجلد جديد — لا تلمس الصورة الأصلية.
    """
    out: Dict = {"success": False, "parts": [], "method": "", "warnings": [],
                 "dir": "", "image_size": [0, 0], "error": ""}
    img = _imread(image_path)
    if img is None or img.size == 0:
        out["error"] = "تعذّرت قراءة الصورة (ملف تالف أو صيغة غير مدعومة)."
        return out
    h, w = img.shape[:2]
    out["image_size"] = [w, h]
    if w < 120 or h < 120:
        out["warnings"].append("الصورة صغيرة جداً — الفصل تقريبي وغير موثوق.")
    parent = out_dir or os.path.dirname(os.path.abspath(image_path))
    os.makedirs(parent, exist_ok=True)
    work = _fresh_dir(parent)
    out["dir"] = work

    # 1) قناع المقدمة: u2net محلياً إن وُجد، وإلا GrabCut
    mask = None
    if use_rembg:
        try:
            from rembg import new_session, remove
            session = new_session("u2net")
            rgba = remove(cv2.cvtColor(img, cv2.COLOR_BGR2RGB), session=session, alpha_matting=False)
            alpha = np.asarray(rgba)[:, :, 3]
            mask = (alpha > 24).astype(np.uint8) * 255
            out["method"] = "rembg/u2net + connected components"
        except Exception as e:
            out["warnings"].append(f"تعذّر u2net محلياً ({type(e).__name__}) — ما زال GrabCut متاحاً.")
    if mask is None:
        grab = np.zeros((h, w), np.uint8)
        bgd = np.zeros((1, 65), np.float64)
        fgd = np.zeros((1, 65), np.float64)
        try:
            cv2.grabCut(img, grab, (int(w * .04), int(h * .04), max(1, int(w * .92)), max(1, int(h * .92))),
                        bgd, fgd, 4, cv2.GC_INIT_WITH_RECT)
            mask = np.where((grab == cv2.GC_FGD) | (grab == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)
            out["method"] = "OpenCV GrabCut + connected components"
        except Exception as e:
            out["error"] = f"فشل فصل المقدمة: {e}"
            return out

    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=1)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=1)

    min_area = max(140, int(min_area_frac * w * h))
    pieces = _components(mask, min_area)
    # 2) إن كانت القطع ملتصقة في كتلة واحدة → watershed يفصلها عند أضيق نقطة
    if len(pieces) < 2 and mask.any():
        dist = cv2.distanceTransform(mask, cv2.DIST_L2, 5)
        peak = float(dist.max())
        if peak > 2.0:
            sure = (dist >= peak * 0.42).astype(np.uint8)
            n, labels = cv2.connectedComponents(sure, 8)
            if 1 < n <= max_parts + 2:
                markers = labels.astype(np.int32) + 1
                markers[mask == 0] = 0
                try:
                    cv2.watershed(img, markers)
                    split = []
                    for k in range(2, int(markers.max()) + 1):
                        comp = (markers == k).astype(np.uint8) * 255
                        if int(np.count_nonzero(comp)) >= min_area:
                            split.append(comp)
                    if len(split) >= 2:
                        pieces = _components_multi(split, min_area)
                        out["method"] += " + watershed (قطع ملتصقة)"
                        out["warnings"].append("القطع كانت ملتصقة — الفصل عند أضيق نقطة تقريبي.")
                except Exception as e:
                    out["warnings"].append(f"watershed لم ينجح ({type(e).__name__}) — بقي الفصل الأول.")
    if not pieces:
        out["error"] = "لم يُعثر على قطع منفصلة ذات مساحة كافية. جرّب صورة بخلفية سادة أو ارفع كل قطعة وحدها."
        return out

    n_found = len(pieces)
    pieces = sorted(pieces, key=lambda p: p["area"], reverse=True)[:min(10, max(2, int(max_parts)))]
    pad = max(4, int(min(w, h) * 0.035))
    parts: List[Dict] = []
    for i, pc in enumerate(pieces, 1):
        x0, y0, x1, y1 = pc["bbox"]
        ax0, ay0 = max(0, x0 - pad), max(0, y0 - pad)
        ax1, ay1 = min(w, x1 + pad), min(h, y1 + pad)
        crop = np.full((ay1 - ay0, ax1 - ax0, 3), 255, dtype=np.uint8)
        sub = img[ay0:ay1, ax0:ax1]
        local = pc["mask"][ay0:ay1, ax0:ax1] > 0
        crop[local] = sub[local]
        cp = os.path.join(work, f"part_{i:02d}.png")
        mp = os.path.join(work, f"part_{i:02d}_mask.png")
        if not _imwrite(cp, crop) or not _imwrite(mp, pc["mask"][y0:y1, x0:x1]):
            continue
        parts.append({"index": i, "crop_path": cp, "mask_path": mp,
                      "pixel_h": int(y1 - y0), "pixel_w": int(x1 - x0),
                      "area": int(pc["area"]), "area_frac": round(pc["area"] / float(w * h), 4),
                      "bbox": [int(x0), int(y0), int(x1), int(y1)]})
    out["parts"] = parts
    out["success"] = bool(parts)
    if n_found > len(parts):
        out["warnings"].append(f"وُجدت {n_found} قطعة لكن الحد الحالي عرض {len(parts)} فقط — ارفع الحد إن لزم.")
    return out


def _components(mask: np.ndarray, min_area: int) -> List[Dict]:
    n, labels, stats, _ = cv2.connectedComponentsWithStats((mask > 0).astype(np.uint8), 8)
    res = []
    for k in range(1, n):
        area = int(stats[k, cv2.CC_STAT_AREA])
        if area < min_area:
            continue
        x = int(stats[k, cv2.CC_STAT_LEFT]); y = int(stats[k, cv2.CC_STAT_TOP])
        ww = int(stats[k, cv2.CC_STAT_WIDTH]); hh = int(stats[k, cv2.CC_STAT_HEIGHT])
        res.append({"mask": (labels == k).astype(np.uint8) * 255, "area": area,
                    "bbox": (x, y, x + ww, y + hh)})
    return res


def _components_multi(masks: List[np.ndarray], min_area: int) -> List[Dict]:
    res = []
    for m in masks:
        ys, xs = np.where(m > 0)
        if not len(xs):
            continue
        area = int(len(xs))
        if area < min_area:
            continue
        res.append({"mask": m, "area": area,
                    "bbox": (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)})
    return res


# ──────────────────────── 2) كل قطعة ← مجسم 3D ────────────────────────
def _glb_from_result(res: Dict) -> str:
    p = res.get("local_path") or ""
    if not p:
        url = str(res.get("model_url") or "")
        if url.startswith("file://"):
            p = url[7:]
    return p if p and os.path.exists(p) else ""


def build_parts(image_path: str, out_dir: str, name: str = "dz_parts", max_parts: int = 8,
                reference_index: int = -1, reference_mm: float = 0.0,
                engine: str = "trellis_free", use_rembg: bool = True,
                seg: Optional[Dict] = None,
                on_progress: Optional[Callable[[int, str], None]] = None) -> Dict:
    """
    يفصل الصورة (أو يستعمل seg الجاهز من الواجهة) ثم يرسل كل قطعة للمحرك المجاني.
    reference_index هو رقم القطعة (1-based) التي يعرف المستخدم طولها الحقيقي؛
    إن لم يُعطَ، كل المجسمات بلا تحجيم ويُوسم الناتج «غير قياسي».
    """
    def prog(p: int, t: str):
        if on_progress:
            try:
                on_progress(max(0, min(100, int(p))), t)
            except Exception:
                pass

    if seg is None:
        prog(2, "فصل الصورة إلى قطع ...")
        seg = segment_parts(image_path, out_dir, max_parts=max_parts, use_rembg=use_rembg)
    if not seg.get("success") or not seg.get("parts"):
        return {"success": False, "error": seg.get("error", "لم يُعثر على قطع منفصلة."),
                "warnings": seg.get("warnings", []), "parts": []}

    out = os.path.join(out_dir, "parts_split_" + time.strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:4])
    os.makedirs(out, exist_ok=True)
    safe = _safe_name(name)
    entries: List[Dict] = []
    parts = list(seg["parts"])
    n = len(parts)
    ref_ok = bool(reference_mm and reference_mm > 0 and 1 <= int(reference_index) <= n)
    ref_h = float(parts[int(reference_index) - 1]["pixel_h"]) if ref_ok else 0.0
    scale_mode = "مرجعي (تقديري)" if ref_ok else "غير قياسي"

    for i, p in enumerate(parts, 1):
        def part_cb(pct, text, _i=i):
            prog(int((_i - 1 + pct / 100.0) / n * 100), f"قطعة {_i:02d}/{n}: {text}")

        entry = {"index": p["index"], "crop": p["crop_path"], "mask": p["mask_path"],
                 "area_frac": p["area_frac"], "pixel_h": p["pixel_h"], "pixel_w": p["pixel_w"],
                 "target_mm": 0.0, "success": False, "glb": "", "obj": "", "stl": "",
                 "faces": 0, "size_mm": None, "error": "", "engine": engine, "space": ""}
        try:
            res = dz3d.generate_3d_unified(p["crop_path"], f"{safe}_part{i:02d}",
                                           engine=engine, out_dir=out,
                                           on_progress=part_cb, quality="balanced")
            glb = _glb_from_result(res)
            if not res.get("success") or not glb:
                entry["error"] = str(res.get("error") or "لم يُرجع المحرك ملف مجسم")
            else:
                target = round(reference_mm * (p["pixel_h"] / ref_h), 2) if ref_ok else 0.0
                conv = dz3d.convert_glb(glb, target)
                entry.update({"success": True, "glb": glb, "obj": conv.get("obj", ""),
                              "stl": conv.get("stl", ""), "faces": int(conv.get("faces", 0)),
                              "size_mm": conv.get("size_mm"), "target_mm": target,
                              "space": str(res.get("space", "")),
                              "engine": str(res.get("actual_engine", engine))})
                if conv.get("error"):
                    entry["error"] = conv["error"]
        except Exception as e:
            entry["error"] = f"{type(e).__name__}: {e}"
        entries.append(entry)

    ok = sum(1 for e in entries if e["success"])
    manifest = {
        "version": __version__, "created": time.strftime("%Y-%m-%d %H:%M:%S"),
        "source": os.path.basename(image_path), "split_method": seg.get("method", ""),
        "part_count": len(entries), "succeeded": ok, "scale_mode": scale_mode,
        "reference": {"index": int(reference_index) if ref_ok else 0,
                      "mm": float(reference_mm) if ref_ok else 0.0,
                      "pixel_h": ref_h},
        "disclaimer": ("نتيجة تقديرية: الأبعاد مشتقة من قطعة مرجعية واحدة بافتراض أن كل القطع "
                       "في نفس العمق ومستوى الصورة — ليست مقاسات هندسية معتمدة."
                       if ref_ok else
                       "لا يوجد مرجع قياس: النسب فقط صحيحة والأبعاد «غير قياسي» — لا تُستعمل للتصنيع."),
        "parts": [{k: e[k] for k in ("index", "glb", "obj", "stl", "size_mm", "target_mm", "success", "error")}
                  for e in entries],
    }
    mpath = os.path.join(out, "manifest.json")
    tmp = mpath + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    os.replace(tmp, mpath)
    prog(100, "اكتمل")
    warnings = list(seg.get("warnings", []))
    if not ref_ok:
        warnings.append("لم تُحدَّد قطعة مرجعية ⇒ كل النتائج «غير قياسي» — أضف مسطرة أو قطر معروف في الصورة لأبعاد أفضل.")
    return {"success": ok > 0, "parts_dir": out, "parts": entries,
            "manifest": manifest, "manifest_path": mpath, "scale_mode": scale_mode,
            "succeeded": ok, "warnings": warnings}


def get_parts_report() -> Dict:
    """فحص البيئة المحلية: هل rembg/u2net وcv2 وtrimesh جاهزة؟ بلا تنزيل ولا شبكة."""
    rep = {"cv2": False, "numpy": False, "rembg": False, "u2net": False, "trimesh": False,
           "gradio_client": False}
    try:
        import cv2 as _c; rep["cv2"] = bool(_c.__version__)
    except Exception:
        pass
    try:
        import numpy as _n; rep["numpy"] = bool(_n.__version__)
    except Exception:
        pass
    try:
        import rembg  # noqa: F401
        rep["rembg"] = True
        p = os.path.join(os.path.expanduser("~"), ".rembg", "models", "u2net", "u2net.onnx")
        rep["u2net"] = os.path.exists(p) and os.path.getsize(p) > 1000
    except Exception:
        pass
    try:
        import trimesh  # noqa: F401
        rep["trimesh"] = True
    except Exception:
        pass
    try:
        import gradio_client  # noqa: F401
        rep["gradio_client"] = True
    except Exception:
        pass
    return rep
