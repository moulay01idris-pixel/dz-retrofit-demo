# DZ-RetroFit v25.5 — Module 7: Free Notification Bridge
import os
import html
import requests
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart


def _env(key: str) -> str:
    """يقرأ المفتاح من البيئة ثم من ملف .env (كان الملف لا يُقرأ فتفشل الإشعارات بصمت)."""
    val = os.environ.get(key, "")
    if val:
        return val
    try:
        base = os.path.dirname(os.path.abspath(__file__))
        for env_path in (os.path.join(base, ".env"), ".env"):
            if os.path.exists(env_path):
                with open(env_path, "r", encoding="utf-8-sig") as f:
                    for line in f:
                        line = line.strip()
                        if line.startswith(key + "="):
                            return line.split("=", 1)[1].strip().strip('"').strip("'")
    except Exception:
        pass
    return ""


def send_telegram_message(message: str, bot_token: str = None, chat_id: str = None) -> bool:
    """إرسال إشعار عبر Telegram Bot (مجاني 100%)"""
    token = bot_token or _env("TELEGRAM_BOT_TOKEN")
    chat = chat_id or _env("TELEGRAM_CHAT_ID")
    if not token or not chat:
        return False
    try:
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        payload = {"chat_id": chat, "text": message, "parse_mode": "HTML"}
        resp = requests.post(url, json=payload, timeout=10)
        return resp.status_code == 200
    except Exception as e:
        print(f"Telegram error: {type(e).__name__}")
        return False

def send_email(subject: str, body: str, to_email: str,
               smtp_server: str = "smtp.gmail.com", smtp_port: int = 587) -> bool:
    """إرسال بريد إلكتروني (Gmail SMTP مجاني)"""
    sender = _env("EMAIL_SENDER")
    password = _env("EMAIL_PASSWORD")
    if not sender or not password:
        return False
    try:
        msg = MIMEMultipart()
        msg["From"] = sender
        msg["To"] = to_email
        msg["Subject"] = subject
        msg.attach(MIMEText(body, "html", "utf-8"))
        server = smtplib.SMTP(smtp_server, smtp_port, timeout=20)
        server.starttls()
        server.login(sender, password)
        server.send_message(msg)
        server.quit()
        return True
    except Exception as e:
        print(f"Email error: {type(e).__name__}")
        return False

def notify_new_order(order_id: int, client_name: str, product: str, bot_token: str = None, chat_id: str = None):
    """إشعار طلب جديد"""
    msg = f"""🚨 <b>طلب جديد في DZ-RetroFit!</b>\n\n📋 رقم الطلب: #{order_id:04d}\n👤 الزبون: {html.escape(str(client_name))}\n🔧 المنتج: {html.escape(str(product))}\n⏰ الوقت: الآن\n\n🔗 افتح المنصة للمراجعة."""
    return send_telegram_message(msg, bot_token, chat_id)

def notify_stage_change(order_id: int, stage_name: str, bot_token: str = None, chat_id: str = None):
    """إشعار تغيير مرحلة"""
    msg = f"""📊 <b>تحديث مرحلة الطلب</b>\n\n📋 رقم الطلب: #{order_id:04d}\n🔄 المرحلة الجديدة: {html.escape(str(stage_name))}\n⏰ الوقت: الآن"""
    return send_telegram_message(msg, bot_token, chat_id)

def setup_telegram_guide():
    """دليل إعداد Telegram Bot مجاني"""
    return """
    📱 **دليل إعداد Telegram Bot (مجاني 100%)**

    1. افتح Telegram وابحث عن **@BotFather**
    2. أرسل `/newbot` واتبع التعليمات
    3. احفظ **API Token** (يبدأ بـ `123456789:ABC...`)
    4. ابحث عن **@userinfobot** واحصل على **Chat ID**
    5. أضفهما في ملف `.env`:
    ```
    TELEGRAM_BOT_TOKEN=123456789:ABC...
    TELEGRAM_CHAT_ID=123456789
    ```
    """