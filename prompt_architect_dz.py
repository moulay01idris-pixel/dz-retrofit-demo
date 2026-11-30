# -*- coding: utf-8 -*-
# prompt_architect_dz.py — DZ-RetroFit v25.15 — Prompt Architect (هندسة الأوامر الاحترافية)
# ══════════════════════════════════════════════════════════════════════════════
# ★ v25.15 — «أفضل برومت تحويل النص إلى صور في العالم» لمنصة DZ-RetroFit.
#
# المشكلة القديمة (v25.12):
#   الترجمة كانت **كلمة بكلمة** عبر قاموس ⇒ تكسر ترتيب الجملة العربية (RTL→LTR)
#   وتُنتج برومت رقيقاً بلا كاميرا/إضاءة/ألوان ⇒ الصورة ضعيفة.
#
# الحل الجديد — ثلاث طبقات:
#   1) STRUCTURED SLOTS  : استخراج «الفتحات» (مادة/لون/شكل/منظور/قياس/بيئة) من النص العربي.
#   2) OFFLINE COMPOSER  : تركيب برومت احترافي بترتيب BFL الرسمي
#                           Subject → Action → Style → Context  (يعمل بلا أي مفتاح، مجاناً).
#   3) AI EXPANSION      : توسيع اختياري عبر نموذج نص مجاني (Gemini) مع تراجع آمن
#                           إلى Offline إن فشل (لا يُعطَّل التطبيق أبداً).
#
# مبادئ (من دليل Black Forest Labs الرسمي + أدلة 2026):
#   • ترتيب الكلمات مهم: ما يأتي أولاً يحظي بأولوية الانتباه.
#   • الطول المثالي 30–80 كلمة.
#   • FLUX / Nano-banana / Z-Image لا تدعم Negative Prompt ⇒ نُعيد صياغة
#     «بدون X» إلى صيغة إيجابية («X-free» / «clean ...»).
#   • الكاميرا والعدسة = أقوى رافعة للواقعية.
#   • ربط كود اللون Hex بالجسم نفسه لا «استخدم اللون X في الصورة».
#
# هذا الملف **لا يستورد** image_engines_dz (تفادي دورة استيراد)،
# ولا يستورد أي شيء من Streamlit (يبقى قابلاً للاختبار خارج التطبيق).
# ══════════════════════════════════════════════════════════════════════════════

import io
import json
import os
import re
import hashlib
import time
from typing import Dict, List, Optional, Tuple

