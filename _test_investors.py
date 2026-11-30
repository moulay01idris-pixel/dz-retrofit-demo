# اختبار وظيفي لقسم المستثمرين — قاعدة بيانات مؤقتة (لا يمسّ بيانات المشروع)
import os
import tempfile
import traceback

import ui_investors_hub as h

h.DB_PATH = os.path.join(tempfile.mkdtemp(prefix="dz_inv_test_"), "test.db")
h.init_investors_db()

DATA = {
    "owner_name": "كريم", "owner_email": "karim@example.com", "owner_phone": "0550000000",
    "project_title": "نظام ترميم ذكي", "category": "بناء وترميم ذكي",
    "description": "منصة لتحويل صور الجدران المتضررة إلى مخططات ترميم مع تكلفة تقديرية.",
    "stage": "نموذج أولي", "customers": 800, "team_size": 3,
    "ip_status": "قيد الإيداع", "margin_pct": 35.0, "competition": "متوسطة",
    "unit_price": 25000.0, "units_per_month": 12.0,
    "funding_needed": 1500000.0, "consent": True,
}

ok, code, msg = h.create_project(DATA)
assert ok, msg
print("CODE:", code)

proj = h.get_project_by_code(code.lower())
assert proj, "access code lookup failed"
print("SCORE:", proj["score"], "/10  STATUS:", proj["review_status"])
assert proj["review_status"] == h.STATUS_PENDING
assert proj["is_published"] == 0
assert proj["monthly_profit"] > 0 and proj["annual_profit"] > 0

# السوق لا يعرض غير المعتمد
assert len(h.list_projects(review_status=h.STATUS_APPROVED, published_only=True)) == 0

# طلب ممول (مرتين: الثانية مرفوضة كتكرار)
ok1, m1 = h.add_investor_request(proj["id"], "ممول 1", "شركة أ", "inv@example.com", "0660", 1000000, "مهتم")
ok2, m2 = h.add_investor_request(proj["id"], "ممول 1", "شركة أ", "inv@example.com", "0660", 1000000, "مهتم")
print("REQ1:", ok1, m1)
print("REQ2 (تكرار):", ok2, m2)
assert ok1 is True and ok2 is False
assert len(h.list_requests(proj["id"])) == 1

# اعتماد بشري ثم ظهوره في السوق
h.set_review(proj["id"], "approve", "مراجع", "مقبول")
approved = h.list_projects(review_status=h.STATUS_APPROVED, published_only=True)
assert len(approved) == 1
print("APPROVED:", approved[0]["project_title"], approved[0]["score"])

# حدود التقييم: كل البنود صفرية لا تُنتج رقماً سلبياً أو > 10
low = h.score_project("فكرة مكتوبة", 10, 1, "لا شيء بعد", 5.0, "عالية")
high = h.score_project("جاهز للبيع", 9000, 4, "براءة مسجّلة", 50.0, "منخفضة")
print("LOW:", low["score"], "HIGH:", high["score"])
assert 0 <= low["score"] <= 10 and high["score"] == 10.0

print("ALL_TESTS_OK")
