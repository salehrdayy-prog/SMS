# SALEH OTP Security Lab

آزمایشگاه آموزشی آنلاین برای شبیه‌سازی چرخه OTP. این پروژه عمداً فقط در محیط ساختگی کار می‌کند.

## محدودیت‌های طراحی

- هیچ پیامک واقعی ارسال نمی‌شود.
- هیچ API یا سرویس بیرونی برای ارسال OTP فراخوانی نمی‌شود.
- شماره تلفن دریافت یا ذخیره نمی‌شود.
- تنها شناسه‌های آزمایشی مانند `TEST-0001` پذیرفته می‌شوند.
- سرویس‌ها صرفاً نام‌های ساختگی داخل برنامه هستند.
- کد نمایشی برای تمرین در رابط کاربری نشان داده می‌شود؛ در سامانه واقعی نباید کد OTP در پاسخ API برگردانده شود.

## فناوری‌ها

- Frontend: HTML, CSS, JavaScript
- Backend: Python + Flask
- Database: SQLite
- Deployment: Gunicorn

## اجرای محلی

Python 3.10 یا جدیدتر نصب باشد.

```bash
python -m venv .venv
```

فعال‌سازی محیط مجازی:

Windows:
```bash
.venv\Scripts\activate
```

Linux / macOS / Termux:
```bash
source .venv/bin/activate
```

نصب وابستگی‌ها:

```bash
pip install -r requirements.txt
```

ساخت کلید امن:

Linux / macOS / Termux:
```bash
export FLASK_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
```

Windows PowerShell:
```powershell
$env:FLASK_SECRET_KEY = python -c "import secrets; print(secrets.token_hex(32))"
```

اجرای برنامه:

```bash
python app.py
```

سپس در مرورگر باز کن:

`http://127.0.0.1:5000`

## انتشار آنلاین روی Render

1. کل پروژه را در یک مخزن GitHub قرار بده.
2. در Render یک Web Service جدید بساز و مخزن را متصل کن.
3. Runtime را Python انتخاب کن.
4. Build Command:
   `pip install -r requirements.txt`
5. Start Command:
   `gunicorn app:app --workers 2 --bind 0.0.0.0:$PORT`
6. در Environment Variables مقدار `FLASK_SECRET_KEY` را با یک مقدار تصادفی طولانی تنظیم کن.
7. مقدار `COOKIE_SECURE` را `1` قرار بده.
8. Deploy را اجرا کن.

## نکته مهم درباره پایگاه داده

SQLite برای نسخه آموزشی و نمونه اولیه مناسب است. در استقرار چندنمونه‌ای یا استفاده جدی، از PostgreSQL استفاده کن و ذخیره‌سازی ماندگار را فعال نگه دار. فایل `lab.db` در `.gitignore` قرار دارد و نباید به GitHub فرستاده شود.

## مسیرهای API

- `GET /api/stats` آمار داشبورد
- `GET /api/events` رویدادهای اخیر
- `POST /api/otp/request` ساخت کد آزمایشی
- `POST /api/otp/verify` تأیید کد آزمایشی
- `POST /api/events/clear` پاک‌کردن داده‌های آزمایش

درخواست‌های POST به توکن CSRF موجود در صفحه نیاز دارند.

## آزمون دستی

1. صفحه را باز کن.
2. شناسه `TEST-0001` را نگه دار.
3. یک سرویس آزمایشی انتخاب کن.
4. «ساخت کد آزمایشی» را بزن.
5. کد شش‌رقمی نمایشی را در بخش تأیید وارد کن.
6. بار دیگر همان کد را تأیید کن؛ باید رد شود چون یک‌بارمصرف است.
7. چند بار درخواست بساز تا محدودیت نرخ را مشاهده کنی.

## ساختار فایل‌ها

```text
saleh_otp_security_lab/
├── app.py
├── requirements.txt
├── Procfile
├── runtime.txt
├── .env.example
├── .gitignore
├── README.md
├── templates/
│   └── index.html
└── static/
    ├── css/
    │   └── style.css
    └── js/
        └── app.js
```
