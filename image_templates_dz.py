# image_templates_dz.py — DZ-RetroFit v25.16 — قوالب DZ-Image Studio (على نمط كانفا)
# ★ الفكرة: المستخدم يختار «نوع التصميم» + يكتب جملة قصيرة بالعربية،
#   والوحدة تبني برومتاً إنجليزياً احترافياً (30–80 كلمة) حسب دليل Black Forest Labs:
#   الموضوع ← الأسلوب ← الكاميرا ← الإضاءة ← السياق.
# ★ تلخّص أيضاً أي برومت JSON/طويل (مثل برومتات «Canvas» الجاهزة) إلى كلمات مفيدة،
#   لأن نماذج FLUX لا تفهم JSON وتعمل أفضل مع وصف قصير مرتب.
# ★ بلا شبكة وبلا مفتاح في المسار الأساسي؛ الترجمة الذكية (Gemini المجاني) اختيارية
#   وتتراجع تلقائياً للنسخة الحتمية عند أي فشل.
# Created for: Karami — Djelfa Business Incubator (Decision 1275)

import re
import json
from typing import Dict, List, Optional, Tuple

MAX_WORDS = 80

# ══════════════════════════════════════════════════════════════════════
# 1) أحجام جاهزة (مضاعفات 16 — مناسبة لمحركات FLUX)
# ══════════════════════════════════════════════════════════════════════
CANVAS_SIZES: Dict[str, Dict] = {
    "square":    {"label": "📱 منشور مربع 1:1 (إنستغرام)", "size": (1024, 1024)},
    "portrait":  {"label": "📱 منشور عمودي 4:5", "size": (896, 1120)},
    "story":     {"label": "📲 ستوري / ريلز 9:16", "size": (720, 1280)},
    "landscape": {"label": "🖥️ أفقي 16:9 (يوتيوب / عرض)", "size": (1280, 720)},
    "photo":     {"label": "🖼️ صورة 4:3", "size": (1024, 768)},
    "cover":     {"label": "🏞️ غلاف فيسبوك / لينكدإن 3:1", "size": (1536, 512)},
    "a4":        {"label": "📄 ورقة A4 عمودية", "size": (832, 1184)},
}

# ══════════════════════════════════════════════════════════════════════
# 2) القوالب — كل قالب: نمط إنجليزي ثابت + {subject} يملؤه وصف المستخدم
# ══════════════════════════════════════════════════════════════════════
CAT_ARCH = "🏗️ عمارة وبناء"
CAT_INTERIOR = "🏠 تصميم داخلي"
CAT_MARKETING = "📣 تسويق وإعلان"
CAT_BRAND = "🏷️ هوية وشعار"
CAT_EDU = "🎓 أكاديمي وعروض"
CAT_INDUSTRY = "🏭 صناعة ومنتجات"

