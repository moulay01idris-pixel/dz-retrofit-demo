# DZ-RetroFit v25.5 — Module 0: Sovereign SQLite Database Engine (+ الحجوزات + عروض الأسعار)
# Save as: database_dz_v3.py

import sqlite3
import os
from datetime import datetime
from typing import List, Dict, Optional

DB_PATH = os.path.join(os.path.expanduser("~"), "Desktop", "karami_vault_files", "dz_retrofit_v20.db")
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_conn()
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            token INTEGER NOT NULL,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            price INTEGER NOT NULL,
            qty INTEGER NOT NULL DEFAULT 1,
            image_path TEXT,
            description TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_name TEXT NOT NULL,
            client_phone TEXT,
            client_email TEXT,
            client_address TEXT,
            request_type TEXT DEFAULT 'custom',
            description TEXT,
            cad_path TEXT,
            receipt_path TEXT,
            quotation_sent INTEGER DEFAULT 0,
            quotation_approved INTEGER DEFAULT 0,
            quotation_amount REAL,
            status TEXT DEFAULT 'received',
            stage INTEGER DEFAULT 0,
            stage_labels TEXT DEFAULT 'طلب مستلم|عرض سعر|موافقة الزبون|فحص INAPI|تعديل هندسي|تصنيع|جودة|تسليم',
            assigned_workshop TEXT,
            assigned_factory TEXT,
            patent_status TEXT DEFAULT 'not_applicable',
            patent_application_path TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS order_timeline (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            stage INTEGER NOT NULL,
            stage_name TEXT NOT NULL,
            note TEXT,
            timestamp TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (order_id) REFERENCES orders(id)
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS inventors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT,
            phone TEXT,
            specialty TEXT,
            bio TEXT,
            project_title TEXT,
            project_description TEXT,
            patent_needed INTEGER DEFAULT 0,
            prototype_needed INTEGER DEFAULT 0,
            status TEXT DEFAULT 'pending',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS chat_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            model TEXT DEFAULT 'unknown',
            context TEXT DEFAULT 'general',
            timestamp TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS financial_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER,
            revenue REAL NOT NULL,
            material_cost REAL NOT NULL,
            labor_cost REAL NOT NULL,
            overhead REAL DEFAULT 0,
            tax_ifu REAL NOT NULL,
            net_profit REAL NOT NULL,
            my_commission REAL DEFAULT 0,
            qty INTEGER NOT NULL,
            recorded_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS loyalty (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_name TEXT NOT NULL,
            client_phone TEXT,
            points INTEGER DEFAULT 0,
            tier TEXT DEFAULT 'bronze',
            total_spent REAL DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS inapi_searches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            query TEXT NOT NULL,
            results_count INTEGER DEFAULT 0,
            similar_found INTEGER DEFAULT 0,
            search_date TEXT DEFAULT CURRENT_TIMESTAMP,
            order_id INTEGER
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS smart_contracts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            contract_text TEXT NOT NULL,
            ip_owner TEXT NOT NULL,
            manufacturer TEXT,
            commission_rate REAL DEFAULT 0.15,
            signed_by_client INTEGER DEFAULT 0,
            signed_by_karami INTEGER DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS models_3d (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            task_id TEXT,
            image_path TEXT,
            model_url TEXT,
            stl_url TEXT,
            preview_url TEXT,
            status TEXT DEFAULT 'processing',
            cost_usd REAL DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS generated_modules (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            request TEXT,
            code_preview TEXT,
            filepath TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)


    c.execute("""
        CREATE TABLE IF NOT EXISTS patent_checks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            inventor_id INTEGER NOT NULL,
            query TEXT NOT NULL,
            risk_level TEXT,
            best_similarity REAL DEFAULT 0,
            results_count INTEGER DEFAULT 0,
            results_json TEXT,
            merit_score INTEGER DEFAULT 0,
            merit_grade TEXT,
            merit_breakdown TEXT,
            legal_report TEXT,
            patent_doc_html TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS reservations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL,
            product_name TEXT NOT NULL,
            client_name TEXT NOT NULL,
            client_phone TEXT NOT NULL,
            qty INTEGER NOT NULL DEFAULT 1,
            unit_price INTEGER NOT NULL DEFAULT 0,
            note TEXT,
            status TEXT DEFAULT 'pending',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (product_id) REFERENCES products(id)
        )
    """)

    conn.commit()
    conn.close()

def add_patent_check(inventor_id, query, risk_level, best_similarity, results_count,
                     results_json, merit_score, merit_grade, merit_breakdown,
                     legal_report, patent_doc_html) -> int:
    conn = get_conn()
    c = conn.cursor()
    c.execute("""
        INSERT INTO patent_checks (inventor_id, query, risk_level, best_similarity,
            results_count, results_json, merit_score, merit_grade, merit_breakdown,
            legal_report, patent_doc_html)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (inventor_id, query, risk_level, best_similarity, results_count,
          results_json, merit_score, merit_grade, merit_breakdown,
          legal_report, patent_doc_html))
    last_id = c.lastrowid
    conn.commit()
    conn.close()
    return last_id

def get_patent_checks(inventor_id=None) -> List[Dict]:
    conn = get_conn()
    c = conn.cursor()
    if inventor_id is None:
        c.execute("SELECT * FROM patent_checks ORDER BY created_at DESC, id DESC")
    else:
        c.execute("SELECT * FROM patent_checks WHERE inventor_id = ? ORDER BY created_at DESC, id DESC", (inventor_id,))
    rows = [dict(row) for row in c.fetchall()]
    conn.close()
    return rows

def get_latest_patent_check(inventor_id: int) -> Optional[Dict]:
    checks = get_patent_checks(inventor_id)
    return checks[0] if checks else None


def add_product(token, name, category, price, qty, image_path="", description="") -> int:
    conn = get_conn()
    c = conn.cursor()
    c.execute("INSERT INTO products (token, name, category, price, qty, image_path, description) VALUES (?, ?, ?, ?, ?, ?, ?)",
              (token, name, category, price, qty, image_path, description))
    last_id = c.lastrowid
    conn.commit()
    conn.close()
    return last_id

def get_products(category="all") -> List[Dict]:
    conn = get_conn()
    c = conn.cursor()
    if category in ("all", "كل الفئات السيادية"):
        c.execute("SELECT * FROM products ORDER BY created_at DESC, id DESC")
    else:
        c.execute("SELECT * FROM products WHERE category = ? ORDER BY created_at DESC, id DESC", (category,))
    rows = [dict(row) for row in c.fetchall()]
    conn.close()
    return rows

def delete_product(product_id: int):
    conn = get_conn()
    c = conn.cursor()
    c.execute("DELETE FROM products WHERE id = ?", (product_id,))
    conn.commit()
    conn.close()

def add_order(client_name, client_phone, client_email, client_address, request_type, description, cad_path="", receipt_path="") -> int:
    conn = get_conn()
    c = conn.cursor()
    c.execute("""
        INSERT INTO orders (client_name, client_phone, client_email, client_address, request_type, description, cad_path, receipt_path)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (client_name, client_phone, client_email, client_address, request_type, description, cad_path, receipt_path))
    order_id = c.lastrowid
    c.execute("INSERT INTO order_timeline (order_id, stage, stage_name, note) VALUES (?, ?, ?, ?)",
              (order_id, 0, "طلب مستلم", f"تم استلام طلب من {client_name}"))
    conn.commit()
    conn.close()
    return order_id

def get_orders(status="all") -> List[Dict]:
    conn = get_conn()
    c = conn.cursor()
    if status == "all":
        c.execute("SELECT * FROM orders ORDER BY created_at DESC, id DESC")
    else:
        c.execute("SELECT * FROM orders WHERE status = ? ORDER BY created_at DESC, id DESC", (status,))
    rows = [dict(row) for row in c.fetchall()]
    conn.close()
    return rows

def update_order_status(order_id: int, new_status: str, new_stage: int, note: str = ""):
    conn = get_conn()
    c = conn.cursor()
    c.execute("UPDATE orders SET status = ?, stage = ?, updated_at = ? WHERE id = ?",
              (new_status, new_stage, datetime.now().isoformat(), order_id))
    stage_labels = ["طلب مستلم", "عرض سعر", "موافقة الزبون", "فحص INAPI", "تعديل هندسي", "تصنيع", "جودة", "تسليم"]
    stage_name = stage_labels[new_stage] if new_stage < len(stage_labels) else "مرحلة جديدة"
    c.execute("INSERT INTO order_timeline (order_id, stage, stage_name, note) VALUES (?, ?, ?, ?)",
              (order_id, new_stage, stage_name, note))
    conn.commit()
    conn.close()

def get_order_timeline(order_id: int) -> List[Dict]:
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM order_timeline WHERE order_id = ? ORDER BY timestamp", (order_id,))
    rows = [dict(row) for row in c.fetchall()]
    conn.close()
    return rows

def add_inventor(full_name, email, phone, specialty, bio, project_title, project_description, patent_needed=0, prototype_needed=0) -> int:
    conn = get_conn()
    c = conn.cursor()
    c.execute("""
        INSERT INTO inventors (full_name, email, phone, specialty, bio, project_title, project_description, patent_needed, prototype_needed)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (full_name, email, phone, specialty, bio, project_title, project_description, patent_needed, prototype_needed))
    last_id = c.lastrowid
    conn.commit()
    conn.close()
    return last_id

def get_inventors(status="all") -> List[Dict]:
    conn = get_conn()
    c = conn.cursor()
    if status == "all":
        c.execute("SELECT * FROM inventors ORDER BY created_at DESC, id DESC")
    else:
        c.execute("SELECT * FROM inventors WHERE status = ? ORDER BY created_at DESC, id DESC", (status,))
    rows = [dict(row) for row in c.fetchall()]
    conn.close()
    return rows

def update_inventor_status(inventor_id: int, new_status: str):
    conn = get_conn()
    c = conn.cursor()
    c.execute("UPDATE inventors SET status = ? WHERE id = ?", (new_status, inventor_id))
    conn.commit()
    conn.close()

def add_chat_message(role, content, model="unknown", context="general"):
    conn = get_conn()
    c = conn.cursor()
    c.execute("INSERT INTO chat_history (role, content, model, context) VALUES (?, ?, ?, ?)",
              (role, content, model, context))
    conn.commit()
    conn.close()

def get_chat_history(limit=50, context="general") -> List[Dict]:
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM chat_history WHERE context = ? ORDER BY timestamp DESC LIMIT ?", (context, limit))
    rows = [dict(row) for row in c.fetchall()]
    conn.close()
    return list(reversed(rows))

def add_financial_record(order_id, revenue, material_cost, labor_cost, overhead, tax_ifu, net_profit, my_commission, qty):
    conn = get_conn()
    c = conn.cursor()
    c.execute("""
        INSERT INTO financial_records (order_id, revenue, material_cost, labor_cost, overhead, tax_ifu, net_profit, my_commission, qty)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (order_id, revenue, material_cost, labor_cost, overhead, tax_ifu, net_profit, my_commission, qty))
    conn.commit()
    conn.close()

def get_financial_summary() -> Dict:
    conn = get_conn()
    c = conn.cursor()
    c.execute("""
        SELECT SUM(revenue) as total_revenue, SUM(tax_ifu) as total_tax, 
               SUM(net_profit) as total_profit, SUM(my_commission) as total_commission,
               COUNT(*) as total_records FROM financial_records
    """)
    row = dict(c.fetchone())
    conn.close()
    return row

def get_or_create_loyalty(client_name, client_phone):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM loyalty WHERE client_name = ? AND client_phone = ?", (client_name, client_phone))
    row = c.fetchone()
    if row:
        conn.close()
        return dict(row)
    c.execute("INSERT INTO loyalty (client_name, client_phone) VALUES (?, ?)", (client_name, client_phone))
    conn.commit()
    c.execute("SELECT * FROM loyalty WHERE id = ?", (c.lastrowid,))
    result = dict(c.fetchone())
    conn.close()
    return result

def add_loyalty_points(client_name, client_phone, points, amount_spent):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM loyalty WHERE client_name = ? AND client_phone = ?", (client_name, client_phone))
    row = c.fetchone()
    if row:
        new_points = row["points"] + points
        new_spent = row["total_spent"] + amount_spent
        tier = "bronze"
        if new_points >= 5000: tier = "platinum"
        elif new_points >= 2000: tier = "gold"
        elif new_points >= 500: tier = "silver"
        c.execute("UPDATE loyalty SET points = ?, total_spent = ?, tier = ? WHERE id = ?",
                  (new_points, new_spent, tier, row["id"]))
    conn.commit()
    conn.close()

def add_inapi_search(query, results_count, similar_found, order_id=None):
    conn = get_conn()
    c = conn.cursor()
    c.execute("INSERT INTO inapi_searches (query, results_count, similar_found, order_id) VALUES (?, ?, ?, ?)",
              (query, results_count, similar_found, order_id))
    conn.commit()
    conn.close()

def get_inapi_history() -> List[Dict]:
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM inapi_searches ORDER BY search_date DESC LIMIT 50")
    rows = [dict(row) for row in c.fetchall()]
    conn.close()
    return rows

def add_smart_contract(order_id, contract_text, ip_owner, manufacturer, commission_rate=0.15):
    conn = get_conn()
    c = conn.cursor()
    c.execute("""
        INSERT INTO smart_contracts (order_id, contract_text, ip_owner, manufacturer, commission_rate)
        VALUES (?, ?, ?, ?, ?)
    """, (order_id, contract_text, ip_owner, manufacturer, commission_rate))
    conn.commit()
    conn.close()

def get_smart_contract(order_id: int) -> Optional[Dict]:
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM smart_contracts WHERE order_id = ? ORDER BY created_at DESC LIMIT 1", (order_id,))
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None

def get_stats() -> Dict:
    conn = get_conn()
    c = conn.cursor()
    stats = {}
    for table in ["products", "orders", "inventors", "chat_history", "financial_records", "loyalty", "inapi_searches", "models_3d", "generated_modules", "reservations"]:
        try:
            c.execute(f"SELECT COUNT(*) as cnt FROM {table}")
            stats[table] = c.fetchone()["cnt"]
        except:
            stats[table] = 0
    conn.close()
    return stats


# ══════════════════════════════════════════════════════════════
#  جديد v25.5 — طلب واحد + عرض السعر + الحجوزات
# ══════════════════════════════════════════════════════════════

def get_order(order_id: int) -> Optional[Dict]:
    """يجلب طلباً واحداً بدل تحميل كل الطلبات."""
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM orders WHERE id = ?", (order_id,))
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None


def save_quotation(order_id: int, amount: float, note: str = "") -> bool:
    """يحفظ عرض السعر في الطلب ويسجله في سجل المراحل (ويراه الزبون عند التتبع)."""
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT stage FROM orders WHERE id = ?", (order_id,))
    row = c.fetchone()
    if not row:
        conn.close()
        return False
    new_stage = max(row["stage"] or 0, 1)
    c.execute("""
        UPDATE orders SET quotation_sent = 1, quotation_amount = ?, status = 'quoted',
               stage = ?, updated_at = ? WHERE id = ?
    """, (float(amount), new_stage, datetime.now().isoformat(), order_id))
    c.execute("INSERT INTO order_timeline (order_id, stage, stage_name, note) VALUES (?, ?, ?, ?)",
              (order_id, 1, "عرض سعر", note or f"تم إرسال عرض سعر بقيمة {float(amount):,.0f} دج"))
    conn.commit()
    conn.close()
    return True


def reserve_product(product_id: int, client_name: str, client_phone: str,
                    qty: int = 1, note: str = "") -> Dict:
    """
    يحجز منتجاً: يتحقق من المخزون، ينقص الكمية، ويحفظ الحجز — كل ذلك دفعة واحدة.
    يعيد {"ok": True, "reservation_id": .., "total": ..} أو {"ok": False, "error": ".."}
    """
    qty = int(qty)
    if qty < 1:
        return {"ok": False, "error": "الكمية يجب أن تكون 1 على الأقل"}
    conn = get_conn()
    try:
        c = conn.cursor()
        c.execute("BEGIN IMMEDIATE")
        c.execute("SELECT * FROM products WHERE id = ?", (product_id,))
        prod = c.fetchone()
        if not prod:
            conn.rollback()
            return {"ok": False, "error": "المنتج غير موجود (ربما حُذف)"}
        if prod["qty"] < qty:
            conn.rollback()
            return {"ok": False, "error": f"الكمية المتوفرة {prod['qty']} فقط"}
        c.execute("UPDATE products SET qty = qty - ? WHERE id = ?", (qty, product_id))
        c.execute("""
            INSERT INTO reservations (product_id, product_name, client_name, client_phone,
                                      qty, unit_price, note)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (product_id, prod["name"], client_name, client_phone, qty, prod["price"], note))
        rid = c.lastrowid
        conn.commit()
        return {"ok": True, "reservation_id": rid, "product_name": prod["name"],
                "total": prod["price"] * qty}
    except Exception as e:
        try:
            conn.rollback()
        except Exception:
            pass
        return {"ok": False, "error": f"خطأ في قاعدة البيانات: {type(e).__name__}"}
    finally:
        conn.close()


def get_reservations(status: str = "all") -> List[Dict]:
    conn = get_conn()
    c = conn.cursor()
    if status == "all":
        c.execute("SELECT * FROM reservations ORDER BY created_at DESC, id DESC")
    else:
        c.execute("SELECT * FROM reservations WHERE status = ? ORDER BY created_at DESC, id DESC", (status,))
    rows = [dict(row) for row in c.fetchall()]
    conn.close()
    return rows


def update_reservation_status(reservation_id: int, new_status: str) -> bool:
    """يغيّر حالة الحجز. عند الإلغاء تعود الكمية إلى المخزون. الحجز الملغى لا يُعاد تفعيله."""
    conn = get_conn()
    try:
        c = conn.cursor()
        c.execute("BEGIN IMMEDIATE")
        c.execute("SELECT * FROM reservations WHERE id = ?", (reservation_id,))
        r = c.fetchone()
        if not r or r["status"] == "cancelled" or r["status"] == new_status:
            conn.rollback()
            return False
        if new_status == "cancelled":
            c.execute("UPDATE products SET qty = qty + ? WHERE id = ?", (r["qty"], r["product_id"]))
        c.execute("UPDATE reservations SET status = ? WHERE id = ?", (new_status, reservation_id))
        conn.commit()
        return True
    except Exception:
        try:
            conn.rollback()
        except Exception:
            pass
        return False
    finally:
        conn.close()
