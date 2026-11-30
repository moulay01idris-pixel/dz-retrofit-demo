# quotation_generator.py — DZ-RetroFit v25.5 — Smart Quotation
from datetime import datetime, timedelta
from typing import Dict

def generate_quotation(product_name: str, material: str, dimensions: str, qty: int,
                        complexity: str = "medium", urgency: str = "normal") -> Dict:
    complexity_multipliers = {"low": 1.0, "medium": 1.4, "high": 2.2, "extreme": 3.5}
    urgency_multipliers = {"normal": 1.0, "urgent": 1.3, "critical": 1.6}
    base_cost = 5000
    name_lower = product_name.lower()
    if "كرسي" in product_name or "chair" in name_lower: base_cost = 8000
    elif "محرك" in product_name or "engine" in name_lower: base_cost = 150000
    elif "قالب" in product_name or "mold" in name_lower: base_cost = 45000
    elif "لوحة" in product_name or "panel" in name_lower: base_cost = 12000
    elif "هيكل" in product_name or "frame" in name_lower: base_cost = 25000
    elif "باب" in product_name or "door" in name_lower: base_cost = 18000
    elif "نافذة" in product_name or "window" in name_lower: base_cost = 14000
    material_multipliers = {
        "plaster": 1.0, "wood": 1.2, "plastic": 1.5, "steel": 2.5,
        "aluminum": 3.0, "composite": 4.0, "concrete": 1.8
    }
    comp_mult = complexity_multipliers.get(complexity, 1.4)
    urg_mult = urgency_multipliers.get(urgency, 1.0)
    mat_mult = material_multipliers.get(material, 1.0)
    unit_cost = base_cost * mat_mult * comp_mult
    unit_price = unit_cost * urg_mult * 1.4
    total_price = unit_price * qty
    labor_hours = max(2, base_cost / 1000 * comp_mult)
    delivery_days = {"normal": 14, "urgent": 7, "critical": 3}.get(urgency, 14)
    return {
        "product_name": product_name, "material": material, "dimensions": dimensions, "qty": qty,
        "complexity": complexity, "urgency": urgency, "unit_cost": round(unit_cost, 0),
        "unit_price": round(unit_price, 0), "total_price": round(total_price, 0),
        "labor_hours": round(labor_hours, 1), "delivery_days": delivery_days,
        "valid_until": (datetime.now() + timedelta(days=7)).strftime("%Y-%m-%d"),
        "notes": f"عرض سعر تلقائي لـ {product_name} | صلاحية 7 أيام"
    }