TEMPLATES: Dict[str, Dict] = {
    # ── عمارة وبناء ──
    "arch_facade": {
        "cat": CAT_ARCH, "icon": "🏢", "label": "واجهة مبنى واقعية", "mode": "architecture", "size": "portrait",
        "desc": "صورة معمارية واقعية بجودة مجلات العمارة.",
        "example": "فيلا حديثة بواجهة حجر أبيض وشرفة كبيرة وزجاج",
        "noun": "modern building",
        "pattern": ("{subject}, photorealistic architectural exterior photograph, shot on Sony A7R V with 24mm "
                    "tilt-shift lens, f/11, corrected verticals, golden hour sunlight at a low angle, clear sky with "
                    "soft clouds, crisp stone and glass textures, landscaped surroundings, magazine quality"),
    },
    "arch_aerial": {
        "cat": CAT_ARCH, "icon": "🚁", "label": "منظر جوي لمشروع", "mode": "architecture", "size": "landscape",
        "desc": "لقطة درون عامة توضح المشروع والمحيط.",
        "example": "مشروع سكني من 6 عمارات مع طرق وحدائق",
        "noun": "residential development",
        "pattern": ("{subject}, aerial drone photograph from 120 meters at a 45 degree angle, wide 24mm lens, "
                    "bright midday light with soft shadows, clear site layout with roads and green areas, realistic "
                    "construction scale, sharp detail, architectural visualization"),
    },
    "arch_restore": {
        "cat": CAT_ARCH, "icon": "🏛️", "label": "ترميم مبنى (بعد الترميم)", "mode": "architecture", "size": "portrait",
        "desc": "كيف يبدو المبنى القديم بعد الترميم.",
        "example": "بيت قديم بالحجر مع قوس وباب خشبي بعد الترميم",
        "noun": "heritage building",
        "pattern": ("{subject}, fully restored heritage building after renovation, clean repaired masonry and plaster, "
                    "preserved original architectural details, photorealistic exterior photograph, 35mm lens, f/8, "
                    "soft overcast daylight, accurate historic materials"),
    },
    "arch_blueprint": {
        "cat": CAT_ARCH, "icon": "📐", "label": "مخطط هندسي تقني", "mode": "blueprint", "size": "landscape",
        "desc": "رسم خطي نظيف على ورقة رسم (للشرح والعرض، وليس للتنفيذ).",
        "example": "واجهة أمامية لعمارة من 4 طوابق",
        "noun": "building",
        "pattern": ("{subject}, technical engineering drawing on a white drafting sheet, precise thin black linework, "
                    "orthogonal front elevation view, uniform stroke weight, light blue grid, dimension lines with "
                    "arrows, neat title block, CAD style, flat monochrome rendering"),
    },
    "arch_isometric": {
        "cat": CAT_ARCH, "icon": "🧊", "label": "رسم إيزومتري", "mode": "blueprint", "size": "square",
        "desc": "رسم مجسم بزاوية 30° بخطوط نظيفة.",
        "example": "مقطع في مبنى من طابقين مع سلالم",
        "noun": "building",
        "pattern": ("{subject}, isometric technical illustration at a 30 degree angle, clean vector-like linework, "
                    "flat pastel color fills, uniform stroke weight, soft shadow on a plain white background, "
                    "engineering diagram style"),
    },
    # ── تصميم داخلي ──
    "int_living": {
        "cat": CAT_INTERIOR, "icon": "🛋️", "label": "صالون / غرفة معيشة", "mode": "interior", "size": "photo",
        "desc": "تصميم داخلي واقعي بإضاءة طبيعية.",
        "example": "صالون مودرن بأريكة رمادية وطاولة خشبية وستائر بيضاء",
        "noun": "modern living room",
        "pattern": ("{subject}, photorealistic interior design photograph of a furnished living room, shot on Canon "
                    "EOS R5 with 16mm wide lens, f/8, soft daylight from a large window with warm 3000K lamps, "
                    "cohesive color palette, natural wood and fabric textures, styled decor, magazine quality"),
    },
    "int_kitchen": {
        "cat": CAT_INTERIOR, "icon": "🍳", "label": "مطبخ", "mode": "interior", "size": "photo",
        "desc": "مطبخ عصري واقعي.",
        "example": "مطبخ أبيض مع جزيرة رخامية وخزائن خشبية",
        "noun": "modern kitchen",
        "pattern": ("{subject}, photorealistic interior photograph of a modern kitchen, shot on Canon EOS R5 with 20mm "
                    "lens, f/8, bright natural daylight with warm under-cabinet lighting, clean countertops, "
                    "realistic marble and wood textures, tidy styling, magazine quality"),
    },
    "int_office": {
        "cat": CAT_INTERIOR, "icon": "💼", "label": "مكتب / مساحة عمل", "mode": "interior", "size": "photo",
        "desc": "مكتب أو مساحة عمل مشتركة.",
        "example": "مكتب مهندس بطاولة كبيرة ومخططات وإضاءة دافئة",
        "noun": "modern office",
        "pattern": ("{subject}, photorealistic interior photograph of a professional workspace, shot on Sony A7 IV "
                    "with 24mm lens, f/7.1, soft diffused daylight with warm desk lamp accents, organized desk, "
                    "natural materials, calm neutral palette, editorial quality"),
    },
    # ── تسويق وإعلان ──
    "mkt_product": {
        "cat": CAT_MARKETING, "icon": "📦", "label": "صورة منتج احترافية", "mode": "product", "size": "square",
        "desc": "منتج في الوسط على خلفية استوديو نظيفة.",
        "example": "زجاجة عطر زجاجية بغطاء ذهبي",
        "noun": "product",
        "pattern": ("{subject}, professional commercial product photograph centered on a seamless backdrop, shot on "
                    "Hasselblad X2D with 80mm lens, f/5.6, three-point studio lighting with a soft key light at 45 "
                    "degrees, subtle reflection on a glossy surface, crisp edges, premium advertising quality"),
    },
    "mkt_poster": {
        "cat": CAT_MARKETING, "icon": "🖼️", "label": "بوستر إعلاني", "mode": "marketing", "size": "portrait",
        "desc": "بوستر بمساحة فارغة لإضافة العنوان لاحقاً.",
        "example": "إعلان لمكتب دراسات هندسية بجسر وبناية حديثة",
        "noun": "modern architecture",
        "pattern": ("{subject}, bold modern advertising poster composition, strong central focal point, large empty "
                    "area reserved for headline text, dramatic cinematic lighting, rich saturated colors, clean "
                    "graphic design layout, high contrast, professional campaign quality"),
    },
    "mkt_social": {
        "cat": CAT_MARKETING, "icon": "📱", "label": "منشور سوشيال ميديا", "mode": "marketing", "size": "square",
        "desc": "صورة جذابة لمنشور مع مساحة للتعليق.",
        "example": "كوب قهوة على مكتب خشبي مع مخطط هندسي",
        "noun": "lifestyle scene",
        "pattern": ("{subject}, vibrant eye-catching social media visual, clean flat lay composition, bright natural "
                    "light, harmonious color palette, generous negative space for a caption, modern lifestyle "
                    "photography, crisp and trendy"),
    },
    "mkt_story": {
        "cat": CAT_MARKETING, "icon": "📲", "label": "ستوري عمودي", "mode": "marketing", "size": "story",
        "desc": "خلفية عمودية للستوري والريلز.",
        "example": "خلفية ذهبية وكحلية بخطوط هندسية أنيقة",
        "noun": "abstract background",
        "pattern": ("{subject}, vertical story background design, bold focal element in the lower third, open space "
                    "at the top for text, smooth gradient lighting, rich harmonious colors, modern graphic style, "
                    "sharp and clean"),
    },
    # ── هوية وشعار ──
    "brand_logo": {
        "cat": CAT_BRAND, "icon": "✨", "label": "شعار بسيط", "mode": "marketing", "size": "square",
        "desc": "رمز شعار هندسي بسيط على خلفية بيضاء.",
        "example": "شعار لشركة مقاولات برمز بناية ومفتاح",
        "noun": "construction company",
        "pattern": ("{subject}, minimalist professional logo mark, simple geometric symbol, flat vector style, balanced "
                    "symmetry, two-color palette, solid white background, centered with generous margins, crisp "
                    "edges, scalable design"),
    },
    "brand_icon": {
        "cat": CAT_BRAND, "icon": "🔷", "label": "أيقونة تطبيق", "mode": "marketing", "size": "square",
        "desc": "أيقونة مربعة بزوايا ناعمة.",
        "example": "أيقونة لتطبيق حساب كميات البناء",
        "noun": "construction app",
        "pattern": ("{subject}, modern app icon, single bold symbol, rounded square shape, soft gradient background, "
                    "subtle depth and highlight, clean flat design, centered composition, crisp edges"),
    },
    # ── أكاديمي وعروض ──
    "edu_cover": {
        "cat": CAT_EDU, "icon": "📘", "label": "غلاف تقرير / مذكرة", "mode": "marketing", "size": "a4",
        "desc": "غلاف أنيق مع مساحة للعنوان.",
        "example": "غلاف مذكرة عن ترميم المباني بخطوط هندسية",
        "noun": "civil engineering",
        "pattern": ("{subject}, elegant academic report cover illustration, abstract geometric composition, deep navy "
                    "and gold accents, clean minimal layout with open space at the top for the title, subtle paper "
                    "texture, professional corporate design"),
    },
    "edu_slide": {
        "cat": CAT_EDU, "icon": "📊", "label": "خلفية شريحة عرض", "mode": "marketing", "size": "landscape",
        "desc": "خلفية هادئة لشرائح العرض.",
        "example": "خلفية شرائح عن البنية التحتية والطرق",
        "noun": "infrastructure",
        "pattern": ("{subject}, presentation slide background, calm abstract composition, soft gradient lighting, "
                    "subtle geometric lines on one side, wide open space for text, restrained professional color "
                    "palette, clean modern design"),
    },
    "edu_infographic": {
        "cat": CAT_EDU, "icon": "🧩", "label": "رسم توضيحي تعليمي", "mode": "blueprint", "size": "square",
        "desc": "رسم مبسّط لشرح فكرة.",
        "example": "مراحل بناء أساس خرساني من الحفر إلى الصب",
        "noun": "construction process",
        "pattern": ("{subject}, clear educational illustration, flat design with simple icons and callout shapes, "
                    "harmonious pastel palette, white background, tidy balanced layout, easy to read diagram style"),
    },
    # ── صناعة ومنتجات ──
    "ind_render": {
        "cat": CAT_INDUSTRY, "icon": "🧰", "label": "عرض ثلاثي الأبعاد لمنتج", "mode": "product", "size": "square",
        "desc": "ريندر ثلاثي الأبعاد بخامات حقيقية.",
        "example": "كرسي معدني قابل للطي بأرجل أنبوبية ودهان أسود مطفي",
        "noun": "industrial product",
        "pattern": ("{subject}, 3D product render with physically based materials, studio HDRI lighting, soft contact "
                    "shadows, three-quarter hero angle, subtle depth of field, path tracing quality, neutral gradient "
                    "backdrop"),
    },
    "ind_concept": {
        "cat": CAT_INDUSTRY, "icon": "⚙️", "label": "تصميم صناعي مفاهيمي", "mode": "product", "size": "landscape",
        "desc": "فكرة منتج جديد بأسلوب مفاهيمي.",
        "example": "آلة صغيرة لفرز الحجارة بهيكل معدني ولوحة تحكم",
        "noun": "machine",
        "pattern": ("{subject}, industrial design concept visualization, clean sculpted form, brushed metal and matte "
                    "polymer surfaces, studio lighting with soft rim light, neutral gray backdrop, sharp focus, "
                    "innovative yet realistic engineering"),
    },
    # ── ميكانيك وقطع غيار (داخل قسم «صناعة ومنتجات» الموجود) ──
    "ind_part_catalog": {
        "cat": CAT_INDUSTRY, "icon": "🔩", "label": "صورة قطعة غيار للكتالوج", "mode": "product", "size": "square",
        "desc": "قطعة معزولة بخلفية بيضاء كما في كتالوجات قطع الغيار.",
        "example": "ترس مستقيم من الفولاذ بأربعين سناً وثقب مركزي بمجرى مفتاح",
        "noun": "mechanical spare part",
        "pattern": ("{subject}, isolated mechanical spare part product photo for a parts catalog, pure white seamless "
                    "background, soft even studio lighting, crisp machined edges and realistic metal surface finish, "
                    "sharp focus across the whole part, slight three-quarter top angle, subtle floor shadow"),
    },
    "ind_exploded": {
        "cat": CAT_INDUSTRY, "icon": "💥", "label": "منظر مفكك (Exploded View)", "mode": "product", "size": "landscape",
        "desc": "كل مكوّنات الآلة متباعدة على محور واحد لشرح التركيب.",
        "example": "مضخة مياه صغيرة بمحرك كهربائي وريشة وغلاف وحلقات منع تسرب",
        "noun": "mechanical assembly",
        "pattern": ("{subject}, exploded view technical illustration, every component separated along a central axis "
                    "with thin dotted alignment lines, clean light gray background, realistic metallic materials, "
                    "isometric angle, soft studio shadows, professional engineering manual style"),
    },
    "ind_techdraw": {
        "cat": CAT_INDUSTRY, "icon": "📐", "label": "رسم هندسي بثلاثة مناظير (للعرض)", "mode": "blueprint", "size": "landscape",
        "desc": "شكل رسم هندسي للعرض والتوضيح فقط؛ الأرقام والقياسات لا تُعتمد للتصنيع.",
        "example": "فلنشة فولاذية دائرية بأربعة ثقوب ومحور مركزي",
        "noun": "mechanical part",
        "pattern": ("{subject}, orthographic technical drawing with front, top and side views, thin precise black lines "
                    "on white paper, centerlines and dashed hidden lines, dimension arrows, title block frame in the "
                    "corner, mechanical drafting standard, high contrast, no shading"),
    },
    "ind_cutaway": {
        "cat": CAT_INDUSTRY, "icon": "🔍", "label": "مقطع داخلي (Cutaway)", "mode": "product", "size": "landscape",
        "desc": "قطع نصف الغلاف لإظهار الأجزاء الداخلية.",
        "example": "علبة تروس مخفضة بسرعتين مع محامل وأعمدة",
        "noun": "mechanical device",
        "pattern": ("{subject}, cutaway cross-section illustration revealing internal components, half of the housing "
                    "removed, contrasting colors for each internal part, realistic metal and rubber materials, studio "
                    "lighting, clean gradient background, technical magazine style, sharp detail"),
    },
    "ind_prototype": {
        "cat": CAT_INDUSTRY, "icon": "🧪", "label": "نموذج أولي على طاولة الورشة", "mode": "product", "size": "square",
        "desc": "مظهر واقعي لنموذج أولي (طباعة ثلاثية الأبعاد وتشغيل) قبل التصنيع.",
        "example": "جهاز صغير لفرز البذور بهيكل مطبوع ومحرك صغير",
        "noun": "prototype device",
        "pattern": ("{subject}, functional prototype on a workshop bench, 3D printed and machined parts with visible "
                    "layer lines and fasteners, calipers and hand tools nearby, warm practical workshop lighting, "
                    "shallow depth of field, realistic documentary product photo"),
    },
    "ind_patent": {
        "cat": CAT_INDUSTRY, "icon": "📜", "label": "رسم بأسلوب براءة اختراع", "mode": "blueprint", "size": "photo",
        "desc": "رسم خطوط أبيض وأسود بأسلوب ملفات البراءات (يرافق ملف INAPI للتوضيح).",
        "example": "جهاز يدوي لعصر الزيتون بذراع ضغط ووعاء جانبي",
        "noun": "invention device",
        "pattern": ("{subject}, patent-style line drawing, black ink on plain white background, clean uniform line weight, "
                    "perspective view with light cross-hatching for shading, numbered reference arrows pointing to "
                    "parts, no color, formal patent illustration style"),
    },
    "ind_invention": {
        "cat": CAT_INDUSTRY, "icon": "💡", "label": "عرض فكرة اختراع للمستثمرين", "mode": "product", "size": "landscape",
        "desc": "صورة تقديمية للاختراع أثناء الاستعمال مع إبراز الآلية الأساسية.",
        "example": "مجفف شمسي للتمور بصواني متعددة الطوابق وغطاء شفاف",
        "noun": "invention",
        "pattern": ("{subject}, invention concept presentation image, the device shown in use in a realistic setting, "
                    "clean modern infographic style, confident studio lighting, neutral background, professional "
                    "pitch deck visual, sharp focus"),
    },
    "ind_food_pack": {
        "cat": CAT_INDUSTRY, "icon": "🥫", "label": "منتج غذائي وتغليفه", "mode": "product", "size": "square",
        "desc": "صورة منتج غذائي مع عبوة بتصميم نظيف ومكان فارغ للملصق.",
        "example": "عبوة زجاجية من معجون التمر مع تمور طازجة حولها",
        "noun": "packaged food product",
        "pattern": ("{subject}, packaged food product mockup, clean modern packaging with a blank label area, fresh "
                    "ingredients arranged around it, bright natural light, soft shadows, light neutral backdrop, "
                    "appetizing commercial food photography, sharp focus"),
    },
    "ind_soap": {
        "cat": CAT_INDUSTRY, "icon": "🧼", "label": "صابون ومستحضرات طبيعية", "mode": "product", "size": "square",
        "desc": "صورة منتج صابون يدوي أو مستحضر طبيعي بطابع راقٍ.",
        "example": "قوالب صابون بزيت الزيتون وإكليل الجبل على سطح خشبي",
        "noun": "handmade soap",
        "pattern": ("{subject}, handmade artisan soap bars product photography, natural ingredients like herbs and olive "
                    "oil beside them, rustic wooden surface, soft window light, linen cloth texture, shallow depth of "
                    "field, calm premium natural cosmetics brand style"),
    },
    "ind_workshop_ad": {
        "cat": CAT_MARKETING, "icon": "🔧", "label": "إعلان ورشة أو مصنع", "mode": "marketing", "size": "portrait",
        "desc": "ملصق إعلاني صناعي مع مساحة فارغة للعنوان.",
        "example": "ورشة خراطة وتصنيع قطع غيار حسب الطلب",
        "noun": "mechanical workshop",
        "pattern": ("{subject}, advertising poster for a mechanical workshop, bold industrial composition, metal parts and "
                    "sparks in dynamic motion, strong contrast of steel blue and orange accents, large empty space for "
                    "a headline, cinematic lighting, professional commercial design"),
    },
    "arch_structural": {
        "cat": CAT_ARCH, "icon": "🧱", "label": "تفصيل إنشائي (حديد وخرسانة)", "mode": "blueprint", "size": "landscape",
        "desc": "مقطع خرسانة مسلحة بقفص حديد وكانات للتوضيح (ليس مخطط تنفيذ).",
        "example": "مقطع عمود خرساني بأربعة قضبان رئيسية وكانات",
        "noun": "reinforced concrete section",
        "pattern": ("{subject}, structural engineering detail drawing, reinforced concrete section showing rebar cage and "
                    "stirrups, hatched concrete outline, callout leaders, clean white background, thin precise lines, "
                    "engineering drafting style, high contrast"),
    },
    "edu_assembly": {
        "cat": CAT_EDU, "icon": "🧩", "label": "مخطط خطوات التركيب", "mode": "blueprint", "size": "landscape",
        "desc": "لوحات مرقّمة تشرح تركيب القطع خطوة بخطوة.",
        "example": "تركيب رف معدني قابل للطي من أربع قطع وبراغي",
        "noun": "assembly steps",
        "pattern": ("{subject}, step-by-step assembly instruction diagram, numbered panels showing parts being put "
                    "together, simple clean line illustration with a limited color palette, arrows indicating motion, "
                    "white background, instruction manual style, easy to read"),
    },
}


