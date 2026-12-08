import base64
import hashlib
import hmac
import secrets
import smtplib
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

import jwt

from . import config, db


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    key = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return base64.b64encode(salt + key).decode()


def verify_password(password: str, stored: str) -> bool:
    raw = base64.b64decode(stored)
    key = hashlib.scrypt(password.encode(), salt=raw[:16], n=2**14, r=8, p=1)
    return hmac.compare_digest(key, raw[16:])


def keyed_hash(value: str) -> str:
    return hmac.new(config.JWT_SECRET.encode(), value.encode(), hashlib.sha256).hexdigest()


def create_session(user_id: int, remember: bool, user_agent: str, ip: str) -> str:
    sid = secrets.token_urlsafe(24)
    expires = datetime.now(timezone.utc) + (timedelta(days=30) if remember else timedelta(hours=12))
    db.insert("sessions", {"id": sid, "user_id": user_id, "user_agent": user_agent[:200], "ip": ip,
                           "expires_at": expires.isoformat()})
    return jwt.encode({"sub": str(user_id), "sid": sid, "exp": expires}, config.JWT_SECRET, algorithm="HS256")


def read_token(token: str):
    try:
        return jwt.decode(token, config.JWT_SECRET, algorithms=["HS256"], options={"require": ["exp", "sid", "sub"]})
    except jwt.PyJWTError:
        return None


# In-memory sliding window. Run one API process, or move this to Redis when scaling out.
_hits: dict = defaultdict(deque)


def allow(key: str, limit: int, seconds: int) -> bool:
    now = time.monotonic()
    hits = _hits[key]
    while hits and hits[0] <= now - seconds:
        hits.popleft()
    if len(hits) >= limit:
        return False
    hits.append(now)
    return True


def send_otp(email: str, code: str):
    if not config.SMTP_HOST:
        if config.ENV == "production":
            print("[email] SMTP_HOST is not set; password reset email was not sent", flush=True)
        else:
            print(f"[dev email] OTP for {email}: {code}", flush=True)
        return
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = "Your Campus Connect reset code", config.SMTP_FROM, email
    msg.set_content(f"Your code is {code}. It expires in {config.OTP_MINUTES} minutes.")
    with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=15) as smtp:
        smtp.starttls()
        if config.SMTP_USER:
            smtp.login(config.SMTP_USER, config.SMTP_PASSWORD)
        smtp.send_message(msg)
