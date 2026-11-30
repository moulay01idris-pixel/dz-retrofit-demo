# DZ-RetroFit v20.1 — modules_dz_v3.py — Lightweight Unified Facade
# Re-exports all functions from sub-modules for backward compatibility
# Part of: Molecular Split Protocol

# ── Engineering ──
from safety_reverse_eng import run_reverse_engineering_calculator

# ── Finance ──
from fiscal_insulation import run_financial_accounting_system

# ── Quotation ──
from quotation_generator import generate_quotation

# ── INAPI & Smart Modification ──
from inapi_smart_mod import search_inapi, generate_smart_modifications

# ── 3D (Tripo3D) ──
from tripo3d_engine import generate_3d_from_image, check_tripo3d_status

# ── CAD Viewer ──
from cad_viewer_html import generate_cad_viewer_html

# ── PDF ──
from pdf_generator import (
    generate_preliminary_search_report,
    generate_patent_search_certificate,  # اسم قديم — توافق خلفي (B-2)
)

# ── Contracts ──
from patent_contracts import generate_smart_contract

# ── Marketing ──
from marketing_engine import generate_marketplace_ad, generate_monthly_report

# ── Utils ──
from utils_translator import translate_request_for_ai, is_css_content, wrap_css_for_streamlit

__all__ = [
    "run_reverse_engineering_calculator",
    "run_financial_accounting_system",
    "generate_quotation",
    "search_inapi",
    "generate_smart_modifications",
    "generate_3d_from_image",
    "check_tripo3d_status",
    "generate_cad_viewer_html",
    "generate_preliminary_search_report",
    "generate_patent_search_certificate",  # اسم قديم (Deprecated) — يُزال في v26
    "generate_smart_contract",
    "generate_marketplace_ad",
    "generate_monthly_report",
    "translate_request_for_ai",
    "is_css_content",
    "wrap_css_for_streamlit",
]
