# fiscal_insulation.py — DZ-RetroFit v20.1 — Financial Accounting
from datetime import datetime
from typing import Dict

def run_financial_accounting_system(cost_mat: float, cost_lab: float, price: float, qty: int,
                                     commission_rate: float = 0.15, overhead: float = 0,
                                     tax_rate: float = 0.005) -> Dict:
    if qty <= 0:
        raise ValueError("الكمية يجب أن تكون أكبر من صفر")
    if price <= 0 or cost_mat < 0 or cost_lab < 0:
        raise ValueError("الأسعار والتكاليف يجب أن تكون موجبة")
    total_cost = (cost_mat + cost_lab + overhead) * qty
    gross_revenue = price * qty
    net_profit = gross_revenue - total_cost
    tax_ifu = gross_revenue * tax_rate
    my_commission = gross_revenue * commission_rate
    final_cash = net_profit - tax_ifu - my_commission
    margin_pct = (net_profit / gross_revenue * 100) if gross_revenue > 0 else 0
    threshold_warning = gross_revenue >= 2_000_000
    return {
        "gross_revenue": gross_revenue, "total_cost": total_cost, "net_profit": net_profit,
        "tax_ifu": tax_ifu, "my_commission": my_commission, "final_cash": final_cash,
        "margin_pct": round(margin_pct, 2), "threshold_warning": threshold_warning,
        "tax_rate": tax_rate, "commission_rate": commission_rate, "qty": qty,
        "timestamp": datetime.now().isoformat()
    }
