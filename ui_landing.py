# -*- coding: utf-8 -*-
"""واجهة تقديم المنصة (Landing) — عرض وتنقل فقط.

قاعدة: هذا الملف لا يلمس منطق أي قسم ولا بياناته؛ يبني شاشة افتتاحية
تعرض هوية المنصة وبطاقات الأقسام وتنقل الزائر إليها.
"""
from __future__ import annotations

import os

import streamlit as st

DESCRIPTIONS = {
    "🎨 DZ-Image Studio": "من وصف عربي بسيط إلى صورة احترافية، مع بوابة جودة ترفض الصورة الضعيفة.",
    "🎨 3D Telepathy": "من صورة إلى مجسّم ثلاثي الأبعاد قابل للتصدير OBJ / STL / DXF.",
    "👤 بوابة الزبون": "سجّل دخولك، ارفع طلبك ومخططك، وتابِع مراحل التنفيذ حتى التسليم.",
    "🛒 DZ-Marketplace": "منتجات واختراعات جاهزة، وطلب تصنيع أو طلب مثيل من مصنع.",
    "🤖 مركز الذكاء الاصطناعي": "مساعد قانوني واقتصادي يفهم العربية ويساعدك في تأسيس اختراعك.",
    "💡 منصة المخترعين": "قوالب براءات وعقود وتسويق، وتوجيه لتجنّب التعدي على براءات مسجّلة.",
    "🤝 قسم الشركاء والممولين": "تقييم سري للمشروع من 10 مع توقعات ربح، ليراه الممولون ويتواصلوا.",
    "💬 المنتدى العام للمنصة": "مساحة أسئلة ونقاش وتبادل خبرات بين كل مستخدمي المنصة.",
    "🧑‍💼 مركز الاستشارات والخبراء": "احجز استشارة مع خبير معتمد في التقنية والقانون والاقتصاد.",
    "📊 دراسات المشاريع الكبرى": "دراسات جدوى وتقارير اقتصادية للمشاريع الكبيرة قبل الاستثمار.",
    "📐 تحويل صورة → AutoCAD": "مخطط صورة إلى ملف DXF قابل للتعديل، بمرجع قياس صريح.",
    "📐 CAD Viewer": "اعرض ملفات DXF وراجع الأبعاد قبل إرسالها إلى المصنع.",
}

SERVICES = [
    ("Gemini — الترجمة والذكاء", ("GOOGLE_GEMINI_API_KEY", "GOOGLE_API_KEY")),
    ("OpenRouter — نماذج إضافية", ("OPENROUTER_API_KEY",)),
    ("TokenRouter — بديل احتياطي", ("TOKENROUTER_API_KEY",)),
    ("Hugging Face — صور و3D مجاناً", ("HF_TOKEN",)),
    ("Groq — ردود سريعة", ("GROQ_API_KEY",)),
]


def _goto(label: str) -> None:
    st.session_state["nav"] = label


def _service_states() -> list[tuple[str, bool]]:
    return [(name, any(os.environ.get(k) for k in keys)) for name, keys in SERVICES]


