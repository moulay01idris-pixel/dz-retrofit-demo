# safety_reverse_eng.py — DZ-RetroFit v25.7 — Reverse Engineering Calculator
import math
from typing import Dict

def run_reverse_engineering_calculator(orig_len: float, orig_wid: float, orig_depth: float = 10.0,
                                        material: str = "plaster", safety_factor: float = 1.30) -> Dict:
    materials_db = {
        "plaster": {"density": 900, "elasticity": 2.5, "thermal_exp": 0.012, "cost_kg": 80, "label_ar": "جبس"},
        "steel": {"density": 7850, "elasticity": 200, "thermal_exp": 0.012, "cost_kg": 350, "label_ar": "حديد"},
        "aluminum": {"density": 2700, "elasticity": 69, "thermal_exp": 0.023, "cost_kg": 650, "label_ar": "ألمنيوم"},
        "wood": {"density": 600, "elasticity": 12, "thermal_exp": 0.003, "cost_kg": 200, "label_ar": "خشب"},
        "concrete": {"density": 2400, "elasticity": 30, "thermal_exp": 0.010, "cost_kg": 120, "label_ar": "خرسانة"},
        "plastic": {"density": 950, "elasticity": 3.0, "thermal_exp": 0.080, "cost_kg": 400, "label_ar": "بلاستيك"},
        "composite": {"density": 1600, "elasticity": 150, "thermal_exp": 0.015, "cost_kg": 800, "label_ar": "مركب"}
    }
    mat = materials_db.get(material, materials_db["plaster"])
    opt_len = orig_len * safety_factor
    opt_wid = orig_wid * safety_factor
    opt_depth = orig_depth * (1 + (safety_factor - 1) * 0.5)
    volume = (opt_len / 1000) * (opt_wid / 1000) * (opt_depth / 1000)
    mass = volume * mat["density"]
    stress = (mass * 9.81) / ((opt_len/1000) * (opt_wid/1000))
    thermal_stress = mat["elasticity"] * mat["thermal_exp"] * 40
    material_cost = mass * mat["cost_kg"]
    return {
        "opt_len": round(opt_len, 2), "opt_wid": round(opt_wid, 2), "opt_depth": round(opt_depth, 2),
        "volume_m3": round(volume, 4), "mass_kg": round(mass, 2), "stress_pa": round(stress, 2),
        "thermal_stress_mpa": round(thermal_stress, 2), "material_cost_dzd": round(material_cost, 0),
        "safety_factor": safety_factor, "material": material, "material_label_ar": mat["label_ar"],
        "compliance_note": (f"الأبعاد المعدلة تتجاوز عتبة التغيير 30% (معامل الأمان {safety_factor:.2f})"
                            if (safety_factor - 1) >= 0.30 else
                            f"⚠️ التغيير أقل من 30% (معامل الأمان {safety_factor:.2f}) — ارفع المعامل إلى 1.30 أو أكثر")
    }