def categories() -> List[str]:
    out: List[str] = []
    for t in TEMPLATES.values():
        if t["cat"] not in out:
            out.append(t["cat"])
    return out


def templates_in(cat: str) -> List[Tuple[str, Dict]]:
    return [(k, v) for k, v in TEMPLATES.items() if v["cat"] == cat]


# ══════════════════════════════════════════════════════════════════════
# 3) أدوات النص
# ══════════════════════════════════════════════════════════════════════
_AR_RE = re.compile(r"[\u0600-\u06FF]")


def _has_ar(text: str) -> bool:
    return bool(_AR_RE.search(text or ""))


def _words(text: str) -> List[str]:
    return str(text or "").split()


def _cut_words(text: str, limit: int) -> str:
    w = _words(text)
    if len(w) <= limit:
        return " ".join(w)
    return " ".join(w[:limit]).rstrip(",;:-")


def looks_structured(text: str) -> bool:
    """هل النص JSON/تعليمات طويلة (يحتاج تلخيصاً)؟"""
    t = str(text or "")
    if t.count("{") >= 1 and t.count('":') >= 2:
        return True
    return len(_words(t)) > 110


_PRIORITY_KEYS = ("subject", "scene", "description", "main_subject", "object", "building", "product",
                  "title", "prompt", "style", "mood", "lighting", "camera", "composition", "colors",
                  "color_palette", "palette", "materials", "background", "context")
