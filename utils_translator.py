# utils_translator.py — DZ-RetroFit v20.1 — Translation & CSS Helpers
import re

def translate_request_for_ai(request_text: str, target_lang: str = "en") -> str:
    if target_lang != "en":
        return request_text
    arabic_chars = sum(1 for c in request_text if '\u0600' <= c <= '\u06FF')
    if arabic_chars < 3:
        return request_text
    translations = {
        "خلفية": "background", "بيضاء": "white", "سوداء": "black", "ذهبي": "gold",
        "أحمر": "red", "أزرق": "blue", "أخضر": "green", "لون": "color",
        "تغيير": "change", "أريد": "I want", "اضف": "add", "أضف": "add",
        "زر": "button", "حاسبة": "calculator", "مساحة": "area", "دائرة": "circle",
        "مربع": "square", "مستطيل": "rectangle", "جدول": "table", "رسم بياني": "chart",
        "رسم": "draw", "بيانات": "data", "نموذج": "form", "إدخال": "input",
        "عرض": "display", "حفظ": "save", "حذف": "delete", "تعديل": "modify",
        "بحث": "search", "فلتر": "filter", "تقرير": "report", "إشعار": "notification",
        "بريد": "email", "رسالة": "message", "صورة": "image", "ملف": "file",
        "تحميل": "upload", "تنزيل": "download", "CSS": "CSS", "HTML": "HTML",
        "Streamlit": "Streamlit", "Python": "Python", "قاعدة بيانات": "database",
        "SQLite": "SQLite", "رسم ثلاثي الأبعاد": "3D drawing", "نموذج ثلاثي الأبعاد": "3D model",
        "طباعة": "print", "تصنيع": "manufacturing", "منتج": "product", "سعر": "price",
        "تكلفة": "cost", "ربح": "profit", "عمولة": "commission", "ضريبة": "tax",
        "زبون": "client", "طلب": "order", "فاتورة": "invoice", "عقد": "contract",
        "براءة اختراع": "patent", "مخترع": "inventor", "مهندس": "engineer",
        "مصنع": "factory", "ورشة": "workshop", "مواد": "materials", "حديد": "steel",
        "ألمنيوم": "aluminum", "خشب": "wood", "بلاستيك": "plastic", "جبس": "plaster",
        "خرسانة": "concrete", "ابيض": "white", "أبيض": "white", "يكون": "be",
        "ان": "that", "في": "in", "واجهة": "interface", "الزبون": "client",
        "المنصة": "platform", "الصفحة": "page", "الرئيسية": "main", "التحكم": "control",
        "لوحة": "panel", "الادارة": "admin", "الإدارة": "admin", "الطلبات": "orders",
        "المنتجات": "products", "المخترعين": "inventors", "المحاسبة": "accounting",
        "التقارير": "reports", "البحث": "search", "الملكية": "property",
        "الصناعية": "industrial", "الهندسة": "engineering", "العكسية": "reverse",
        "الذكاء": "intelligence", "الاصطناعي": "artificial", "التلقائي": "automatic",
        "الذكي": "smart", "العمولة": "commission", "الضريبة": "tax", "الربح": "profit",
        "الصافي": "net", "الإجمالي": "total", "الكمية": "quantity", "السعر": "price",
        "التكلفة": "cost", "المواد": "materials", "العمالة": "labor",
        "التصنيع": "manufacturing", "التسليم": "delivery", "الجودة": "quality",
        "الفحص": "inspection", "المراجعة": "review", "الاعتماد": "approval",
        "الرفض": "rejection", "الحذف": "deletion", "التحديث": "update",
        "الإضافة": "addition", "التعديل": "modification", "الحفظ": "saving",
        "الإلغاء": "cancellation", "التثبيت": "installation", "المعاينة": "preview",
        "التوليد": "generation", "الكود": "code", "البرمجة": "programming",
        "الوحدة": "module", "الملف": "file", "المجلد": "folder", "المسار": "path",
        "السجل": "log", "التاريخ": "date", "الوقت": "time", "الآن": "now",
        "اليوم": "today", "الشهر": "month", "السنة": "year", "العملة": "currency",
        "الدينار": "dinar", "الجزائري": "Algerian", "الدولار": "dollar",
        "الولاية": "state", "الجلفة": "Djelfa", "الجزائر": "Algeria",
        "العربية": "Arabic", "الإنجليزية": "English", "الفرنسية": "French",
    }
    translated = request_text
    for ar, en in translations.items():
        translated = re.sub(r'(?<![\w])' + re.escape(ar) + r'(?![\w])', en, translated, flags=re.IGNORECASE)
    final = f"[USER REQUEST — ORIGINAL LANGUAGE: ARABIC]\n{translated}\n\n[ORIGINAL]: {request_text}"
    return final

def is_css_content(text: str) -> bool:
    text = text.strip()
    has_braces = "{" in text and "}" in text
    has_css_props = any(prop in text.lower() for prop in [
        "background", "color", "font", "margin", "padding", "border", "width",
        "height", "display", "position", "flex", "grid", "opacity", "transform",
        "animation", "!important", "px", "em", "rem", "%", "#", "rgb", "rgba"
    ])
    return has_braces and has_css_props

def wrap_css_for_streamlit(css_code: str) -> str:
    clean_css = css_code.strip().strip('"').strip("'").strip("`")
    return f'''import streamlit as st
from injector_dz_v3 import inject_dynamic_css

inject_dynamic_css("""
{clean_css}
""")
'''
