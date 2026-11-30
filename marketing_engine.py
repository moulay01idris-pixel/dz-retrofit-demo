# marketing_engine.py — DZ-RetroFit v20.1 — Marketing & Ads
from typing import Dict

def generate_marketplace_ad(product_name: str, price: int, category: str, location: str = "Djelfa") -> str:
    templates = {
        "ديكورات ومواد إنشائية حديثة": [
            f"🌟 {product_name} — فخامة عصرية لمنزلك!",
            f"✅ جودة عالية | ✅ تركيب سريع | ✅ ضمان 12 شهر",
            f"📍 متوفر في {location} وضواحيها — التوصيل ممكن",
            f"💰 السعر: {price:,} دج فقط! (سعر خاص لأول 5 طلبات)",
            f"📞 راسلنا الآن عبر Messenger أو اتصل مباشرة للحجز المسبق",
            "#ديكور_الجلفة #مواد_بناء #تجديد_منزل #DZ_RetroFit"
        ],
        "قوالب وعتاد صناعي ميكانيكي": [
            f"⚙️ {product_name} — دقة صناعية جزائرية!",
            f"✅ مقاومة 30%+ | ✅ هندسة عكسية معتمدة | ✅ فحص جودة",
            f"📍 ورشة {location} — استلام فوري أو توصيل",
            f"💰 {price:,} دج — سعر تنافسي مقابل جودة عالمية",
            f"🔧 نستقبل طلبات التصنيع المخصص حسب المقاس",
            "#عتاد_صناعي #هندسة_عكسية #ورشة_الجلفة #صناعة_جزائرية"
        ],
        "قطع غيار وعتاد منزلي وهياكل": [
            f"🔩 {product_name} — قطع أصلية بمعايير دولية!",
            f"✅ متوافق 100% | ✅ ضمان استبدال | ✅ سعر المصنع",
            f"📍 {location} — توصيل لكامل الولاية",
            f"💰 فقط {price:,} دج — خصم للكميات",
            f"📲 أرسل صورة القطعة المعطلة واحصل على بديل فوري",
            "#قطع_غيار #صيانة_منزل #الجلفة #DZ_Market"
        ]
    }
    lines = templates.get(category, templates["ديكورات ومواد إنشائية حديثة"])
    return "\n".join(lines)

def generate_monthly_report(orders_count: int, revenue: float, profit: float,
                             top_product: str, top_category: str, avg_delivery_days: float) -> str:
    from datetime import datetime
    return f"""
📊 تقرير DZ-RetroFit الشهري — {datetime.now().strftime('%B %Y')}
═══════════════════════════════════════════════════════════════

📈 الأداء المالي:
   • إجمالي الطلبات: {orders_count}
   • الإيرادات: {revenue:,.0f} دج
   • صافي الربح: {profit:,.0f} دج
   • هامش الربح: {(profit/revenue*100) if revenue > 0 else 0:.1f}%

🏆 الأكثر مبيعاً:
   • المنتج: {top_product}
   • الفئة: {top_category}

⏱️ متوسط وقت التسليم: {avg_delivery_days:.1f} يوم

💡 توصيات AI:
   1. زيادة التركيز على فئة "{top_category}" لأنها الأكثر ربحية
   2. تقليل وقت التسليم بتحسين التنسيق مع المصانع
   3. تفعيل نظام الولاء للزبائن المتكررين
   4. مراجعة عروض الأسعار للمنتجات ذات الهامش المنخفض
   5. استغلال Tripo3D لجذب زبائن جدد عبر النماذج ثلاثية الأبعاد

═══════════════════════════════════════════════════════════════
"""
