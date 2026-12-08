"""Settings come from environment variables (see .env.example). A .env file is read if present."""
import os
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
_env = BASE / ".env"
if _env.exists():
    for line in _env.read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())

ENV = os.getenv("APP_ENV", "development")
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://localhost/campus_connect")
JWT_SECRET = os.getenv("JWT_SECRET", "dev-only-secret-change-me-0123456789abcdef")
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", BASE / "uploads"))
MAX_UPLOAD = int(os.getenv("MAX_UPLOAD_MB", "10")) * 1024 * 1024
OTP_MINUTES = int(os.getenv("OTP_MINUTES", "10"))
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM = os.getenv("SMTP_FROM", "no-reply@campusconnect.local")
JUDGE0_URL = os.getenv("JUDGE0_URL", "").rstrip("/")
JUDGE0_KEY = os.getenv("JUDGE0_KEY", "")
FRONTEND_DIST = Path(os.getenv("FRONTEND_DIST", BASE.parent / "frontend" / "dist"))

if ENV == "production" and (JWT_SECRET.startswith("dev-only") or len(JWT_SECRET) < 32):
    raise RuntimeError("Set a strong JWT_SECRET (32+ characters) in production")
