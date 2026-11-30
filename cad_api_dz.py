# -*- coding: utf-8 -*-
# cad_api_dz.py — واجهة FastAPI لخط cad_pro_dz (صورة مخطط → DXF)
# التشغيل:  uvicorn cad_api_dz:app --host 0.0.0.0 --port 8800
# الاختبار: curl -F "file=@plan.png" -F "dimension_unit=auto" http://localhost:8800/convert -o plan.dxf
import base64
import threading
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, Response

from cad_pro_dz import PipelineConfig, convert_dxf_to_dwg, convert_image_to_dxf
from cad_pro_dz.ocr_engine import get_backend

MAX_UPLOAD = 25 * 1024 * 1024
app = FastAPI(title="DZ-RetroFit CAD Pro API", version="1.0")
_lock = threading.Lock()        # PaddleOCR ليس آمناً للتنفيذ المتوازي؛ نُسلسل طلبات القراءة


def _cfg(dimension_unit: str, mm_per_px: Optional[float], ocr: str, ref_px: Optional[float],
         ref_mm: Optional[float]) -> PipelineConfig:
    if dimension_unit not in ("auto", "m", "cm", "mm"):
        raise HTTPException(422, "dimension_unit يجب أن تكون auto|m|cm|mm")
    if ocr not in ("paddle", "tesseract", "none"):
        raise HTTPException(422, "ocr يجب أن تكون paddle|tesseract|none")
    cfg = PipelineConfig(dimension_unit=dimension_unit, ocr_backend=ocr)
    if mm_per_px:
        cfg.manual_mm_per_px = mm_per_px
    elif ref_px and ref_mm:
        cfg.manual_ref = (ref_px, ref_mm)
    return cfg


def _run(data: bytes, cfg: PipelineConfig):
    with _lock:
        return convert_image_to_dxf(data, cfg)


@app.on_event("startup")
def _warm():
    """تحميل نماذج OCR مرة واحدة عند الإقلاع (أول طلب لا ينتظر)."""
    try:
        be = get_backend(PipelineConfig())
        if hasattr(be, "_ensure"):
            be._ensure()
    except Exception as e:
        print("[warn] تعذّر تسخين PaddleOCR:", str(e)[:160])


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/convert")
async def convert(file: UploadFile = File(...), dimension_unit: str = Form("auto"), ocr: str = Form("paddle"),
                  mm_per_px: Optional[float] = Form(None), ref_px: Optional[float] = Form(None),
                  ref_mm: Optional[float] = Form(None), fmt: str = Form("dxf")):
    """يعيد ملف DXF (أو DWG إن طُلب fmt=dwg وكان ODA File Converter مثبتاً). تفاصيل المقياس في الترويسات."""
    data = await file.read()
    if not data or len(data) > MAX_UPLOAD:
        raise HTTPException(413, "ملف فارغ أو أكبر من 25MB")
    r = await run_in_threadpool(_run, data, _cfg(dimension_unit, mm_per_px, ocr, ref_px, ref_mm))
    if not r.success:
        raise HTTPException(422, r.error)
    body, ext, mime = r.dxf_bytes, "dxf", "application/dxf"
    if fmt == "dwg":
        dwg = convert_dxf_to_dwg(r.dxf_bytes)
        if dwg is None:
            raise HTTPException(501, "تحويل DWG يحتاج ODA File Converter (متغير ODA_CONVERTER)")
        body, ext, mime = dwg, "dwg", "application/acad"
    return Response(content=body, media_type=mime, headers={
        "Content-Disposition": f'attachment; filename="plan.{ext}"',
        "X-Scale-MM-Per-Px": f"{r.stats['mm_per_px']:.5f}",
        "X-Scale-Verified": str(bool(r.stats["scale_verified"])).lower(),
        "X-Scale-Confidence": str(r.stats["scale_confidence"])})


@app.post("/convert/report")
async def convert_report(file: UploadFile = File(...), dimension_unit: str = Form("auto"), ocr: str = Form("paddle"),
                         mm_per_px: Optional[float] = Form(None), ref_px: Optional[float] = Form(None),
                         ref_mm: Optional[float] = Form(None)):
    """JSON: إحصاءات + تحذيرات + مراكز الأعمدة + DXF وصورة التحقق بترميز base64."""
    data = await file.read()
    if not data or len(data) > MAX_UPLOAD:
        raise HTTPException(413, "ملف فارغ أو أكبر من 25MB")
    r = await run_in_threadpool(_run, data, _cfg(dimension_unit, mm_per_px, ocr, ref_px, ref_mm))
    if not r.success:
        raise HTTPException(422, r.error)
    return JSONResponse({
        "stats": r.stats, "warnings": r.warnings, "columns": r.column_centers_mm(),
        "scale": {"mm_per_px": r.scale.mm_per_px, "verified": r.scale.verified, "method": r.scale.method,
                  "confidence": r.scale.confidence, "note": r.scale.note},
        "dxf_b64": base64.b64encode(r.dxf_bytes).decode(),
        "overlay_png_b64": base64.b64encode(r.overlay_png or b"").decode()})
