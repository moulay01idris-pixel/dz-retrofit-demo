"""
مُكوّن المنتدى العام (Community Forum) لمنصة DZ-RetroFit
يحتوي على:
1. طرح الأسئلة والنقاشات بين المخترعين والمهندسين.
2. إضافة ردود وتعليقات تفاعلية.
3. تخزين دائم في قاعدة البيانات SQLite.
"""

import streamlit as st
import sqlite3
import re
from datetime import datetime

DB_NAME = "dz_retrofit_v3.db"

# ── P1-6: سياسة نشر + حجب آلي للمعطيات الشخصية ──
FORUM_POLICY = (
    "**قواعد النشر (إلزامية):** لا تنشر رقم هاتفك ولا بريدك ولا رقم بطاقة تعريف أو أي معطيات "
    "شخصية تخصك أو تخص غيرك — المنتدى عام ويقرأه الجميع. لا اتهامات شخصية ولا محتوى مسيء. "
    "أي طلب تواصل تجاري يجري خارج المنتدى عبر المشرف. المنصة تحجب آلياً أرقام الهواتف "
    "والبريد وأرقام الهوية، ولها حق حذف أي موضوع يخالف ذلك."
)

_PATTERNS = (
    (re.compile(r"\b0[5-7]\d{8}\b"), "رقم هاتف جزائري"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "بريد إلكتروني"),
    (re.compile(r"\b\d{18}\b"), "رقم هوية من 18 رقماً"),
    (re.compile(r"\b(?:\d[ -]?){13,19}\b"), "سلسلة أرقام تشبه بطاقة دفع"),
)


def sensitive_hit(text: str):
    """يُرجع نوع المعطى الحسّاس إن وُجد، وإلا None (يُستعمل في الاختبار أيضاً)."""
    for pattern, label in _PATTERNS:
        if pattern.search(text or ""):
            return label
    return None


def init_forum_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS forum_posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            author TEXT,
            title TEXT,
            content TEXT,
            category TEXT,
            created_at TEXT
        )
    ''')
    c.execute('''
        CREATE TABLE IF NOT EXISTS forum_comments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            post_id INTEGER,
            commenter TEXT,
            comment_text TEXT,
            created_at TEXT,
            FOREIGN KEY(post_id) REFERENCES forum_posts(id)
        )
    ''')
    conn.commit()
    conn.close()

def render_community_forum():
    init_forum_db()
    st.markdown("## 💬 المنتدى العام للمنصة (Community Forum)")
    st.markdown("مساحة تفاعلية لتبادل الخبرات، طرح الأسئلة، ومناقشة المشاريع الهندسية والاختراعات.")
    with st.expander("📜 قواعد النشر — اقرأها قبل الكتابة", expanded=False):
        st.markdown(FORUM_POLICY)

    tab1, tab2 = st.tabs(["📢 المواضيع والنقاشات النشطة", "➕ طرح موضوع أو سؤال جديد"])

    with tab2:
        st.subheader("إنشاء موضوع جديد في المنتدى")
        with st.form("new_post_form"):
            author = st.text_input("اسمك / صفتك")
            title = st.text_input("عنوان الموضوع أو السؤال")
            category = st.selectbox("قسم النقاش", ["براءات الاختراع", "تمويل وشراكات", "هندسة وبناء", "ذكاء اصطناعي وتصميم", "استفسارات عامة"])
            content = st.text_area("تفاصيل الموضوع أو السؤال")
            submitted = st.form_submit_button("نشر الموضوع")
            if submitted and author and title and content:
                hit = sensitive_hit(f"{author}\n{title}\n{content}")
                if hit:
                    st.error(
                        f"⛔ لم يُنشر الموضوع: يبدو أنه يحتوي **{hit}**. "
                        "المنتدى عام — احذفه وأعد النشر بلا معطيات شخصية."
                    )
                else:
                    conn = sqlite3.connect(DB_NAME)
                    c = conn.cursor()
                    c.execute('''
                        INSERT INTO forum_posts (author, title, content, category, created_at)
                        VALUES (?, ?, ?, ?, ?)
                    ''', (author, title, content, category, datetime.now().strftime("%Y-%m-%d %H:%M")))
                    conn.commit()
                    conn.close()
                    st.success("تم نشر موضوعك في المنتدى بنجاح!")
            elif submitted:
                st.warning("الرجاء إكمال جميع الحقول المطلوبة.")

    with tab1:
        st.subheader("أحدث المواضيع والنقاشات")
        search_kw = st.text_input("بحث في المنتدى عن كلمة مفتاحية...")
        
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        if search_kw:
            c.execute("SELECT id, author, title, content, category, created_at FROM forum_posts WHERE title LIKE ? OR content LIKE ? ORDER BY id DESC", ('%' + search_kw + '%', '%' + search_kw + '%'))
        else:
            c.execute("SELECT id, author, title, content, category, created_at FROM forum_posts ORDER BY id DESC")
        posts = c.fetchall()
        
        if posts:
            for p in posts:
                with st.expander(f"📌 [{p[4]}] {p[2]} — (بواسطة: {p[1]} في {p[5]})"):
                    st.write(p[3])
                    st.markdown("---")
                    st.markdown("#### الردود والتعليقات:")
                    
                    c.execute("SELECT commenter, comment_text, created_at FROM forum_comments WHERE post_id = ? ORDER BY id ASC", (p[0],))
                    comments = c.fetchall()
                    if comments:
                        for cm in comments:
                            st.info(f"**{cm[0]}** ({cm[2]}):\n\n{cm[1]}")
                    else:
                        st.write("لا توجد ردود بعد. كن أول الردين!")
                    
                    with st.form(key=f"comment_form_{p[0]}"):
                        c_name = st.text_input("اسمك", key=f"c_name_{p[0]}")
                        c_text = st.text_area("أضف تعليقاً أو إجابة", key=f"c_text_{p[0]}")
                        c_submit = st.form_submit_button("إرسال الرد")
                        if c_submit and c_name and c_text:
                            hit = sensitive_hit(f"{c_name}\n{c_text}")
                            if hit:
                                st.error(
                                    f"⛔ لم يُنشر الرد: يحتوي **{hit}**. احذفه وأعد الإرسال."
                                )
                            else:
                                c.execute("INSERT INTO forum_comments (post_id, commenter, comment_text, created_at) VALUES (?, ?, ?, ?)", (p[0], c_name, c_text, datetime.now().strftime("%Y-%m-%d %H:%M")))
                                conn.commit()
                                st.success("تم إضافة ردك بنجاح!")
                                st.rerun()
        else:
            st.info("لا توجد مواضيع منشورة حالياً. كن أول من ينشر موضوعاً!")
        conn.close()
