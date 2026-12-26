"""
SALEH SECURITY LAB
Local + online Flask application.
Safe OTP simulator only: no real SMS delivery or third-party OTP requests.
"""
from __future__ import annotations

import logging
import os
import secrets
import time
import traceback
from collections import defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, jsonify, render_template, request, send_from_directory, session
from werkzeug.exceptions import HTTPException

BASE_DIR = Path(__file__).resolve().parent
LOG_DIR = BASE_DIR / "logs"
LOG_DIR.mkdir(exist_ok=True)

logging.basicConfig(
    filename=LOG_DIR / "app.log",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
logger = logging.getLogger("saleh_security_lab")

app = Flask(__name__, template_folder=str(BASE_DIR), static_folder=None)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "0") == "1",
    MAX_CONTENT_LENGTH=32 * 1024,
)

OTP_STORE = {}
EVENTS = deque(maxlen=150)
REQUESTS = defaultdict(deque)
OTP_TTL_SECONDS = 180
RATE_LIMIT = 5
RATE_WINDOW = 60


def add_event(level: str, message: str, category: str = "system") -> None:
    safe_message = str(message)[:240]
    EVENTS.appendleft({
        "time": datetime.now(timezone.utc).astimezone().strftime("%H:%M:%S"),
        "level": level,
        "message": safe_message,
        "category": category,
    })
    getattr(logger, "warning" if level == "warning" else "info")(safe_message)


def csrf_token() -> str:
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(24)
    return session["csrf_token"]


@app.context_processor
def inject_csrf():
    return {"csrf_token": csrf_token()}


@app.after_request
def security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self'; script-src 'self'; "
        "img-src 'self' data:; connect-src 'self'; object-src 'none'; "
        "base-uri 'self'; frame-ancestors 'none'"
    )
    return response


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/style.css")
def stylesheet():
    return send_from_directory(BASE_DIR, "style.css")


@app.get("/app.js")
def javascript():
    return send_from_directory(BASE_DIR, "app.js")


@app.get("/api/status")
def status():
    return jsonify({
        "ok": True,
        "application": "SALEH SECURITY LAB",
        "mode": "safe-simulator",
        "python": True,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })


def check_csrf():
    supplied = request.headers.get("X-CSRF-Token", "")
    expected = session.get("csrf_token", "")
    return bool(supplied and expected and secrets.compare_digest(supplied, expected))


@app.post("/api/otp/create")
def create_otp():
    if not check_csrf():
        return jsonify({"ok": False, "error": "درخواست معتبر نیست؛ صفحه را تازه‌سازی کنید."}), 403

    data = request.get_json(silent=True) or {}
    test_id = str(data.get("test_id", "")).strip().upper()
    service = str(data.get("service", "")).strip().lower()

    if not test_id.startswith("TEST-") or len(test_id) > 24:
        return jsonify({"ok": False, "error": "شناسه آزمایشی باید با TEST- شروع شود."}), 400
    if service not in {"shop-demo", "school-demo", "bank-demo", "social-demo"}:
        return jsonify({"ok": False, "error": "سرویس آزمایشی نامعتبر است."}), 400

    now = time.time()
    bucket = REQUESTS[(test_id, service)]
    while bucket and now - bucket[0] > RATE_WINDOW:
        bucket.popleft()
    if len(bucket) >= RATE_LIMIT:
        add_event("warning", f"محدودیت آزمایش برای {test_id}", "rate-limit")
        return jsonify({"ok": False, "error": "محدودیت آزمایش: کمی بعد دوباره تلاش کنید."}), 429
    bucket.append(now)

    code = f"{secrets.randbelow(1_000_000):06d}"
    OTP_STORE[(test_id, service)] = {"code": code, "expires": now + OTP_TTL_SECONDS}
    add_event("success", f"کد ساختگی برای {test_id} در {service} ساخته شد.", "otp")
    return jsonify({
        "ok": True,
        "test_id": test_id,
        "service": service,
        "demo_code": code,
        "expires_in": OTP_TTL_SECONDS,
        "notice": "این کد فقط داخل شبیه‌ساز است و پیامکی ارسال نشده است.",
    })


@app.post("/api/otp/verify")
def verify_otp():
    if not check_csrf():
        return jsonify({"ok": False, "error": "درخواست معتبر نیست؛ صفحه را تازه‌سازی کنید."}), 403

    data = request.get_json(silent=True) or {}
    test_id = str(data.get("test_id", "")).strip().upper()
    service = str(data.get("service", "")).strip().lower()
    code = str(data.get("code", "")).strip()
    record = OTP_STORE.get((test_id, service))

    if not record or time.time() > record["expires"]:
        return jsonify({"ok": False, "error": "کد وجود ندارد یا منقضی شده است."}), 400

    if not secrets.compare_digest(code, record["code"]):
        add_event("warning", f"کد نادرست برای {test_id}", "otp")
        return jsonify({"ok": False, "error": "کد واردشده صحیح نیست."}), 400

    OTP_STORE.pop((test_id, service), None)
    add_event("success", f"کد آزمایشی {test_id} تأیید شد.", "otp")
    return jsonify({"ok": True, "message": "کد آزمایشی با موفقیت تأیید شد."})


@app.get("/api/events")
def events():
    return jsonify({"ok": True, "events": list(EVENTS)})


@app.get("/api/debug")
def debug_status():
    return jsonify({
        "ok": True,
        "checks": [
            {"name": "Flask backend", "status": "OK"},
            {"name": "Python runtime", "status": "OK"},
            {"name": "Event logger", "status": "OK"},
            {"name": "OTP simulator", "status": "OK"},
            {"name": "External SMS delivery", "status": "DISABLED BY DESIGN"},
        ],
    })


@app.errorhandler(Exception)
def handle_exception(error):
    if isinstance(error, HTTPException):
        return error
    incident = secrets.token_hex(4)
    logger.error("Unhandled error %s\n%s", incident, traceback.format_exc())
    add_event("error", f"خطای داخلی؛ شناسه پیگیری {incident}", "debug")
    return jsonify({"ok": False, "error": "خطای داخلی رخ داد.", "incident": incident}), 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=False)