# ── Environment loader (BOM-safe) ───────────────────────────────────────────
def _load_env_key(key_name: str) -> str:
    key = os.environ.get(key_name, "")
    if key:
        return key
    try:
        base = os.path.dirname(os.path.abspath(__file__))
        env_path = os.path.join(base, ".env")
        if not os.path.exists(env_path):
            env_path = ".env"
        with open(env_path, "r", encoding="utf-8-sig") as f:
            for line in f:
                if line.startswith(f"{key_name}="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    except Exception:
        pass
    return ""


def _mask(text: str, key: str) -> str:
    """يمسح المفتاح من أي نص قبل عرضه (أمان)."""
    t = str(text)
    if key and len(key) > 6:
        t = t.replace(key, key[:4] + "..." + key[-4:])
    return t


# ══════════════════════════════════════════════════════════════════════════════
# 1) قاموس الفتحات: العربية → (إنجليزي، نوع الفتحة)
#    يُبنى على القاموس القديم (image_engines_dz) ويوسّعه بمصطلحات الهندسة المدنية.
#    الترتيب أثناء المطابقة: الأطول أولاً (مثل «دراجة نارية» قبل «دراجة»).
# ══════════════════════════════════════════════════════════════════════════════

AR_SLOTS: Dict[str, Tuple[str, str]] = {
    # ── المركبات ──
    "دراجة نارية": ("motorcycle", "subject"), "دراجة هوائية": ("bicycle", "subject"),
    "دراجة كهربائية": ("electric scooter", "subject"), "سيارة": ("car", "subject"),
    "شاحنة": ("truck", "subject"), "حافلة": ("bus", "subject"), "سكوتر": ("scooter", "subject"),
    "مركبة": ("vehicle", "subject"), "محرك": ("engine", "subject"), "محركات": ("engines", "subject"),
    "هيكل المحرك": ("engine block", "subject"),
    # ── الأثاث ──
    "كرسي معدني": ("metal chair", "subject"), "كرسي خشبي": ("wooden chair", "subject"),
    "كرسي": ("chair", "subject"), "طاولة": ("table", "subject"), "مكتب": ("desk", "subject"),
    "سرير": ("bed", "subject"), "خزانة": ("cabinet", "subject"), "رف": ("shelf", "subject"),
    "أرفف": ("shelves", "subject"), "أريكة": ("sofa", "subject"), "كنبة": ("sofa", "subject"),
    "مسند ظهر": ("backrest", "subject"), "قابل للطي": ("foldable", "feature"),
    "قابلة للطي": ("foldable", "feature"), "مسند": ("armrest", "subject"),
    "مقعد": ("seat", "subject"), "مقاعد": ("seats", "subject"), "طاولة عمل": ("workbench", "subject"),
    # ── المنتجات الصناعية ──
    "قالب": ("mold", "subject"), "قوالب": ("molds", "subject"), "عتاد": ("gear", "subject"),
    "عتاد صناعي": ("industrial gear", "subject"), "قطعة": ("part", "subject"),
    "قطع غيار": ("spare parts", "subject"), "آلة": ("machine", "subject"),
    "ماكينة": ("machine", "subject"), "معدات": ("equipment", "subject"),
    "أنبوب": ("tube", "subject"), "أنابيب": ("tubes", "subject"), "أنبوبية": ("tubular", "feature"),
    "صفيحة": ("sheet metal", "subject"), "لوحة": ("panel", "subject"), "لوحات": ("panels", "subject"),
    "سلم": ("ladder", "subject"), "سلالم": ("ladders", "subject"), "بوابة": ("gate", "subject"),
    "بوابات": ("gates", "subject"), "باب": ("door", "subject"), "أبواب": ("doors", "subject"),
    "درابزين": ("railing", "subject"), "درابزينات": ("railings", "subject"),
    "وعاء": ("container", "subject"), "خزان": ("tank", "subject"), "مخزن": ("storage tank", "subject"),
    "مشبك": ("clamp", "subject"), "مشابك": ("clamps", "subject"), "مسننات": ("gears", "subject"),
    "بكرة": ("pulley", "subject"), "مضخة": ("pump", "subject"), "مضخات": ("pumps", "subject"),
    "محرك كهربائي": ("electric motor", "subject"), "حوض": ("basin", "subject"),
    "مغسلة": ("sink", "subject"), "رفوف تخزين": ("storage racks", "subject"),
    "مقص": ("scissors", "subject"), "مطرقة": ("hammer", "subject"), "عدة": ("toolkit", "subject"),
    "أدوات": ("tools", "subject"), "جرار": ("trailer", "subject"), "عربة": ("cart", "subject"),
    "عربة يدوية": ("wheelbarrow", "subject"), "مظلة": ("canopy", "subject"),
    "سور": ("wall", "subject"), "جدار": ("wall", "subject"), "أعمدة": ("columns", "subject"),
    "عمود": ("column", "subject"), "مظلة شمسية": ("shade structure", "subject"),
    # ── الهندسة المدنية والمعمارية ──
    "مبنى": ("building", "subject"), "عمارة": ("building", "subject"), "بناية": ("building", "subject"),
    "واجهة": ("facade", "subject"), "ترميم": ("restoration", "action"),
    "ترميم مبنى": ("building restoration", "subject"), "ترميم المباني": ("building restoration", "subject"),
    "تقوية": ("reinforcement", "action"), "تقوية خرسانية": ("concrete strengthening", "subject"),
    "خرسانة مسلحة": ("reinforced concrete", "subject"), "خرسانة": ("concrete", "material"),
    "أسقف": ("slabs", "subject"), "سقف": ("slab", "subject"), "جمالون": ("beam", "subject"),
    "جسر": ("bridge", "subject"), "جسور": ("bridges", "subject"), "طريق": ("road", "subject"),
    "طرق": ("roads", "subject"), "ممر": ("corridor", "subject"), "ممرات": ("corridors", "subject"),
    "درج": ("staircase", "subject"), "درجات": ("staircases", "subject"),
    "ممرات المشاة": ("pedestrian walkways", "subject"), "سياج": ("fence", "subject"),
    "منصة": ("platform", "subject"), "رافعة": ("crane", "subject"), "ونش": ("crane", "subject"),
    "حفار": ("excavator", "subject"), "شاحنة نقل": ("dump truck", "subject"),
    "غرفة": ("room", "subject"), "مطبخ": ("kitchen", "subject"), "حمام": ("bathroom", "subject"),
    "مكتب عمل": ("home office", "subject"), "قاعة": ("hall", "subject"),
    "مبنى سكني": ("residential building", "subject"), "عمارة سكنية": ("residential building", "subject"),
    "فيلا": ("villa", "subject"), "منزل": ("house", "subject"), "بيت": ("house", "subject"),
    "محل تجاري": ("retail shop", "subject"), "مقهى": ("cafe", "subject"),
    "مستودع": ("warehouse", "subject"), "مصنع": ("factory", "subject"),
    # ── v25.22: كلمات شائعة كانت تسقط عربية فتتحوّل الصورة إلى كاميرا ──
    "نافذة": ("window", "subject"), "نوافذ": ("windows", "subject"),
    "شباك": ("window", "subject"), "شبابيك": ("windows", "subject"),
    "شباك ألمنيوم": ("aluminum window", "subject"),
    "نافذة ألمنيوم": ("aluminum window", "subject"),
    "دراجة": ("bicycle", "subject"), "دراجات": ("bicycles", "subject"),
    "هاتف": ("smartphone", "subject"), "هواتف": ("smartphones", "subject"),
    "حاسوب": ("computer", "subject"), "كمبيوتر": ("computer", "subject"),
    "حاسوب محمول": ("laptop", "subject"), "لابتوب": ("laptop", "subject"),
    "ملعقة": ("spoon", "subject"), "ملاعق": ("spoons", "subject"),
    "شوكة": ("fork", "subject"), "سكين": ("knife", "subject"),
    "طبق": ("plate", "subject"), "أطباق": ("plates", "subject"),
    "كوب": ("cup", "subject"), "أكواب": ("cups", "subject"),
    "إبريق": ("pitcher", "subject"), "قدر": ("cooking pot", "subject"),
    "ساعة": ("clock", "subject"), "ساعة يد": ("wristwatch", "subject"),
    "حذاء": ("shoes", "subject"), "أحذية": ("shoes", "subject"),
    "حقيبة": ("bag", "subject"), "حزام": ("belt", "subject"),
    "قلم": ("pen", "subject"), "أقلام": ("pens", "subject"),
    "كتاب": ("book", "subject"), "كتب": ("books", "subject"),
    "دفتر": ("notebook", "subject"), "ورقة": ("sheet of paper", "subject"),
    "مصباح": ("lamp", "subject"), "مصابيح": ("lamps", "subject"),
    "ثريا": ("chandelier", "subject"), "نجفة": ("chandelier", "subject"),
    "مفتاح": ("key", "subject"), "مفاتيح": ("keys", "subject"),
    "قفل": ("lock", "subject"), "أقفال": ("locks", "subject"),
    "خلاط": ("mixer", "subject"), "خلاط إسمنت": ("concrete mixer", "subject"),
    "خلاطة": ("concrete mixer", "subject"), "هزاز خرسانة": ("concrete vibrator", "subject"),
    "مولد": ("generator", "subject"), "مولد كهربائي": ("electric generator", "subject"),
    "ضاغط": ("air compressor", "subject"), "كمبريسور": ("air compressor", "subject"),
    "منشار": ("saw", "subject"), "مثقاب": ("drill", "subject"),
    "مفك": ("screwdriver", "subject"), "منجلة": ("bench vise", "subject"),
    "ميزان": ("scale", "subject"), "مقياس": ("measuring instrument", "subject"),
    "لوح شمسي": ("solar panel", "subject"), "ألواح شمسية": ("solar panels", "subject"),
    "سخان": ("water heater", "subject"), "سخان ماء": ("water heater", "subject"),
    "مكيف": ("air conditioner", "subject"), "مروحة سقفية": ("ceiling fan", "subject"),
    "ثلاجة": ("refrigerator", "subject"), "غسالة": ("washing machine", "subject"),
    "فرن": ("oven", "subject"), "طباخ": ("stove", "subject"),
    "تلفاز": ("television", "subject"), "تلفزيون": ("television", "subject"),
    "مدرسة": ("school", "subject"), "مدارس": ("schools", "subject"),
    "جامعة": ("university", "subject"), "مستشفى": ("hospital", "subject"),
    "عيادة": ("clinic", "subject"), "صيدلية": ("pharmacy", "subject"),
    "مسجد": ("mosque", "subject"), "مساجد": ("mosques", "subject"),
    "كنيسة": ("church", "subject"),
    "مقام": ("shrine", "subject"), "برج": ("tower", "subject"), "أبراج": ("towers", "subject"),
    "منارة": ("minaret", "subject"), "قبة": ("dome", "subject"), "قباب": ("domes", "subject"),
    "سد": ("dam", "subject"), "خزان ماء أرضي": ("ground water tank", "subject"),
    "ملعب": ("stadium", "subject"), "ساحة": ("plaza", "subject"),
    "حديقة": ("garden", "subject"), "مسبح": ("swimming pool", "subject"),
    "نفق": ("tunnel", "subject"), "محطة": ("station", "subject"),
    "مطار": ("airport", "subject"), "رصيف": ("sidewalk", "subject"),
    "طائرة": ("airplane", "subject"), "قارب": ("boat", "subject"),
    "قطار": ("train", "subject"), "كاميرا": ("camera", "subject"),
    "كاميرا احترافية": ("professional camera", "subject"),
    "سطح": ("roof", "subject"), "أرضية": ("floor", "subject"),
    "بلاط": ("tiles", "subject"), "سيراميك": ("ceramic tiles", "subject"),
    "رخام": ("marble", "subject"), "طوب": ("brick", "subject"),
    "إسمنت": ("cement", "material"), "أسمنت": ("cement", "material"),
    "حجر": ("stone", "material"), "حجري": ("stone", "material"),
    "خشب": ("wood", "material"), "خشبية مصنّعة": ("engineered wood", "material"),
    "بلوط": ("oak", "material"), "زان": ("beech", "material"),
    "صنوبر": ("pine", "material"), "أرز": ("cedar", "material"),
    "شرفة": ("balcony", "subject"), "شرفات": ("balconies", "subject"),
    "غروب": ("sunset", "action"), "شروق": ("sunrise", "action"),
    "سماء": ("sky", "subject"), "مطر": ("rain", "action"), "ثلج": ("snow", "material"),
    "رمل": ("sand", "material"), "قرميد": ("roof tiles", "material"),
    "زفت": ("asphalt", "material"), "بيتون": ("concrete", "material"),
    "حظيرة": ("shed", "subject"), "ورشة": ("workshop", "subject"),
    "مخبز": ("bakery", "subject"), "مقهى صغير": ("small cafe", "subject"),
    # ── الخامات ──
    "معدني": ("metallic", "material"), "معدنية": ("metallic", "material"),
    "حديد": ("iron", "material"), "حديدي": ("iron", "material"),
    "فولاذ": ("steel", "material"), "فولاذي": ("steel", "material"),
    "فولاذ مقاوم للصدأ": ("stainless steel", "material"),
    "ستانلس": ("stainless steel", "material"), "ستانلس ستيل": ("stainless steel", "material"),
    "ألمنيوم": ("aluminum", "material"), "نحاس": ("copper", "material"),
    "نحاسي": ("copper", "material"), "خشبي": ("wooden", "material"),
    "خشبية": ("wooden", "material"), "بلاستيك": ("plastic", "material"),
    "بلاستيكي": ("plastic", "material"), "زجاج": ("glass", "material"),
    "زجاجي": ("glass", "material"), "جبس": ("plaster", "material"),
    "مطاط": ("rubber", "material"), "مطاطي": ("rubber", "material"),
    "شبكي": ("mesh", "feature"), "شبكية": ("mesh", "feature"),
    "مصمت": ("solid", "feature"), "مفرغ": ("hollow", "feature"),
    "بيك": ("painted", "finish"), "مدهون": ("painted", "finish"),
    "مطلي": ("painted", "finish"), "مطلي بالدهان": ("powder-coated", "finish"),
    "مطلي بالدهن": ("powder-coated", "finish"), "مطفي": ("matte", "finish"),
    "مجلفن": ("galvanized", "finish"), "مصقول": ("polished", "finish"),
    "خرد": ("rough", "finish"), "منقوش": ("engraved", "finish"),
    # ── الألوان ──
    "أسود": ("black", "color"), "سوداء": ("black", "color"),
    "أبيض": ("white", "color"), "بيضاء": ("white", "color"),
    "أحمر": ("red", "color"), "حمراء": ("red", "color"),
    "أزرق": ("blue", "color"), "زرقاء": ("blue", "color"),
    "أخضر": ("green", "color"), "خضراء": ("green", "color"),
    "أصفر": ("yellow", "color"), "صفراء": ("yellow", "color"),
    "ذهبي": ("gold", "color"), "ذهبية": ("gold", "color"),
    "فضي": ("silver", "color"), "فضية": ("silver", "color"),
    "رمادي": ("gray", "color"), "رمادية": ("gray", "color"),
    "بني": ("brown", "color"), "بنية": ("brown", "color"),
    "برتقالي": ("orange", "color"), "برتقالية": ("orange", "color"),
    "بنفسجي": ("purple", "color"), "وردي": ("pink", "color"),
    "كحلي": ("navy blue", "color"), "بيج": ("beige", "color"),
    # ── الشكل والقياس ──
    "دائري": ("circular", "shape"), "دائرية": ("circular", "shape"),
    "مربع": ("square", "shape"), "مربعة": ("square", "shape"),
    "مستطيل": ("rectangular", "shape"), "مستطيلة": ("rectangular", "shape"),
    "مثلث": ("triangular", "shape"), "أسطواني": ("cylindrical", "shape"),
    "أسطوانية": ("cylindrical", "shape"), "كروي": ("spherical", "shape"),
    "مضلع": ("polygonal", "shape"), "مستدير": ("round", "shape"),
    "طويل": ("long", "shape"), "طويلة": ("long", "shape"),
    "قصير": ("short", "shape"), "قصيرة": ("short", "shape"),
    "عريض": ("wide", "shape"), "عريضة": ("wide", "shape"),
    "ضيّق": ("narrow", "shape"), "سميك": ("thick", "shape"),
    "سميكة": ("thick", "shape"), "رفيع": ("thin", "shape"),
    "كبير": ("large", "size"), "صغير": ("small", "size"),
    "ضخم": ("massive", "size"), "خفيف": ("lightweight", "feature"),
    "متوسط": ("medium", "size"), "رفيعة": ("thin", "shape"),
    # ── الأسلوب ──
    "عصري": ("modern", "style"), "عصرية": ("modern", "style"),
    "كلاسيكي": ("classic", "style"), "كلاسيكية": ("classic", "style"),
    "حديث": ("modern", "style"), "حديثة": ("modern", "style"),
    "أنيق": ("elegant", "style"), "أنيقة": ("elegant", "style"),
    "بسيط": ("minimalist", "style"), "بسيطة": ("minimalist", "style"),
    "معقد": ("complex", "style"), "صناعي": ("industrial", "style"),
    "صناعية": ("industrial", "style"), "تقني": ("technical", "style"),
    "مبتكر": ("innovative", "style"), "مبتكرة": ("innovative", "style"),
    "عملي": ("practical", "style"), "خام": ("raw", "style"),
    # ── المنظور ──
    "منظور ثلاثي الأبعاد": ("three-quarter 3D perspective", "view"),
    "منظور ثلاثي الابعاد": ("three-quarter 3D perspective", "view"),
    "ثلاثي الأبعاد": ("3D", "view"), "ثلاثية الأبعاد": ("3D", "view"),
    "منظور أمامي": ("front elevation view", "view"), "منظور جانبي": ("side elevation view", "view"),
    "منظور علوي": ("top-down view", "view"), "منظور": ("perspective", "view"),
    "زاوية": ("angle", "view"), "زوايا": ("angles", "view"),
    "إظهار": ("showing", "action"), "عرض": ("display", "action"),
    "معاينة": ("preview", "action"), "واقعي": ("photorealistic", "style"),
    "واقعية": ("photorealistic", "style"), "تصوير": ("photography", "style"),
    # ── الإضاءة والخلفية ──
    "إضاءة استوديو": ("studio lighting", "lighting"),
    "إضاءة طبيعية": ("natural lighting", "lighting"),
    "إضاءة": ("lighting", "lighting"), "ظل": ("shadow", "lighting"),
    "ظلال": ("shadows", "lighting"), "خلفية بيضاء": ("clean white background", "background"),
    "خلفية سوداء": ("solid black background", "background"),
    "خلفية": ("background", "background"), "شفاف": ("transparent background", "background"),
    "معزول": ("isolated on background", "background"),
    # ── الوظائف ──
    "قابل للتعديل": ("adjustable", "feature"), "قابلة للتعديل": ("adjustable", "feature"),
    "قابل للتحريك": ("movable", "feature"), "قابلة للتحريك": ("movable", "feature"),
    "دوار": ("rotating", "feature"), "دوارة": ("rotating", "feature"),
    "قابل للتكديس": ("stackable", "feature"), "مقاوم للصدأ": ("rust-resistant", "feature"),
    "مقاوم للماء": ("waterproof", "feature"), "مقاوم للحرارة": ("heat-resistant", "feature"),
    "متين": ("durable", "feature"), "متينة": ("durable", "feature"),
    "ثابت": ("stable", "feature"), "مستقر": ("stable", "feature"),
    "أرجل": ("legs", "subject"), "قاعدة": ("base", "subject"),
    "مقبض": ("handle", "subject"), "مقابض": ("handles", "subject"),
    "مفصلات": ("hinges", "subject"), "قفل": ("lock", "subject"),
    "ثقوب": ("holes", "subject"), "ثقب": ("hole", "subject"),
    "فتحات": ("openings", "subject"), "مفصلي": ("hinged", "feature"),
    # ── كلمات الطلب (تُحذف) ──
    "اريد": "", "أريد": "", "أرغب": "", "اصنع": "", "أصنع": "", "صمم": "", "صمّم": "",
    "صممة": "", "اعمل": "", "أعمل": "", "أنشئ": "", "ابغى": "", "أبغى": "",
    "ممكن": "", "لو": "", "سمحت": "", "رجاء": "", "بدي": "", "بودي": "",
    "صورة": "", "صور": "", "صورة تصميم": "", "تصميم": "", "رسم": "", "رسمة": "",
    "مثال": "", "مثل": "", "لي": "", "لـ": "",
    # ── إضافات: مخطط/هندسي/زمن/حجم (شائعة جداً) ──
    "مخطط": ("technical drawing", "subject"), "مخططات": ("technical drawings", "subject"),
    "هندسي": ("engineering", "style"), "هندسية": ("engineering", "style"),
    "هندسي تقني": ("engineering technical", "style"),
    "قديم": ("old", "feature"), "قديمة": ("old", "feature"),
    "جديد": ("new", "feature"), "جديدة": ("new", "feature"),
    "لون": ("colour", "feature"), "ألوان": ("colours", "feature"),
    "مقاس": ("dimensions", "feature"), "مقاسات": ("dimensions", "feature"),
    "زجاجية": ("glass", "material"), "خشبية": ("wooden", "material"),
    "معدنية": ("metallic", "material"), "بلاستيكية": ("plastic", "material"),
    "دهان": ("paint", "finish"), "طلاء": ("paint coating", "finish"),
    "مطلي": ("painted", "finish"), "معالج": ("treated", "finish"),
    "مقاوم": ("resistant", "feature"), "مقاومة": ("resistant", "feature"),
    "سميكة": ("thick", "shape"), "عريضة": ("wide", "shape"),
    "مستقيمة": ("straight", "shape"), "مائل": ("slanted", "shape"),
    "قوس": ("arch", "subject"), "قوسين": ("arches", "subject"),
    "سقف خرساني": ("concrete slab", "subject"),
    "واجهة زجاجية": ("glass facade", "subject"),
    "حديد التسليح": ("reinforcing steel rebar", "subject"),
    "كمرات": ("beams", "subject"), "كمر": ("beam", "subject"),
    "بلاطات": ("slabs", "subject"), "بلاطة": ("slab", "subject"),
    "زجاج مقسى": ("tempered glass", "material"),
    "صنفرة": ("sandblasted", "finish"), "مزخرف": ("decorative", "style"),
    "حماية": ("protective", "finish"), "عازل": ("insulated", "feature"),
    "حراري": ("thermal", "feature"), "مائي": ("waterproof", "feature"),
    "كهربائي": ("electrical", "feature"), "ميكانيكي": ("mechanical", "feature"),
    "شاسيه": ("chassis", "subject"), "هيكل معدني": ("steel frame", "subject"),
    "لوح صاج": ("steel sheet", "subject"), "ماسورة": ("pipe", "subject"),
    "وصلة": ("joint", "subject"), "وصلات": ("joints", "subject"),
    "برغي": ("bolt", "subject"), "براغي": ("bolts", "subject"),
    "مسمار": ("nail", "subject"), " welding": ("welded joint", "subject"),
    "لحام": ("weld seam", "subject"), "ألواح": ("panels", "subject"),
    "حامل": ("bracket", "subject"), "حوامل": ("brackets", "subject"),
}

# ★ v25.20: مصطلحات الميكانيك وقطع الغيار والاختراع والغذاء والصابون والإنشاء
#   (تُضاف دون استبدال أي مدخل موجود أصلاً)
_V25_20_SLOTS: Dict[str, Tuple[str, str]] = {
    # ── ميكانيك وقطع غيار ──
    "ترس مستقيم": ("spur gear", "subject"), "ترس حلزوني": ("helical gear", "subject"),
    "ترس دودي": ("worm gear", "subject"), "ترس مخروطي": ("bevel gear", "subject"),
    "تروس": ("gears", "subject"), "ترس": ("gear", "subject"), "سنون": ("teeth", "feature"),
    "اسنان": ("teeth", "feature"), "سن": ("tooth", "feature"), "علبة التروس": ("gearbox", "subject"),
    "علبة السرعة": ("gearbox", "subject"), "سلسلة": ("chain", "subject"),
    "عجلة مسننة": ("sprocket", "subject"), "بكرة": ("pulley", "subject"), "بكرات": ("pulleys", "subject"),
    "حزام": ("belt", "subject"), "محمل": ("ball bearing", "subject"), "محامل": ("bearings", "subject"),
    "رولمان": ("roller bearing", "subject"), "عمود مرفقي": ("crankshaft", "subject"),
    "عمود الكامات": ("camshaft", "subject"), "عمود": ("shaft", "subject"),
    "مكبس": ("piston", "subject"), "مكابس": ("pistons", "subject"), "اسطوانة": ("cylinder", "subject"),
    "صمام": ("valve", "subject"), "نابض": ("coil spring", "subject"), "زنبرك": ("coil spring", "subject"),
    "فلنشة": ("flange", "subject"), "فلنجة": ("flange", "subject"), "جلبة": ("bushing", "subject"),
    "حشية": ("gasket", "subject"), "وسادة": ("gasket", "subject"), "مضخة": ("pump", "subject"),
    "ضاغط": ("compressor", "subject"), "مروحة": ("fan", "subject"), "ريشة": ("impeller blade", "subject"),
    "مبادل حراري": ("heat exchanger", "subject"), "قابض": ("clutch", "subject"),
    "قرص فرامل": ("brake disc", "subject"), "مكبح": ("brake", "subject"), "مثقاب": ("drill", "subject"),
    "مخرطة": ("lathe", "subject"), "فريزة": ("milling cutter", "subject"),
    "طابعة ثلاثية الابعاد": ("3D printer", "subject"), "ثقب مركزي": ("central bore", "feature"),
    "ثقب": ("hole", "feature"), "مجرى مفتاح": ("keyway", "feature"), "ملولب": ("threaded", "feature"),
    "صامولة": ("nut", "subject"), "مسطرة": ("ruler", "subject"), "فولاذ": ("steel", "material"),
    "الومنيوم": ("aluminum", "material"), "نحاس اصفر": ("brass", "material"), "نحاس": ("copper", "material"),
    "حديد": ("iron", "material"), "مطاط": ("rubber", "material"), "بلاستيك": ("plastic", "material"),
    "قطعة غيار": ("spare part", "subject"), "قطع غيار": ("spare parts", "subject"),
    "قطعة": ("part", "subject"), "ورشة": ("workshop", "subject"), "مصنع": ("factory", "subject"),
    # ── اختراع وأجهزة ──
    "مجفف شمسي": ("solar dryer", "subject"), "صواني": ("trays", "subject"), "صينية": ("tray", "subject"),
    "غطاء شفاف": ("transparent cover", "feature"), "غطاء": ("cover", "subject"), "ذراع": ("lever arm", "subject"),
    "وعاء": ("container", "subject"), "جهاز": ("device", "subject"), "آلة": ("machine", "subject"),
    "ماكينة": ("machine", "subject"), "عصر الزيتون": ("olive press", "subject"), "فرز": ("sorting", "feature"),
    "بذور": ("seeds", "subject"), "مستشعر": ("sensor", "subject"), "حساس": ("sensor", "subject"),
    "لوحة تحكم": ("control panel", "subject"), "طابعة": ("printer", "subject"),
    # ── غذاء وصابون ──
    "معجون التمر": ("date paste", "subject"), "تمور": ("dates", "subject"), "تمر": ("dates", "subject"),
    "عبوة زجاجية": ("glass jar", "subject"), "عبوة": ("package", "subject"), "علبة": ("box", "subject"),
    "زيت الزيتون": ("olive oil", "subject"), "زيتون": ("olives", "subject"), "صابون يدوي": ("handmade soap", "subject"),
    "صابون": ("soap", "subject"), "اكليل الجبل": ("rosemary", "subject"), "عسل": ("honey", "subject"),
    "كسكس": ("couscous", "subject"), "توابل": ("spices", "subject"), "لافندر": ("lavender", "subject"),
    "شمع": ("wax candle", "subject"), "عطر": ("perfume", "subject"), "كريم": ("cream", "subject"),
    "خبز": ("bread", "subject"), "حلويات": ("sweets", "subject"), "جبن": ("cheese", "subject"),
    # ── إنشاء ──
    "خرسانة مسلحة": ("reinforced concrete", "material"), "عمود خرساني": ("concrete column", "subject"),
    "قضبان رئيسية": ("main rebars", "feature"), "قضبان": ("rebars", "feature"), "كانات": ("stirrups", "feature"),
    "مقطع": ("cross-section", "feature"), "اساس": ("foundation", "subject"), "قاعدة": ("footing", "subject"),
}
for _k, _v in _V25_20_SLOTS.items():
    AR_SLOTS.setdefault(_k, _v)

# أفعال الطلب التي تُحذف من بداية/نهاية النص
REQUEST_VERBS = [
    "اريد", "أريد", "أرغب", "أبغى", "ابغي", "بدي", "بودي", "ممكن", "رجاء", "سمحت",
    "لو سمحت", "اصنع", "أصنع", "اعمل", "أعمل", "صمم", "صمّم", "أنشئ", "انشئ",
    "ارسم", "أرسم", "اعطيني", "اعطني", "ابحث", "ابحثلي", "ساعدني",
]


def _has_arabic(text: str) -> bool:
    return bool(re.search(r'[\u0600-\u06FF]', text))


def _strip_arabic(text: str) -> Tuple[str, List[str]]:
    """★ v25.22 — يحذف أي كلمة عربية من البرومت ويعيد (النص النظيف، الكلمات المحذوفة).

    السبب: محركات FLUX/Pollinations لا تقرأ العربية. بقاء كلمة عربية واحدة كان يجعل
    النموذج يتجاهل الموضوع ويتبع وصفة الكاميرا («Shot on Leica Q3…») فيرسم كاميرا.
    """
    removed: List[str] = []
    out: List[str] = []
    for tok in str(text or "").split():
        if _has_arabic(tok):
            core = tok.strip(".,،؛;:!?؟()[]{}\"'«»")
            if core and core not in removed:
                removed.append(core)
            continue
        out.append(tok)
    clean = " ".join(out)
    clean = re.sub(r"\s*,\s*(?:,\s*)+", ", ", clean)      # فواصل متكرّرة بعد الحذف
    clean = re.sub(r"^[\s,]+|[\s,]+$", "", clean)
    clean = re.sub(r"\s{2,}", " ", clean)
    return clean.strip(), removed


# ── تطبيع الكتابة العربية (يسرّع المطابقة كثيراً) ──────────────────────────
_AR_NORM_MAP = {
    "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا",
    "ى": "ي", "ئ": "ي", "ؤ": "و", "ة": "ه", "ء": "",
    "ـ": "",
}
_AR_PREFIXES = ("وال", "بال", "كال", "فال", "لل", "ال", "و", "ب", "ل", "ك", "ف")


def _norm_ar(word: str) -> str:
    """يوحّد الهمزات والتاء المربوطة والتطويل ليطابق القاموس."""
    w = (word or "").strip()
    for k, v in _AR_NORM_MAP.items():
        w = w.replace(k, v)
    return w.strip()


def _build_norm_index() -> Dict[str, Tuple[str, str]]:
    """قاموس مُطبَّع (نفس القاموس لكن بمفاتيح مُطبَّعة) — يبنيه مرة واحدة.

    ملاحظة: بعض المدخلات قيمتها "" (كلمات تُحذف مثل «اريد») ⇒ نحوّلها
    إلى ("", "drop") حتى يبقى كل القيم أزواجاً (نص، فتحة) بلا أخطاء.
    """
    idx: Dict[str, Tuple[str, str]] = {}
    for k, v in AR_SLOTS.items():
        if isinstance(v, str):
            v = ("", "drop") if not v.strip() else (v, "subject")
        nk = _norm_ar(k)
        if nk and nk not in idx:
            idx[nk] = v
    return idx


_NORM_SLOTS: Dict[str, Tuple[str, str]] = _build_norm_index()
_NORM_MULTI: List[Tuple[str, Tuple[str, str]]] = sorted(
    [(k, v) for k, v in _NORM_SLOTS.items()
     if " " in k and isinstance(v, tuple) and len(v) == 2],
    key=lambda kv: -len(kv[0]))


def _lookup(word: str) -> Optional[Tuple[str, str]]:
    """بحث ذكي: تطبيع ⇒ ثم صيغ المؤنّث ⇒ ثم تجريد السوابق (و/ب/ال…)."""
    w = _norm_ar(word)
    if not w:
        return None
    cands = [w]
    if w.endswith("ه") and len(w) >= 5:
        cands.append(w[:-1])
    if w.endswith("يه") and len(w) >= 5:
        cands.append(w[:-1] + "ي")
    for c in cands:
        hit = _NORM_SLOTS.get(c)
        if hit:
            return hit
    for c in cands:
        for p in _AR_PREFIXES:
            if c.startswith(p) and len(c) - len(p) >= 3:
                hit = _NORM_SLOTS.get(c[len(p):])
                if hit:
                    return hit
    return None



# ══════════════════════════════════════════════════════════════════════════════
# 2) جداول الوصف الاحترافي (أساس «الجودة العالمية»)
# ══════════════════════════════════════════════════════════════════════════════

# ── الكاميرا والعدسة: أقوى رافعة للواقعية ──
CAMERA_RECIPES: Dict[str, List[str]] = {
    "product": [
        "Shot on Hasselblad X2D, 80mm lens, f/4, focus stacked product photography",
        "Shot on Phase One IQ4 150MP, 80mm lens, f/8, commercial studio capture",
        "Shot on Canon EOS R5, 100mm macro lens, f/8, tack-sharp detail",
        "three-quarter hero angle at eye level, 85mm product lens, f/5.6",
    ],
    "architecture": [
        "Shot on Sony A7R V, 24mm tilt-shift lens, corrected verticals, f/11",
        "architectural visualization render, 24mm lens, one-point perspective, f/11 deep focus",
        "Shot on Nikon Z8, 16mm wide angle, f/9, natural daylight",
        "photorealistic architectural render, corrected verticals, 28mm, f/10",
    ],
    "blueprint": [
        "orthographic technical drawing, 2D CAD line art, precise line weights, strict parallel projection",
        "flat elevation blueprint, uniform stroke weight, white technical drawing sheet",
        "isometric technical illustration, clean line art, engineering diagram conventions",
    ],
    "marketing": [
        "Shot on Canon EOS R5, 35mm lens, f/2, cinematic depth of field",
        "Shot on Fujifilm X-T5, 35mm f/1.4, Kodak Portra 400, editorial commercial look",
        "hero advertising shot, 50mm lens, f/4, premium product campaign",
    ],
    "infrastructure": [
        "wide establishing shot, 16mm lens, deep focus, documentary engineering photography",
        "Shot on Canon EOS R3, 24mm, f/8, overcast daylight, civil works documentation",
        "aerial three-quarter view, 35mm, f/11, high clarity site overview",
    ],
    "interior": [
        "Shot on Canon EOS R5, 16mm wide angle, f/8, interior architecture photography",
        "interior visualization, 24mm, f/7.1, balanced ambient and practical lighting",
    ],
    "auto": [
        "Shot on Sony A7R V, 35mm lens, f/5.6, natural daylight",
        "Shot on Leica Q3, 28mm, f/1.7, soft daylight, refined micro-contrast",
    ],
}

# ── الإضاءة: مع الاتجاه والجودة والحرارة ──
LIGHTING_RECIPES: Dict[str, List[str]] = {
    "product": [
        "large softbox key light from the upper-left at 45 degrees, white bounce fill, clean rim separation, neutral 5600K",
        "three-point studio lighting: key 45 degrees, fill at 30 percent, backlight edge, 5200K",
        "soft wrap-around studio lighting with graduated background, 5500K, controlled specular highlights",
    ],
    "architecture": [
        "soft overcast daylight, even diffuse shadows, cool 7000K sky fill, no harsh contrast",
        "late afternoon sunlight raking across the facade, warm 3200K, long soft shadows",
        "interior daylight through large openings, mixed 4500K ambient, soft directional falloff",
    ],
    "blueprint": [
        "flat even illumination, shadowless lighting, uniform line clarity, white drafting background",
    ],
    "marketing": [
        "dramatic rim lighting with dark falloff background, controlled volumetric haze, high contrast",
        "golden hour backlight from behind the subject, warm 3000K edge glow, soft frontal fill",
        "polished commercial lighting, bright key, subtle gradient backdrop, 5600K",
    ],
    "infrastructure": [
        "clear mid-morning daylight, soft shadows, high visibility across the full site, 6000K",
        "overcast daylight documentation, even illumination, true material colours",
    ],
    "interior": [
        "balanced interior lighting, warm practical lamps, soft daylight spill, 4000K",
    ],
    "auto": [
        "soft natural key light from the left at 45 degrees, gentle fill, subtle rim, 5500K",
        "large diffused daylight source, even exposure, soft contact shadows, 5600K",
    ],
}

# ── خامات ومفاصل دقيقة (مهمة جداً في المنتجات الصناعية والبناء) ──
MATERIAL_DETAILS: Dict[str, List[str]] = {
    "metal": ["matte powder-coated steel with fine orange-peel texture, subtle weld seams and countersunk fasteners",
              "brushed stainless steel with anisotropic reflections and fine micro-scratches",
              "weathered galvanized steel with visible zinc spangle and light oxidation"],
    "concrete": ["polished concrete with subtle aggregate texture and faint formwork lines",
                 "exposed board-formed concrete with visible timber grain and tie-hole marks"],
    "wood": ["oak grain with visible open pores, soft edge wear and a satin oil finish"],
    "plastic": ["injection-moulded plastic with a fine textured grain and clean parting lines"],
    "glass": ["clear laminated glass with subtle green edge tint and controlled reflections"],
    "rubber": ["matte rubber with a fine ribbed surface and soft rounded edges"],
    "default": ["physically based materials with true-scale micro texture, clean machined edges and honest surface wear"],
}

# ── ألوان Hex مربوطة بالجسم ──
COLOR_HEX: Dict[str, str] = {
    "black": "#1A1A1A", "white": "#F2F2EF", "gray": "#8A9099",
    "steel": "#C0C4C8", "stainless steel": "#C3C8CC", "iron": "#4A4A4A",
    "aluminum": "#D6D9DB", "copper": "#B87333", "red": "#B3261E",
    "blue": "#1E3A8A", "navy blue": "#12224A", "green": "#2E5A3C",
    "yellow": "#E0A800", "gold": "#C9A227", "silver": "#C8CCD0",
    "brown": "#6B4A2F", "orange": "#E2703A", "purple": "#5B3E90",
    "pink": "#D98BA0", "beige": "#D9C7A7", "concrete": "#B7B2A8",
    "wooden": "#8B5E3C", "glass": "#D6E4EA", "plastic": "#DCDCDC",
}

# ── اسم الخامة (نُحوّل الصفة إلى اسم عند تركيب «made of») ──
MATERIAL_NOUN: Dict[str, str] = {
    "metallic": "metal", "iron": "iron", "steel": "steel",
    "stainless steel": "stainless steel", "aluminum": "aluminium", "copper": "copper",
    "wooden": "wood", "plastic": "plastic", "glass": "glass", "plaster": "plaster",
    "rubber": "rubber", "concrete": "concrete", "galvanized": "galvanized steel",
    "sandblasted": "sandblasted steel", "polished": "polished metal",
    "matte": "matte-finish metal", "painted": "painted metal",
    "powder-coated": "powder-coated steel", "raw": "raw metal",
}

# ── الفعل/الحالة حسب نوع الصورة (أدقّ من جملة عامة لكل الأنواع) ──
ACTION_BY_MODE: Dict[str, str] = {
    "product": "presented as a single complete unit, ready for use",
    "architecture": "seen fully built in its real setting",
    "blueprint": "drawn as a clean 2D engineering sheet",
    "infrastructure": "documented in its real site context",
    "marketing": "presented as a premium hero product",
    "interior": "shown as a furnished, lived-in space",
    "auto": "presented as a single complete unit",
}

# ── قاموس إنجليزي (لتشغيل نفس تحليل الفتحات على المدخلات الإنجليزية) ──
EN_PHRASES: List[Tuple[str, str, str]] = [
    ("technical drawing", "technical drawing", "subject"),
    ("isometric", "isometric", "style"),
    ("blueprint", "blueprint", "subject"),
    ("photorealistic", "photorealistic", "style"),
    ("3d render", "3D render", "style"),
    ("reinforced concrete", "reinforced concrete", "material"),
    ("stainless steel", "stainless steel", "material"),
    ("rebar", "reinforcing steel rebar", "subject"),
    ("building", "building", "subject"),
    ("facade", "facade", "subject"),
    ("bridge", "bridge", "subject"),
    ("road", "road", "subject"),
    ("factory", "factory", "subject"),
    ("warehouse", "warehouse", "subject"),
    ("restaurant", "restaurant", "subject"),
    ("office", "office", "subject"),
    ("interior", "interior", "subject"),
    ("industrial", "industrial", "style"),
    ("modern", "modern", "style"),
    ("classic", "classic", "style"),
    ("minimalist", "minimalist", "style"),
    ("concrete", "concrete", "material"),
    ("steel", "steel", "material"),
    ("wooden", "wooden", "material"),
    ("glass", "glass", "material"),
    ("metal", "metal", "material"),
    ("plastic", "plastic", "material"),
    ("brick", "brick", "material"),
    ("old", "old", "feature"),
    ("new", "new", "feature"),
    ("white", "white", "color"),
    ("black", "black", "color"),
    ("blue", "blue", "color"),
    ("green", "green", "color"),
    ("red", "red", "color"),
    ("gray", "gray", "color"),
    ("grey", "gray", "color"),
]


def _apply_en_phrases(text: str) -> Tuple[str, Dict[str, List[str]]]:
    """يستبدل الكلمات الإنجليزية بصيغتها القياسية ويجمع الفتحات."""
    slots: Dict[str, List[str]] = {}
    out = text
    for phrase, canon, slot in sorted(EN_PHRASES, key=lambda x: -len(x[0])):
        pat = re.compile(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", re.IGNORECASE)
        if pat.search(out):
            out = pat.sub(canon, out)
            slots.setdefault(slot, [])
            if canon not in slots[slot]:
                slots[slot].append(canon)
    return out, slots


# ── تكوين وإخراج ──
COMPOSITION_BLOCK = ("centered composition with generous negative space, rule of thirds, "
                     "subject occupying 70 percent of the frame, camera height at 35 cm")
QUALITY_BLOCK = ("photorealistic, physically based materials, sharp focus throughout, "
                 "high micro-detail, accurate proportions, subtle 35mm film grain")

# ── صياغة إيجابية بدل «بدون / لا» (للمحرّكات بلا Negative Prompt) ──
POSITIVE_REWRITES: List[Tuple[str, str]] = [
    (r"(?<![\w])بدون\s+(?:أي\s+)?نص(?![ً-ٰ])", "clean unmarked surfaces, lettering-free"),
    (r"(?<![\w])بدون\s+(?:أي\s+)?شخص(?![ً-ٰ])", "a vacant scene, empty of people"),
    (r"(?<![\w])بدون\s+(?:أي\s+)?ضباب(?![ً-ٰ])", "sharp focus throughout, crisp detail"),
    (r"(?<![\w])بدون\s+(?:أي\s+)?ظل(?![ً-ٰ])", "even shadowless lighting"),
    (r"(?<![\w])لا\s+يوجد\s+شخص", "a vacant scene, empty of people"),
    (r"(?<![\w])بدون\s+علامات?\s+مائية", "clean unmarked surfaces"),
    (r"(?<![\w])خلفي[ةه]\s+سوداء", "solid black background"),
    (r"(?<![\w])بدون\s+خلفية", "isolated on a clean plain backdrop"),
]

# ── Negative Prompt (يُستخدم فقط للمحركات التي تدعمه) ──
UNIVERSAL_NEGATIVE = ("blurry, lowres, low quality, watermark, signature, text artifacts, "
                      "jpeg artifacts, deformed geometry, warped straight lines, extra limbs, "
                      "oversaturated, cartoon oversimplification")

# ── أنماط الصور (محدّثة) ──
STYLE_PRESETS: Dict[str, str] = {
    "بدون تنسيق": "",
    "📐 مخطط هندسي تقني": "technical engineering blueprint, precise line drawing, white drafting sheet, industrial design schematic, dimensions and annotations visible, CAD style",
    "🏭 تصميم صناعي واقعي": "photorealistic industrial product design, studio lighting, high detail, manufacturing prototype, 8k render",
    "🎨 عرض تسويقي": "professional marketing product photo, dramatic lighting, premium advertising shot, clean background",
    "🧊 زجاجي/سايبر": "cyber glassmorphism render, dark obsidian background, gold accents, futuristic industrial concept, neon glow",
    "🏗️ تصوير معماري واقعي": "photorealistic architectural photography, natural daylight, high dynamic range, professional real estate quality",
    "📐 رسم إيزومتري": "isometric technical illustration, clean vector-like line art, engineering diagram conventions, uniform stroke weight",
    "📊 فني ثلاثي الأبعاد": "3D product render, octane-style path tracing, studio HDRI, soft shadows, physically accurate",
    "🌿 ترميمSustainable": "sustainable renovation concept, reclaimed materials, biophilic design, daylight harvesting, contemporary architecture",
}

# ── أنواع الصور (مجال المشروع) ──
IMAGE_MODES: Dict[str, str] = {
    "auto": "تلقائي (يكتشف بنفسه)",
    "product": "منتج صناعي / قطعة",
    "architecture": "تصوير معماري / ترميم مبنى",
    "blueprint": "مخطط هندسي تقني",
    "infrastructure": "بنية تحتية (جسر/طريق)",
    "marketing": "صورة تسويقية / إعلان",
    "interior": "تصميم داخلي",
}

MODE_KEYWORDS: Dict[str, List[str]] = {
    "blueprint": ["مخطط", "رسم هندسي", "مخطط هندسي", "technical drawing", "blueprint", "رسم فني"],
    "architecture": ["مبنى", "عمارة", "بناية", "ترميم", "واجهة", "فيلا", "منزل", "بيت", "محل", "مقهى",
                     "مستودع", "مصنع", "building", "facade", "renovation"],
    "infrastructure": ["جسر", "طريق", "ممر", "منصة", "رافعة", "سور", "سياج", "bridge", "road", "viaduct"],
    "marketing": ["إعلان", "تسويقي", "عروض", "عرض تسويقي", "بنر", "ملصق", "poster", "marketing", "advertising"],
    "interior": ["غرفة", "مطبخ", "حمام", "صالون", "interior", "living room", "kitchen"],
    "product": ["كرسي", "طاولة", "قالب", "قطعة", "معدات", "آلة", "مضخة", "مخزن", "خزان", "خزانة",
                "رف", "باب", "بوابة", "سلم", "درابزين", "أنبوب", "صفيحة", "عربة", "أدوات",
                "chair", "table", "machine", "pump", "tank", "cabinet", "shelf", "door", "gate"],
}


# ══════════════════════════════════════════════════════════════════════════════
# 3) تحليل النص العربي → فتحات
# ══════════════════════════════════════════════════════════════════════════════

def normalize_text(text: str) -> str:
    """تنظيف: حذف أفعال الطلب، توحيد المسافات، إزالة علامات الترقيم المزعجة."""
    t = (text or "").strip()
    t = re.sub(r"[\u200f\u200e]", " ", t)
    t = re.sub(r"\s+", " ", t)
    for v in REQUEST_VERBS:
        t = re.sub(r"(?:^|\s)" + re.escape(v) + r"(?:\s+|$)", " ", t)
    t = re.sub(r"\s+", " ", t).strip(" .,،؛;:-–—")
    return t


def _extract_with_seq(text: str) -> Tuple[str, Dict[str, List[str]], List[Tuple[str, str]]]:
    """يترجم النص العربي إلى إنجليزي **مع الحفاظ على ترتيب الجملة**
    ويجمع الفتحات المكتشفة.

    ملاحظة: لا نستبدل الكلمات داخل الجملة الأصلية (كنا نكسر RTL⇒LTR)،
    بل نبني جملة إنجليزية مرتّبة من قطع منفصلة.
    """
    slots: Dict[str, List[str]] = {}
    dims: List[str] = []

    # measurements: «قطر 40 مم» / «طول 120 سم»
    dim_pattern = re.compile(
        r"(?:قطر|طول|عرض|ارتفاع|سمك|عمق|سماكة)\s*([\d.]+)\s*(سم|مم|م|ملم|inch|in)", re.IGNORECASE)
    for m in dim_pattern.finditer(text):
        val, unit = m.group(1), m.group(2)
        unit_en = {"سم": "cm", "مم": "mm", "ملم": "mm", "م": "m", "inch": "inch", "in": "inch"}.get(unit, "cm")
        dims.append(f"{val} {unit_en}")
        slots.setdefault("dimensions", []).append(f"{val} {unit_en}")

    # ── 0) نص العمل مُطبَّع (همزات/تاء مربوطة) ليطابق القاموس تماماً ──
    work = _norm_ar(text)

    # ── 0.1) إن كان النص إنجليزياً ⇒ نفس تحليل الفتحات بقاموس EN ──
    if not _has_arabic(text):
        work, en_slots = _apply_en_phrases(work)
        for _k, _v in en_slots.items():
            slots.setdefault(_k, [])
            for _item in _v:
                if _item not in slots[_k]:
                    slots[_k].append(_item)

    # ── 1) استبدال العبارات المتعدّدة الكلمات أولاً (مثل «كرسي معدني»)
    #    بمُعرّف مؤقّت حتى لا تُكسر الجملة ولا يتسرّب المعرّف للنص.
    phrase_map: Dict[str, Tuple[str, str]] = {}
    for idx, (phrase, val) in enumerate(_NORM_MULTI):
        en, slot = val
        pat = re.compile(r"(?<!\w)(?:[وفب])?" + re.escape(phrase) + r"(?!\w)")
        if pat.search(work):
            token = f"ZZPHR{idx}ZZ"
            phrase_map[token] = (en, slot)
            work = pat.sub(token, work)

    words = work.split()

    # punctuation / connectors that must be dropped from the english line
    drop_words = {"و", "او", "ثم", "في", "من", "على", "الى", "الي", "مع",
                  "بلا", "بدون", "ب", "ل", "ك", "ف", "عند", "حول"}

    eng_tokens: List[str] = []
    seq: List[Tuple[str, str]] = []
    for w in words:
        clean = w.strip(".,،؛;!?؟:()[]{}\"'«»")
        if not clean:
            continue
        # ── مُعرّف عبارة (كرسي معدني ⇒ metal chair) ──
        if clean in phrase_map:
            en, slot = phrase_map[clean]
            if en:
                eng_tokens.append(en)
                seq.append((slot, en))
                slots.setdefault(slot, [])
                if en not in slots[slot]:
                    slots[slot].append(en)
            continue
        if clean in drop_words:
            continue
        hit = _lookup(clean)
        if hit is not None:
            en, slot = hit
            if en:
                eng_tokens.append(en)
                seq.append((slot, en))
                slots.setdefault(slot, [])
                if en not in slots[slot]:
                    slots[slot].append(en)
            continue
        # كلمة غير معروفة ⇒ نُبقيها كما هي (قد تكون اسماً خاصاً)
        eng_tokens.append(clean)
        if _has_arabic(clean):
            # ★ v25.22 — نُسجّلها لأن محرك الصور لا يقرأ العربية (كانت سبب «صورة كاميرا»)
            unk = slots.setdefault("__unknown__", [])
            if clean not in unk:
                unk.append(clean)

    english = " ".join(eng_tokens).strip()
    english = re.sub(r"\s{2,}", " ", english)
    if dims:
        english = english + " " + ", ".join(dims)
    return english, slots, seq

def translate_and_extract(text: str) -> Tuple[str, Dict[str, List[str]]]:
    """واجهة متوافقة مع الإصدار السابق (نص + فتحات)."""
    eng, slots, _seq = _extract_with_seq(text)
    return eng, slots


def detect_mode(text: str, slots: Dict[str, List[str]]) -> str:
    """يكتشف نوع الصورة بالكلمات المفتاحية."""
    low = (text or "").lower()
    best, best_hits = "auto", 0
    for mode, keys in MODE_KEYWORDS.items():
        hits = sum(1 for k in keys if k.lower() in low)
        if hits > best_hits:
            best, best_hits = mode, hits
    if best_hits == 0:
        # استنتاج من الفتحات
        if "subject" in slots:
            for mode, keys in MODE_KEYWORDS.items():
                for k in keys:
                    for s in slots.get("subject", []):
                        if k in s:
                            return mode
        return "product" if "subject" in slots else "auto"
    return best


def detect_view(text: str, slots: Dict[str, List[str]]) -> str:
    low = (text or "").lower()
    if "منظور أمامي" in low:
        return "front elevation view"
    if "منظور جانبي" in low:
        return "side elevation view"
    if "منظور علوي" in low:
        return "top-down view"
    if "ثلاثي" in low:
        return "three-quarter 3D perspective"
    if slots.get("view"):
        return slots["view"][0]
    return ""


# ══════════════════════════════════════════════════════════════════════════════
# 4) المُركِّب الحتمي (Offline) — يعمل بلا أي مفتاح ⇒ لا يتعطّل التطبيق
# ══════════════════════════════════════════════════════════════════════════════

def _pick(options: List[str], seed_text: str) -> str:
    """اختيار حتمي (بلا عشوائية) ⇒ نفس النص يعطي نفس النتيجة ⇒ قابل للتكرار."""
    if not options:
        return ""
    h = int(hashlib.md5(seed_text.encode("utf-8")).hexdigest(), 16)
    return options[h % len(options)]


def _material_key(slots: Dict[str, List[str]]) -> str:
    mats = slots.get("material", [])
    joined = " ".join(mats).lower()
    if "steel" in joined or "stainless" in joined or "iron" in joined or "metal" in joined:
        return "metal"
    if "concrete" in joined:
        return "concrete"
    if "wood" in joined:
        return "wood"
    if "plastic" in joined:
        return "plastic"
    if "glass" in joined:
        return "glass"
    if "rubber" in joined:
        return "rubber"
    return "default"


def _palette_sentence(slots: Dict[str, List[str]]) -> str:
    """أربط لوناً_hex بالجسم (حسب دليل BFL: hex يجب أن يكون مربوطاً بعنصر)."""
    colors = slots.get("color", [])
    if not colors:
        return ""
    parts = []
    for c in colors[:3]:
        hexv = COLOR_HEX.get(c.lower())
        if hexv:
            parts.append(f"in {c} color hex {hexv}")
        else:
            parts.append(f"in {c} color")
    return "the main subject " + ", ".join(parts)


def _to_positive(text: str) -> str:
    """يحوّل «بدون X» إلى صيغة إيجابية (للمحرّكات بلا Negative Prompt)."""
    out = text
    for pat, rep in POSITIVE_REWRITES:
        out = re.sub(pat, rep, out, flags=re.IGNORECASE)
    return out


# ── ملحقات (تُذكر مع «with») ──
ACCESSORY_WORDS = {
    "legs", "armrest", "backrest", "seat", "base", "handle", "handles", "hinges",
    "lock", "holes", "hole", "openings", "shelf", "shelves", "steps", "frame",
    "feet", "wheels", "roof", "railing", "railings",
}

# ── صيغة الصفة (لنسخ «خشبي» ⇒ wooden table) ──
MATERIAL_ADJ: Dict[str, str] = {
    "metal": "metallic", "wood": "wooden", "aluminium": "aluminum", "steel": "steel",
    "stainless steel": "stainless steel", "concrete": "concrete", "glass": "glass",
    "plastic": "plastic", "rubber": "rubber", "iron": "iron", "copper": "copper",
    "plaster": "plaster", "galvanized steel": "galvanized", "powder-coated steel": "powder-coated",
    "painted metal": "painted", "polished metal": "polished", "matte-finish metal": "matte",
    "raw metal": "raw",
}


def _compose_subject_arabic(seq: List[Tuple[str, str]], english: str) -> str:
    """يركّب الموضوع من الجملة العربية مع احترام صفة التأنيث:
    «طاولة خشبية … أرجل معدنية» ⇒ wooden table … with metal legs."""
    groups: List[Dict] = []
    cur: Optional[Dict] = None
    for slot, val in seq:
        if slot == "subject":
            cur = {"noun": val, "mat": None}
            groups.append(cur)
        elif slot == "material" and cur is not None and cur["mat"] is None:
            cur["mat"] = val

    def render(g: Dict, as_noun: bool = False) -> str:
        if not g.get("mat"):
            return g["noun"]
        noun = MATERIAL_NOUN.get(g["mat"].lower(), g["mat"])
        adj = MATERIAL_ADJ.get(noun)
        if as_noun:
            return f"{noun} {g['noun']}"
        if adj:
            return f"{adj} {g['noun']}"
        return f"{g['noun']} made of {noun}"

    main = [g for g in groups if g["noun"] not in ACCESSORY_WORDS]
    acc = [g for g in groups if g["noun"] in ACCESSORY_WORDS]

    # «مخطط هندسي» ⇒ technical drawing of X
    drawing = [g for g in main if g["noun"] in ("technical drawing", "technical drawings",
                                                "blueprint", "3D")]
    others = [g for g in main if g not in drawing]

    if drawing:
        head = "technical drawing of " + " ".join(render(g) for g in others[:2]) if others else "technical drawing"
        subject_core = head
    elif main:
        subject_core = " and ".join(render(g) for g in main[:3])
    else:
        subject_core = english or "the subject"

    if acc:
        subject_core += ", with " + " and ".join(render(g, as_noun=True) for g in acc[:3])
    return subject_core


def build_offline_prompt(raw_text: str, mode: str = "auto", style_extra: str = "",
                         width: int = 1024, height: int = 1024,
                         seed_text: str = "") -> Dict:
    """يبني برومت احترافياً بلا شبكة وبلا أي مفتاح.

    القواعد (دليل Black Forest Labs):
      • الموضوع ← الفعل ← الأسلوب ← السياق (الترتيب مهم جداً).
      • 30–80 كلمة (نحترم سقفاً صارماً: 80).
      • لا «بدون/لا» — كل القيود تُكتب إيجابياً.
      • كاميرا + عدسة + فتحة + إضاءة + كود لون مربوط بالجسم.
    """
    clean = normalize_text(raw_text)
    is_ar = _has_arabic(clean)
    english, slots, seq = _extract_with_seq(clean)

    if mode == "auto":
        mode = detect_mode(clean, slots)

    subject_terms = slots.get("subject", [])
    material_terms = slots.get("material", [])
    color_terms = slots.get("color", [])
    feature_terms = slots.get("feature", [])
    shape_terms = slots.get("shape", [])
    size_terms = slots.get("size", [])

    # ── 1) SUBJECT (الموضوع أولاً — أهم عنصر في FLUX) ──
    if is_ar:
        subject_core = _compose_subject_arabic(seq, english)
    else:
        # النص الإنجليزي user's own words ⇒ نحترمها كما هي (أدقّ من إعادة الصياغة)
        subject_core = english or "the subject"
    if shape_terms:
        subject_core = f"{subject_core}, {shape_terms[0]} form"
    if size_terms:
        subject_core = f"{subject_core}, {size_terms[0]} scale"
    if is_ar and feature_terms:
        subject_core = subject_core + ", " + ", ".join(feature_terms[:4])
    if slots.get("dimensions"):
        subject_core = subject_core + ", dimensions " + " x ".join(slots["dimensions"][:3])

    # ★ v25.22 — حرّاس العربية: لا يُرسل أي حرف عربي إلى محرك لا يقرؤها.
    #   قبل هذا الإصلاح كانت كلمة عربية واحدة تُبقي «Shot on Leica Q3…» هي الموضوع ⇒ كاميرا.
    subject_core, _ar_removed = _strip_arabic(subject_core)
    untranslated: List[str] = []
    for _w in list(slots.get("__unknown__") or []) + _ar_removed:
        if _w and _w not in untranslated:
            untranslated.append(_w)
    _subj_low = subject_core.strip().lower()
    blocked = bool(untranslated) and (not _subj_low or _subj_low == "the subject")

    # ── 2) ACTION (الفعل / الحالة) ──
    action_terms = slots.get("action", [])
    action = action_terms[0] if action_terms else ACTION_BY_MODE.get(mode, ACTION_BY_MODE["auto"])

    # ── 3) STYLE (الأسلوب) ──
    style_terms = slots.get("style", [])
    style_bits = []
    if style_terms:
        style_bits.append(", ".join(style_terms[:2]))
    mode_style = {
        "blueprint": "technical line art, precise engineering line weights",
        "architecture": "architectural visualization, true-to-life materials",
        "marketing": "premium commercial advertising look",
        "infrastructure": "civil engineering documentation style",
        "interior": "interior visualization, lived-in materials",
        "product": "product design visualization",
    }.get(mode, "product design visualization")
    style_bits.append(mode_style)
    if style_extra:
        style_bits.append(style_extra.strip(", "))
    style_text = ", ".join(style_bits)

    # ── 4) CAMERA ──
    cam_key = mode if mode in CAMERA_RECIPES else "auto"
    camera = _pick(CAMERA_RECIPES.get(cam_key, CAMERA_RECIPES["auto"]), seed_text or subject_core)

    # ── 5) LIGHTING ──
    light_key = mode if mode in LIGHTING_RECIPES else "auto"
    lighting = _pick(LIGHTING_RECIPES.get(light_key, LIGHTING_RECIPES["auto"]),
                     (seed_text or subject_core) + "L")

    # ── 6) PALETTE (كود لون مربوط بالجسم) ──
    palette = _palette_sentence(slots)

    # ── 7) MATERIAL DETAIL ──
    if mode == "blueprint":
        mat_detail = "clean vector line work, uniform stroke weight, legible annotation ticks"
    else:
        mat_detail = _pick(MATERIAL_DETAILS[_material_key(slots)],
                           (seed_text or subject_core) + "M")

    # ── 8) COMPOSITION + QUALITY ──
    if mode == "blueprint":
        composition = ("flat orthographic framing, even element distribution, "
                       "uniform margins, drafting-sheet composition")
        quality = "crisp vector-clean line work, uniform strokes, high legibility"
    else:
        composition = ("centered composition, rule of thirds, "
                       "subject filling 70 percent of the frame")
        quality = ("photorealistic, physically based materials, sharp focus, "
                   "high micro-detail, accurate proportions")

    # ── 9) CONTEXT ──
    context = f"aspect ratio {width}:{height}"

    # ── الكتل مع شرحها بالعربية ──
    defs = [
        {"key": "subject", "label": "الموضوع", "text": subject_core,
         "why": "يبدأ البرومت بالموضوع لأن النموذج يعطي أولوية أكبر لما يأتي أولاً."},
        {"key": "action", "label": "الحالة/الفعل", "text": action,
         "why": "وضوح حالة القطعة (مجمّعة/مفكّكة/قيد الاستخدام) يقلّل الالتباس."},
        {"key": "style", "label": "الأسلوب", "text": style_text,
         "why": "الأسلوب يحدّد هل تُعرض القطعة كتصميم أم كمخطط أو كصورة واقعية."},
        {"key": "camera", "label": "الكاميرا والعدسة", "text": camera,
         "why": "ذكر الكاميرا والعدسة الحقيقيين أقوى وسيلة لمنح الصورة واقعية فوتوغرافية."},
        {"key": "lighting", "label": "الإضاءة", "text": lighting,
         "why": "تحديد اتجاه الإضاءة وجودتها ودرجة حرارتها يمنع الإضاءة المسطّحة."},
        {"key": "palette", "label": "الألوان", "text": palette,
         "why": "ربط كود اللون بالجسم نفسه يعطي تطابقاً لونياً أدقّ من «استخدم اللون X»."},
        {"key": "material", "label": "تفاصيل الخامة", "text": mat_detail,
         "why": "الملمس الدقيق (لحامات/براغي/حُبيبات) هو الفرق بين صورة عامة وصورة احترافية."},
        {"key": "composition", "label": "التكوين", "text": composition,
         "why": "التكوين يحدد أين يقع المنتج داخل الإطار ومساحة التنفّس حوله."},
        {"key": "quality", "label": "الجودة", "text": quality,
         "why": "عبارات الجودة الإيجابية (بلا «بدون») ترفع الحِدّة والتفاصيل."},
        {"key": "context", "label": "النسبة", "text": context,
         "why": "النسبة تثبّت شكل الصورة النهائي."},
    ]

    # ── اختيار الكتل بميزانية كلمات (سقف 80 كلمة حسب دليل BFL) ──
    MAX_WORDS = 80
    mandatory = {"subject", "action", "style", "camera", "lighting"}
    chosen = [d for d in defs if d["key"] in mandatory]
    rest = [d for d in defs if d["key"] not in mandatory]

    def wc(t: str) -> int:
        return len((t or "").split())

    total = sum(wc(d["text"]) for d in chosen)
    for d in rest:
        w = wc(d["text"])
        if d["key"] == "context" or total + w <= MAX_WORDS:
            chosen.append(d)
            total += w

    # لو تجاوزنا السقف ⇒ نقص أطول كتلة اختيارية
    guard = 0
    while total > MAX_WORDS and guard < 6:
        guard += 1
        victim = None
        for d in reversed(chosen):
            if d["key"] not in mandatory and wc(d["text"]) > 5:
                victim = d
                break
        if victim is None:
            break
        w = wc(victim["text"])
        keep = max(5, w - 12)
        new_text = " ".join(victim["text"].split()[:keep])
        total -= (w - wc(new_text))
        victim["text"] = new_text

    # ── الترتيب النهائي: موضوع ← فعل ← أسلوب ← سياق/إضاءة ← تفاصيل ──
    order = ["subject", "action", "style", "camera", "lighting", "palette",
             "material", "composition", "quality", "context"]
    chosen.sort(key=lambda d: order.index(d["key"]))

    blocks: List[Dict] = [d for d in chosen if d["text"]]
    prompt = ", ".join(d["text"].strip(", ") for d in blocks if d["text"])
    prompt = _to_positive(prompt)
    prompt = re.sub(r"\s{2,}", " ", prompt).strip()

    # ── لو قصيرة جداً ⇒ نضيف كاميرا إضافية ──
    if len(prompt.split()) < 30:
        extra = _pick(CAMERA_RECIPES["auto"], subject_core + "C")
        prompt = prompt + ", " + extra

    # ★ v25.22 — تنظيف أخير: لا حرف عربي في البرومت، وتوثيق ما حُذف
    prompt, _left_ar = _strip_arabic(prompt)
    for _w in _left_ar:
        if _w not in untranslated:
            untranslated.append(_w)

    notes = [
        "برومت مبني بالطريقة الرسمية: الموضوع ← الفعل ← الأسلوب ← السياق.",
        f"النوع المكتشف: {IMAGE_MODES.get(mode, mode)}.",
        "تم حذف «بدون/لا» وتحويلها إلى صيغة إيجابية لأن محركات FLUX لا تقبل Negative Prompt.",
        f"الطول {len(prompt.split())} كلمة (المثالي 30–80 حسب دليل Black Forest Labs).",
    ]
    if untranslated:
        notes.append("كلمات لم تُترجم فحُذفت من البرومت: " + "، ".join(untranslated[:6]))
    if blocked:
        notes.append("⚠️ لم يُفهم الموضوع بالعربية — لن يُولَّد شيء حتى تُترجم الكلمة أو تُكتب بالإنجليزية.")

    return {
        "prompt": "" if blocked else prompt,
        "blocks": blocks,
        "mode": mode,
        "word_count": 0 if blocked else len(prompt.split()),
        "source": "offline",
        "slots": slots,
        "english_core": english,
        "untranslated": untranslated,
        "blocked": blocked,
        "blocked_reason": ("لم أفهم كلمة الموضوع: " + "، ".join(untranslated[:6])) if blocked else "",
        "notes_ar": notes,
    }


# ══════════════════════════════════════════════════════════════════════════════
# 5) التوسعة بالذكاء الاصطناعي (نموذج نص مجاني) — مع تراجع آمن
# ══════════════════════════════════════════════════════════════════════════════

AI_SYSTEM = """You are a world-class text-to-image prompt engineer (specialist in FLUX.2, Nano Banana, Z-Image, Ideogram).
You turn a short raw description (often in Arabic) into ONE optimized English image prompt.

Rules:
1. Structure order (most important first): SUBJECT -> ACTION -> STYLE -> CONTEXT.
2. Length: 30 to 80 words. Never exceed 90.
3. Write ONLY what should be visible. NEVER use negative wording ("no", "without", "absent").
4. Add a real camera + lens + aperture for photoreal results (e.g. "Shot on Hasselblad X2D, 80mm lens, f/4").
5. Describe a lighting setup with direction, quality and colour temperature (e.g. "soft key light from upper-left at 45 degrees, 5600K").
6. Bind hex colours to the object itself: "the frame in deep teal hex #1B6B6F".
7. Add 2-4 grounded material details (seams, fasteners, grain, wear) and micro-texture.
8. Keep the user's intent exactly; never invent a different product.
9. Output STRICT JSON only, no markdown:
{"prompt":"<the final English prompt>","blocks":{"subject":"...","action":"...","style":"...","camera":"...","lighting":"...","context":"..."},"why":["<arabic short reason>","..."]}"""


def _looks_like_good_prompt(p: str) -> bool:
    if not p:
        return False
    if _has_arabic(p):
        return False
    w = len(p.split())
    if w < 12 or w > 120:
        return False
    if len(p) < 40:
        return False
    return True


_LAST_AI_ERROR = ""


def last_ai_error() -> str:
    """★ v25.22 — سبب فشل آخر محاولة تحسين بالذكاء (كان يفشل بصمت تام)."""
    return _LAST_AI_ERROR


def enhance_with_llm(raw_text: str, mode: str = "auto", style_extra: str = "",
                      width: int = 1024, height: int = 1024) -> Optional[Dict]:
    """يوسّع البرومت عبر نموذج نص مجاني. يعيد None عند أي فشل (لا يرمي استثناء)
    ويسجّل السبب في last_ai_error()."""
    global _LAST_AI_ERROR
    _LAST_AI_ERROR = ""
    try:
        import llm_hub_dz as hub
    except Exception as e:
        _LAST_AI_ERROR = f"تعذّر تحميل llm_hub_dz: {type(e).__name__}"
        return None
    if not hub:
        _LAST_AI_ERROR = "llm_hub_dz غير متاح"
        return None
    user = (
        f"User description: {raw_text}\n"
        f"Detected category: {IMAGE_MODES.get(mode, mode)}\n"
        f"Extra style: {style_extra or 'none'}\n"
        f"Target aspect ratio: {width}:{height}\n"
        f"Write the optimized prompt now (JSON only)."
    )
    try:
        text, source, _attempts = hub.chat_auto(
            [{"role": "system", "content": AI_SYSTEM},
             {"role": "user", "content": user}],
            provider="gemini", model="gemini-3.1-flash-lite",
            fallback=True, temperature=0.4,
        )
    except Exception as e:
        _LAST_AI_ERROR = f"{type(e).__name__}: {str(e)[:160]}"
        return None
    if not text:
        _LAST_AI_ERROR = "ردّ فارغ من النموذج"
        return None
    data = hub.extract_json(text)
    if not data or not isinstance(data, dict):
        _LAST_AI_ERROR = "الرد ليس JSON صالحاً"
        return None
    prompt = str(data.get("prompt") or "").strip()
    if not _looks_like_good_prompt(prompt):
        _LAST_AI_ERROR = "البرومت الناتج ضعيف أو يحتوي عربية" if prompt else "لا يوجد حقل prompt"
        return None
    blocks_in = data.get("blocks") if isinstance(data.get("blocks"), dict) else {}
    why = data.get("why") if isinstance(data.get("why"), list) else []
    labels = {"subject": "الموضوع", "action": "الحالة/الفعل", "style": "الأسلوب",
              "camera": "الكاميرا والعدسة", "lighting": "الإضاءة", "context": "السياق"}
    blocks = []
    for k, lbl in labels.items():
        val = blocks_in.get(k)
        if val:
            blocks.append({"key": k, "label": lbl, "text": str(val).strip(), "why": ""})
    if not blocks:
        blocks = [{"key": "subject", "label": "البرومت المحسَّن", "text": prompt, "why": ""}]
    notes = [str(w) for w in why][:4]
    return {
        "prompt": prompt,
        "blocks": blocks,
        "mode": mode,
        "word_count": len(prompt.split()),
        "source": f"ai:{source}",
        "notes_ar": notes or ["البرومت محسَّن بنموذج لغوي مجاني."],
    }


# ══════════════════════════════════════════════════════════════════════════════
# 6) الواجهة العامة للمعماري
# ══════════════════════════════════════════════════════════════════════════════

def architect(raw_text: str, mode: str = "auto", style_extra: str = "",
              width: int = 1024, height: int = 1024,
              use_ai: bool = True, seed_text: str = "") -> Dict:
    """المدخل الرئيسي: يعيد خطة برومت كاملة.

    الخطوات: Offline أولاً (مضمون) ← ثم AI (إن طُلب) ← عند نجاح AI نُبقي
    نسخة Offline احتياطية في plan['fallback_prompt'].
    """
    offline = build_offline_prompt(raw_text, mode, style_extra, width, height, seed_text)
    plan = offline
    if use_ai and (raw_text or "").strip():
        ai = enhance_with_llm(raw_text, offline["mode"], style_extra, width, height)
        if ai:
            ai["fallback_prompt"] = offline["prompt"]
            ai["fallback_blocks"] = offline["blocks"]
            ai["source"] = "ai"
            ai["engine_note"] = ai.get("source_detail") or ""
            ai.setdefault("blocked", False)
            ai.setdefault("untranslated", [])
            plan = ai
        else:
            # ★ v25.22 — لم يعد الفشل صامتاً: السبب يُعرض في الواجهة
            plan = dict(offline)
            plan["ai_error"] = last_ai_error()
    plan.setdefault("fallback_prompt", offline["prompt"])
    plan.setdefault("fallback_blocks", offline["blocks"])
    return plan


# ══════════════════════════════════════════════════════════════════════════════
# 7) تكييف البرومت حسب قدرات المحرك
# ══════════════════════════════════════════════════════════════════════════════

def adapt_for_engine(plan: Dict, engine_key: str, supports_negative: bool = False) -> Dict:
    """يضبط البرومت حسب محرك التوليد.

    • محركات بلا Negative Prompt ⇒ نُبقي الصياغة الإيجابية (مُطبَّق أصلاً).
    • محركات تدعمه ⇒ نُضيف Negative موحّداً.
    """
    out = dict(plan)
    prompt = str(out.get("prompt") or "")
    neg = ""
    if supports_negative:
        neg = UNIVERSAL_NEGATIVE
    out["final_prompt"] = prompt
    out["negative_prompt"] = neg
    out["engine_key"] = engine_key
    out["engine_notes"] = []
    if not supports_negative:
        out["engine_notes"].append(
            "هذا المحرك لا يدعم Negative Prompt، لذا صيغنا كل القيود positively داخل البرومت.")
    return out


def to_json_prompt(plan: Dict) -> str:
    """تحويل الخطة إلى JSON منظّم (يدعمه FLUX.2 / بعض المحركات الحديثة)."""
    blocks = {b["key"]: b["text"] for b in plan.get("blocks", [])}
    palette = []
    for b in plan.get("blocks", []):
        if b["key"] == "palette":
            for m in re.finditer(r"hex\s+(#[0-9A-Fa-f]{6})", b["text"]):
                palette.append(m.group(1).upper())
    data = {
        "scene": blocks.get("subject", ""),
        "subjects": [{"description": blocks.get("subject", ""), "position": "centered in frame"}],
        "style": blocks.get("style", ""),
        "color_palette": palette,
        "lighting": blocks.get("lighting", ""),
        "mood": "professional, technical, confident",
        "background": blocks.get("context", ""),
        "composition": blocks.get("composition", ""),
        "camera": {
            "angle": "three-quarter hero angle",
            "lens": blocks.get("camera", ""),
            "depth_of_field": "sharp focus throughout",
        },
        "quality": blocks.get("quality", ""),
    }
    return json.dumps(data, ensure_ascii=False)


# ── compatibility helpers (تُستدعى من image_engines_dz) ──
def translate_prompt_for_image(prompt: str) -> str:
    """ترجمة بسيطة سريعة (مستوى v25.12) — للرجوع للخلف."""
    if not _has_arabic(prompt):
        return (prompt or "").strip()
    en, _slots = translate_and_extract(normalize_text(prompt))
    return en or (prompt or "").strip()


def build_prompt_for_engine(raw_text: str, engine_key: str, mode: str = "auto",
                            style_extra: str = "", width: int = 1024, height: int = 1024,
                            use_ai: bool = True) -> Dict:
    """مسار مختصر: من نص المستخدم إلى برومت جاهز للمحرك."""
    plan = architect(raw_text, mode=mode, style_extra=style_extra,
                     width=width, height=height, use_ai=use_ai)
    return adapt_for_engine(plan, engine_key, supports_negative=False)