_SKIP_KEY_WORDS = ("negative", "seed", "steps", "width", "height", "resolution", "version", "id")


def _clean_key(key: str) -> str:
    k = re.sub(r"\(.*?\)", "", str(key))
    k = re.sub(r"_?(enabled|required|critical)$", "", k.strip(), flags=re.IGNORECASE)
    return re.sub(r"[_\s]+", " ", k).strip().lower()


def _json_pairs(text: str) -> List[Tuple[str, object]]:
    """يستخرج أزواج (مفتاح، قيمة) من JSON سليم أو مكسور."""
    t = str(text or "")
    start, end = t.find("{"), t.rfind("}")
    pairs: List[Tuple[str, object]] = []
    if start != -1 and end > start:
        try:
            data = json.loads(t[start:end + 1])

            def walk(o, key=""):
                if isinstance(o, dict):
                    for k, v in o.items():
                        walk(v, str(k))
                elif isinstance(o, list):
                    for v in o:
                        walk(v, key)
                else:
                    pairs.append((key, o))
            walk(data)
            if pairs:
                return pairs
        except Exception:
            pass
    # قراءة متساهلة (JSON مكسور / مقتطع)
    for m in re.finditer(r'"([^"\n]{1,80})"\s*:\s*(?:"([^"\n]*)"|(true|false|-?\d+(?:\.\d+)?))', t):
        key, sval, other = m.group(1), m.group(2), m.group(3)
        if sval is not None:
            pairs.append((key, sval))
        elif other == "true":
            pairs.append((key, True))
    return pairs


