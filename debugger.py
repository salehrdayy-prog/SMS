"""Safe diagnostic helpers for SALEH SECURITY LAB."""
from __future__ import annotations
import importlib.util
import platform
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def run_diagnostics() -> dict:
    """Return basic runtime and dependency diagnostics without exposing secrets."""
    checks = []
    checks.append({"name": "Python", "status": "OK", "detail": platform.python_version()})
    checks.append({"name": "Operating system", "status": "OK", "detail": platform.system()})
    checks.append({"name": "Project root", "status": "OK" if BASE_DIR.exists() else "ERROR", "detail": str(BASE_DIR)})
    for package in ("flask", "werkzeug"):
        installed = importlib.util.find_spec(package) is not None
        checks.append({"name": package, "status": "OK" if installed else "MISSING", "detail": "installed" if installed else "install dependencies"})
    return {"python_executable": Path(sys.executable).name, "checks": checks}


if __name__ == "__main__":
    import json
    print(json.dumps(run_diagnostics(), ensure_ascii=False, indent=2))
