
import os
import re
import hmac
import time
import secrets
import sqlite3
import hashlib
from datetime import datetime, timezone
from functools import wraps

from flask import Flask, render_template, request, jsonify, session, g, send_from_directory

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE = os.path.join(BASE_DIR, "lab.db")

SERVICES = {
    "shop-demo": "فروشگاه آزمایشی",
    "school-demo": "سامانه آموزشی آزمایشی",
    "bank-demo": "بانک شبیه‌سازی‌شده",
    "social-demo": "شبکه اجتماعی آزمایشی",
}

TEST_ID_RE = re.compile(r"^TEST-[0-9]{4}$")
CODE_TTL_SECONDS = 180
MAX_REQUESTS_PER_MINUTE = 3
MAX_REQUESTS_PER_HOUR = 10

app = Flask(
    __name__,
    template_folder=BASE_DIR,
    static_folder=None
)

app.config.update(
    SECRET_KEY=os.environ.get(
        "FLASK_SECRET_KEY",
        "CHANGE-THIS-SECRET-KEY-BEFORE-DEPLOYMENT"
    ),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "0") == "1",
    MAX_CONTENT_LENGTH=16 * 1024,
)


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(DATABASE)

    db.executescript("""
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            test_id TEXT NOT NULL,
            service_id TEXT NOT NULL,
            event_type TEXT NOT NULL,
            result TEXT NOT NULL,
            detail TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS otp_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at REAL NOT NULL,
            expires_at REAL NOT NULL,
            test_id TEXT NOT NULL,
            service_id TEXT NOT NULL,
            code_hash TEXT NOT NULL,
            consumed INTEGER NOT NULL DEFAULT 0
        );

        CREATE INDEX IF NOT EXISTS idx_events_created
        ON events(created_at);

        CREATE INDEX IF NOT EXISTS idx_otp_lookup
        ON otp_sessions(test_id, service_id, created_at);
    """)

    db.commit()
    db.close()


def log_event(test_id, service_id, event_type, result, detail):
    db = get_db()

    db.execute(
        """
        INSERT INTO events(
            created_at,
            test_id,
            service_id,
            event_type,
            result,
            detail
        )
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            utc_now(),
            test_id,
            service_id,
            event_type,
            result,
            detail[:180]
        )
    )

    db.commit()


def csrf_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        token = request.headers.get("X-CSRF-Token", "")
        expected = session.get("csrf_token", "")

        if not expected or not hmac.compare_digest(token, expected):
            return jsonify({
                "ok": False,
                "error": "درخواست معتبر نیست؛ صفحه را تازه‌سازی کنید."
            }), 403

        return fn(*args, **kwargs)

    return wrapper


def validate_payload(data):
    if not isinstance(data, dict):
        return None, None, "ساختار درخواست معتبر نیست."

    test_id = str(data.get("test_id", "")).strip().upper()
    service_id = str(data.get("service_id", "")).strip()

    if not TEST_ID_RE.fullmatch(test_id):
        return None, None, "شناسه باید در قالب TEST-0001 باشد."

    if service_id not in SERVICES:
        return None, None, "سرویس آزمایشی معتبر نیست."

    return test_id, service_id, None


def enforce_limits(test_id, service_id):
    now = time.time()
    db = get_db()

    minute_count = db.execute(
        """
        SELECT COUNT(*) FROM otp_sessions
        WHERE test_id=? AND service_id=? AND created_at>=?
        """,
        (test_id, service_id, now - 60)
    ).fetchone()[0]

    hour_count = db.execute(
        """
        SELECT COUNT(*) FROM otp_sessions
        WHERE test_id=? AND service_id=? AND created_at>=?
        """,
        (test_id, service_id, now - 3600)
    ).fetchone()[0]

    if minute_count >= MAX_REQUESTS_PER_MINUTE:
        return "حداکثر ۳ درخواست در هر دقیقه مجاز است."

    if hour_count >= MAX_REQUESTS_PER_HOUR:
        return "حداکثر ۱۰ درخواست در هر ساعت مجاز است."

    return None


@app.before_request
def ensure_csrf():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)


@app.after_request
def security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "style-src 'self'; "
        "script-src 'self'; "
        "img-src 'self' data:; "
        "connect-src 'self'; "
        "object-src 'none'; "
        "base-uri 'self'; "
        "frame-ancestors 'none'; "
        "form-action 'self'"
    )

    return response


@app.get("/")
def index():
    return render_template(
        "index.html",
        csrf_token=session["csrf_token"],
        services=SERVICES
    )


@app.get("/style.css")
def stylesheet():
    return send_from_directory(BASE_DIR, "style.css")


@app.get("/app.js")
def javascript():
    return send_from_directory(BASE_DIR, "app.js")


@app.get("/api/stats")
def stats():
    db = get_db()

    total = db.execute(
        "SELECT COUNT(*) FROM events"
    ).fetchone()[0]

    successful = db.execute(
        "SELECT COUNT(*) FROM events WHERE result='success'"
    ).fetchone()[0]

    failed = db.execute(
        "SELECT COUNT(*) FROM events WHERE result='failed'"
    ).fetchone()[0]

    active_codes = db.execute(
        """
        SELECT COUNT(*) FROM otp_sessions
        WHERE consumed=0 AND expires_at>?
        """,
        (time.time(),)
    ).fetchone()[0]

    recent = db.execute(
        """
        SELECT created_at, test_id, service_id,
        event_type, result, detail
        FROM events
        ORDER BY id DESC
        LIMIT 12
        """
    ).fetchall()

    return jsonify({
        "ok": True,
        "stats": {
            "total": total,
            "successful": successful,
            "failed": failed,
            "active_codes": active_codes
        },
        "recent": [dict(row) for row in recent],
        "services": SERVICES
    })


@app.post("/api/otp/request")
@csrf_required
def request_otp():
    data = request.get_json(silent=True) or {}

    test_id, service_id, error = validate_payload(data)

    if error:
        return jsonify({"ok": False, "error": error}), 400

    limit_error = enforce_limits(test_id, service_id)

    if limit_error:
        log_event(
            test_id,
            service_id,
            "OTP_REQUEST",
            "failed",
            "rate_limit"
        )

        return jsonify({
            "ok": False,
            "error": limit_error
        }), 429

    # فقط تولید کد آزمایشی؛ هیچ پیامکی ارسال نمی‌شود.
    code = f"{secrets.randbelow(1000000):06d}"

    code_hash = hashlib.sha256(
        code.encode("utf-8")
    ).hexdigest()

    now = time.time()
    db = get_db()

    db.execute(
        """
        UPDATE otp_sessions
        SET consumed=1
        WHERE test_id=? AND service_id=? AND consumed=0
        """,
        (test_id, service_id)
    )

    db.execute(
        """
        INSERT INTO otp_sessions(
            created_at,
            expires_at,
            test_id,
            service_id,
            code_hash
        )
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            now,
            now + CODE_TTL_SECONDS,
            test_id,
            service_id,
            code_hash
        )
    )

    db.commit()

    log_event(
        test_id,
        service_id,
        "OTP_REQUEST",
        "success",
        "simulated_only"
    )

    return jsonify({
        "ok": True,
        "message": "کد آزمایشی ساخته شد؛ پیامکی ارسال نشده است.",
        "demo_code": code,
        "expires_in": CODE_TTL_SECONDS
    })