def compress_prompt(text: str, max_words: int = 70) -> str:
    """يلخّص JSON/نصاً طويلاً إلى وصف مفيد بحد أقصى max_words كلمة."""
    raw = str(text or "").strip()
    if not raw:
        return ""
    if raw.count("{") >= 1 and raw.count('":') >= 2:
        pairs = _json_pairs(raw)
        if pairs:
            def rank(item):
                idx, (k, _v) = item
                ck = _clean_key(k).replace(" ", "_")
                for i, p in enumerate(_PRIORITY_KEYS):
                    if ck == p or ck.endswith(p):
                        return (0, i, idx)
                return (1, 0, idx)
            ordered = [p for _i, p in sorted(enumerate(pairs), key=rank)]
            texts: List[str] = []
            flags: List[str] = []
            seen = set()
            for k, v in ordered:
                ck = _clean_key(k)
                if any(w == ck or ck.startswith(w + " ") for w in _SKIP_KEY_WORDS):
                    continue
                if isinstance(v, str):
                    s = re.sub(r"\s+", " ", v).strip()
                    if len(s) < 2 or s.lower().startswith("http"):
                        continue
                    if s.lower() in seen:
                        continue
                    seen.add(s.lower())
                    texts.append(s)
                elif v is True and ck and ck not in seen:
                    seen.add(ck)
                    flags.append(ck)
            merged = ", ".join(texts)
            if len(_words(merged)) < max_words and flags:
                merged = merged + ", " + ", ".join(flags)
            return _cut_words(merged, max_words)
    # نص حر طويل: نأخذ البداية (الأهم) كما هي
    flat = re.sub(r"\s+", " ", raw)
    return _cut_words(flat, max_words)