def render_landing(pages: list[str]) -> None:
    """يرسم الصفحة الافتتاحية. pages = قائمة أقسام الشريط الجانبي الحقيقية."""
    st.markdown(
        """
<style>
  .dz-hero {
    text-align: center;
    padding: 42px 18px 30px 18px;
    border-radius: 22px;
    background:
      radial-gradient(900px 320px at 50% -10%, rgba(99,102,241,.30), transparent 65%),
      linear-gradient(180deg, rgba(17,24,39,.65), rgba(2,6,23,.15));
    border: 1px solid rgba(148,163,184,.16);
    margin-bottom: 26px;
  }
  .dz-hero h1 {
    font-size: 3.2rem;
    font-weight: 900;
    margin: 0 0 10px 0;
    letter-spacing: -1px;
    background: linear-gradient(90deg,#60A5FA 0%,#8B5CF6 48%,#F472B6 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
  }
  .dz-hero .lead { color: #E2E8F0; font-size: 1.18rem; margin: 0 0 6px 0; font-weight: 600; }
  .dz-hero .sub  { color: #94A3B8; font-size: 0.98rem; margin: 0; }
  .dz-chips { display: flex; gap: 10px; justify-content: center; flex-wrap: wrap; margin-top: 20px; }
  .dz-chip {
    background: rgba(148,163,184,.12);
    border: 1px solid rgba(148,163,184,.22);
    color: #CBD5E1;
    padding: 6px 14px;
    border-radius: 999px;
    font-size: 0.86rem;
  }
  .dz-card-title { font-size: 1.02rem; font-weight: 800; color: #F1F5F9; margin: 0 0 4px 0; }
  .dz-card-desc  { font-size: 0.88rem; color: #94A3B8; line-height: 1.6; margin: 0 0 6px 0; min-height: 3.1rem; }
  .dz-card-icon  { font-size: 1.7rem; margin-bottom: 2px; }
  .dz-steps { display: flex; gap: 14px; flex-wrap: wrap; margin: 8px 0 4px 0; }
  .dz-step {
    flex: 1 1 200px;
    background: rgba(59,130,246,.08);
    border: 1px solid rgba(59,130,246,.22);
    border-radius: 14px;
    padding: 12px 14px;
    color: #CBD5E1;
    font-size: 0.9rem;
  }
  .dz-step b { color: #93C5FD; display: block; margin-bottom: 4px; font-size: 0.95rem; }
</style>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        """
<div class="dz-hero">
  <h1>DZ-RETROFIT</h1>
  <p class="lead">من فكرة مكتوبة إلى منتج قابل للتصنيع</p>
  <p class="sub">المنصة الصناعية الذكية للمخترعين والصناعيين · حاضنة أعمال جامعة الجلفة — القرار 1275</p>
  <div class="dz-chips">
    <span class="dz-chip">🇩🇿 منصة جزائرية</span>
    <span class="dz-chip">🆓 مجانية في الأساس</span>
    <span class="dz-chip">🔒 لا تُرفع مخططاتك إلى السحابة</span>
    <span class="dz-chip">🧩 12 قسماً مترابطاً</span>
  </div>
</div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        """
<div class="dz-steps">
  <div class="dz-step"><b>① صف فكرتك</b>بالعربية كما تتحدث عادة — لا تحتاج مصطلحات تقنية.</div>
  <div class="dz-step"><b>② شاهد النتيجة</b>صورة، مخطط، أو مجسّم ثلاثي الأبعاد تراجعه بنفسك.</div>
  <div class="dz-step"><b>③ سلّم للمصنع</b>ملفات وأبعاداً وورقة مواصفات جاهزة للتنفيذ.</div>
</div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown("### اختر قسماً للبدء")
    st.caption("كل قسم يعمل مستقلاً — لكنها سلسلة واحدة تنتهي عند المصنع.")

    for start in range(0, len(pages), 3):
        row = pages[start : start + 3]
        cols = st.columns(len(row), gap="medium")
        for col, label in zip(cols, row):
            icon, _, name = label.partition(" ")
            desc = DESCRIPTIONS.get(label, "")
            with col:
                with st.container(border=True):
                    st.markdown(
                        f'<div class="dz-card-icon">{icon}</div>'
                        f'<div class="dz-card-title">{name}</div>'
                        f'<div class="dz-card-desc">{desc}</div>',
                        unsafe_allow_html=True,
                    )
                    st.button(
                        "افتح القسم ←",
                        key=f"landing_go_{name}",
                        on_click=_goto,
                        args=(label,),
                        use_container_width=True,
                    )

    states = _service_states()
    ready = sum(1 for _, ok in states if ok)
    with st.expander(f"🔌 حالة الخدمات — {ready} من {len(states)} مفعّلة", expanded=False):
        for name, ok in states:
            st.markdown(("✅ " if ok else "⚪ ") + name)
        if ready < len(states):
            st.caption(
                "الخدمة غير المفعّلة لا تُعطّل المنصة: كل قسم يعرض سبباً واضحاً بدل أن يتوقف صامتاً."
            )
