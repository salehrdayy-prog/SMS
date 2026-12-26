# SALEH SECURITY LAB

A responsive Persian RTL security-lab dashboard with a **mock OTP simulator** and Python/browser diagnostics.

## Safety boundary
This project generates and verifies demo OTP codes only. It does not send SMS, call third-party login endpoints, or automate OTP requests. `module_placeholder.py` is intentionally inert.

## Files
All project files are in the repository root:
- `app.py`: Flask backend and demo APIs
- `index.html`, `style.css`, `app.js`: single-page dashboard with independent sections
- `debugger.py`: Python environment diagnostics
- `module_placeholder.py`: inert extension placeholder

## Run locally
Python 3.10+ is recommended.

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux / Termux:
source .venv/bin/activate

pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5000`.

Run Python diagnostics:
```bash
python debugger.py
```

## Deploy on Render
1. Push all files in this folder to the root of a GitHub repository.
2. Create a new Render Web Service and connect the repository.
3. Build command: `pip install -r requirements.txt`
4. Start command: `gunicorn app:app`
5. Add environment variable `SECRET_KEY` with a long random value.
6. Keep `COOKIE_SECURE=1` for HTTPS hosting.

## Notes
- OTP codes expire after 180 seconds.
- Per test ID and demo service, the simulator allows at most 5 code generations per 60 seconds.
- Current event history is held in memory; server error details are written to `logs/app.log`.
- Do not commit `.env` or secrets to GitHub.
- The built-in debugger avoids displaying environment variables, cookies, tokens, or passwords.