# ══════════════════════════════════════════════════════════════════════
# 4) ترجمة موضوع الصورة (عربي → إنجليزي)
# ══════════════════════════════════════════════════════════════════════
_AI_SUBJECT_SYSTEM = (
    "You translate a short Arabic design description into a concise English visual description of the SUBJECT only "
    "(maximum 28 words). Keep every concrete detail: materials, colors, quantities, shapes, setting. "
    "Do not add camera, lens, lighting or style words. Do not use negative words (no/without). "
    "Output plain English text only, no quotes, no markdown."
)


def _ai_subject(text: str) -> Optional[str]:
    """ترجمة ذكية مجانية عبر llm_hub_dz (Gemini). تعيد None عند أي فشل."""
    try:
        import llm_hub_dz as hub
    except Exception:
        return None
    try:
        out, _source, _attempts = hub.chat_auto(
            [{"role": "system", "content": _AI_SUBJECT_SYSTEM},
             {"role": "user", "content": text}],
            provider="gemini", model="gemini-3.1-flash-lite",
            fallback=True, temperature=0.2,
        )
    except Exception:
        return None
    s = re.sub(r"\s+", " ", str(out or "")).strip().strip('"').strip("'")
    if not s or _has_ar(s):
        return None
    n = len(_words(s))
    if n < 2 or n > 60:
        return None
    return s


