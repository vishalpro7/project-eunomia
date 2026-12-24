import base64
import hashlib
import hmac
import time

from fastapi import Header, HTTPException

from .config import (
    ADMIN_PASSWORD,
    ADMIN_USERNAME,
    AUTH_SECRET,
    TEACHER_PASSWORD,
    TEACHER_USERNAME,
)


def verify_admin(username: str, password: str) -> bool:
    return hmac.compare_digest(username, ADMIN_USERNAME) and hmac.compare_digest(password, ADMIN_PASSWORD)


def verify_teacher(username: str, password: str) -> bool:
    return hmac.compare_digest(username, TEACHER_USERNAME) and hmac.compare_digest(password, TEACHER_PASSWORD)


def create_admin_token() -> str:
    expiry = int(time.time()) + 12 * 60 * 60
    payload = f"admin:{expiry}"
    signature = hmac.new(AUTH_SECRET.encode(), payload.encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(payload.encode()).decode().rstrip("=") + "." + base64.urlsafe_b64encode(signature).decode().rstrip("=")


def create_role_token(role: str) -> str:
    expiry = int(time.time()) + 12 * 60 * 60
    payload = f"{role}:{expiry}"
    signature = hmac.new(AUTH_SECRET.encode(), payload.encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(payload.encode()).decode().rstrip("=") + "." + base64.urlsafe_b64encode(signature).decode().rstrip("=")


def require_admin(authorization: str = Header(default="")) -> str:
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Authentication required.")
    token = authorization.removeprefix("Bearer ").strip()
    try:
        payload_part, signature_part = token.split(".", 1)
        payload = base64.urlsafe_b64decode(payload_part + "=" * (-len(payload_part) % 4))
        signature = base64.urlsafe_b64decode(signature_part + "=" * (-len(signature_part) % 4))
        expected = hmac.new(AUTH_SECRET.encode(), payload, hashlib.sha256).digest()
        if not hmac.compare_digest(signature, expected):
            raise ValueError
        role, expiry = payload.decode().split(":", 1)
        if role != "admin" or int(expiry) < int(time.time()):
            raise ValueError
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired session.")
    return "admin"