@app.post("/api/otp/verify")
@csrf_required
def verify_otp():
    data = request.get_json(silent=True) or {}

    test_id, service_id, error = validate_payload(data)

    if error:
        return jsonify({"ok": False, "error": error}), 400

    code = str(data.get("code", "")).strip()

    if not re.fullmatch(r"[0-9]{6}", code):
        return jsonify({
            "ok": False,
            "error": "کد باید دقیقاً ۶ رقم باشد."
        }), 400

    db = get_db()

    row = db.execute(
        """
        SELECT id, code_hash, expires_at, consumed
        FROM otp_sessions
        WHERE test_id=? AND service_id=?
        ORDER BY id DESC
        LIMIT 1
        """,
        (test_id, service_id)
    ).fetchone()

    if (
        not row
        or row["consumed"]
        or row["expires_at"] < time.time()
    ):
        log_event(
            test_id,
            service_id,
            "OTP_VERIFY",
            "failed",
            "missing_expired_or_used"
        )

        return jsonify({
            "ok": False,
            "error": "کد وجود ندارد، منقضی شده یا قبلاً استفاده شده است."
        }), 400

    supplied_hash = hashlib.sha256(
        code.encode("utf-8")
    ).hexdigest()

    if not hmac.compare_digest(
        supplied_hash,
        row["code_hash"]
    ):
        log_event(
            test_id,
            service_id,
            "OTP_VERIFY",
            "failed",
            "incorrect_code"
        )

        return jsonify({
            "ok": False,
            "error": "کد واردشده صحیح نیست."
        }), 400

    db.execute(
        "UPDATE otp_sessions SET consumed=1 WHERE id=?",
        (row["id"],)
    )

    db.commit()

    log_event(
        test_id,
        service_id,
        "OTP_VERIFY",
        "success",
        "verified"
    )

    return jsonify({
        "ok": True,
        "message": "کد آزمایشی با موفقیت تأیید شد."
    })


@app.get("/api/events")
def events():
    db = get_db()

    rows = db.execute(
        """
        SELECT created_at, test_id, service_id,
        event_type, result, detail
        FROM events
        ORDER BY id DESC
        LIMIT 100
        """
    ).fetchall()

    return jsonify({
        "ok": True,
        "events": [dict(row) for row in rows]
    })


@app.post("/api/events/clear")
@csrf_required
def clear_events():
    db = get_db()

    db.execute("DELETE FROM events")
    db.execute("DELETE FROM otp_sessions")

    db.commit()

    return jsonify({
        "ok": True,
        "message": "گزارش‌های آزمایش پاک شدند."
    })


@app.errorhandler(413)
def too_large(error):
    return jsonify({
        "ok": False,
        "error": "حجم درخواست بیش از حد مجاز است."
    }), 413


@app.errorhandler(404)
def not_found(error):
    if request.path.startswith("/api/"):
        return jsonify({
            "ok": False,
            "error": "مسیر پیدا نشد."
        }), 404

    return "صفحه پیدا نشد.", 404


init_db()


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "5000")),
        debug=False
    )