def _offline_subject(text: str) -> Tuple[str, bool]:
    """ترجمة حتمية بالقاموس. تعيد (النص، هل سقطت كلمات لم تُترجم؟)."""
    try:
        import prompt_architect_dz as pa
        plan = pa.build_offline_prompt(text)
        blocks = {b.get("key"): b.get("text", "") for b in plan.get("blocks", [])}
        subject, palette = blocks.get("subject", ""), blocks.get("palette", "")
    except Exception:
        subject, palette = "", ""
    junk = {"colours", "colour", "colors", "color"}
    residue = False
    kept: List[str] = []
    for tok in subject.replace(",", " , ").split():
        if _has_ar(tok):
            residue = True
            continue
        if tok.lower() in junk:
            continue
        kept.append(tok)
    clean = re.sub(r"\s+,", ",", " ".join(kept))
    clean = re.sub(r"(,\s*){2,}", ", ", clean).strip(" ,")
    words_only = [w for w in clean.replace(",", " ").split() if w]
    if len(words_only) < 2:
        return "", True          # لا شيء مفيد ⇒ نستعمل اسم القالب العام
    if palette:
        clean = clean + ", " + palette
    return clean, residue


# ══════════════════════════════════════════════════════════════════════
# 5) بناء البرومت النهائي
# ══════════════════════════════════════════════════════════════════════
def _palette_sentence(colors: Optional[List[str]]) -> str:
    cols = []
    for c in colors or []:
        c = str(c).strip()
        if re.fullmatch(r"#[0-9A-Fa-f]{6}", c):
            cols.append(c.upper())
    if not cols:
        return ""
    if len(cols) == 1:
        return f"color palette dominated by hex {cols[0]}"
    return f"color palette dominated by hex {cols[0]} and hex {cols[1]}"


def build_template_prompt(tpl_key: str, text: str, colors: Optional[List[str]] = None,
                          headline: str = "", use_ai: bool = True,
                          width: int = 1024, height: int = 1024) -> Dict:
    """يبني برومتاً احترافياً من قالب + وصف المستخدم.

    يعيد: {prompt, words, source, subject_en, notes_ar, template, mode}
    """
    T = TEMPLATES.get(tpl_key) or next(iter(TEMPLATES.values()))
    notes: List[str] = []
    source = "offline"
    raw = str(text or "").strip()

    if looks_structured(raw):
        raw = compress_prompt(raw, 45)
        notes.append("وصف طويل/JSON: لُخّص إلى الكلمات المفيدة لأن FLUX يفضّل وصفاً قصيراً مرتباً.")

    subject_en = raw
    if _has_ar(raw):
        subject_en = ""
        if use_ai:
            ai = _ai_subject(raw)
            if ai:
                subject_en, source = ai, "ai"
        if not subject_en:
            subject_en, residue = _offline_subject(raw)
            if residue:
                notes.append("بعض الكلمات العربية لم تُترجم دون الذكاء الاصطناعي — فعّل «ترجمة ذكية» "
                             "أو اكتب الوصف بالإنجليزية لنتيجة أدق.")
    subject_en = re.sub(r"\s+", " ", subject_en).strip(" ,")
    if not subject_en:
        subject_en = T["noun"]

    extras: List[str] = []
    pal = _palette_sentence(colors)
    if pal:
        extras.append(pal)
    head = str(headline or "").strip()
    if head:
        if _has_ar(head):
            notes.append("العنوان العربي داخل الصورة غير مدعوم بعد (سيُضاف كطبقة نص في الجزء القادم) — تم تجاهله.")
        else:
            extras.append(f'featuring the headline text "{_cut_words(head, 6)}" in clean bold sans-serif lettering')

    pattern = T["pattern"]
    base_words = len(_words(pattern.replace("{subject}", ""))) + sum(len(_words(e)) for e in extras)
    allowed = max(8, MAX_WORDS - base_words)
    subject_en = _cut_words(subject_en, allowed)

    prompt = pattern.replace("{subject}", subject_en)
    if extras:
        prompt = prompt + ", " + ", ".join(extras)
    prompt = re.sub(r"\s+", " ", prompt).strip()

    return {
        "prompt": prompt,
        "words": len(_words(prompt)),
        "source": source,
        "subject_en": subject_en,
        "notes_ar": notes,
        "template": tpl_key,
        "mode": T["mode"],
    }
