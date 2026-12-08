"""Admin accounts: PBKDF2 password hashes and expiring bearer-token sessions stored in the database."""

import hashlib
import hmac
import secrets
from datetime import timedelta

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .models import AdminSession, AdminUser, utcnow

ITERATIONS = 260_000


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), ITERATIONS).hex()
    return f"pbkdf2_sha256${ITERATIONS}${salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, iterations, salt, digest = stored.split("$")
        check = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(iterations)).hex()
        return hmac.compare_digest(check, digest)
    except ValueError:
        return False


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_session(db: Session, admin: AdminUser) -> str:
    token = secrets.token_urlsafe(32)
    hours = get_settings().admin_session_hours
    db.query(AdminSession).filter(AdminSession.expires_at < utcnow()).delete()
    db.add(AdminSession(token_hash=_token_hash(token), admin_id=admin.id, expires_at=utcnow() + timedelta(hours=hours)))
    db.commit()
    return token


def end_session(db: Session, token: str) -> None:
    db.query(AdminSession).filter_by(token_hash=_token_hash(token)).delete()
    db.commit()


def bearer(authorization: str = Header(default="")) -> str:
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(401, "Please sign in.")
    return token


def current_admin(token: str = Depends(bearer), db: Session = Depends(get_db)) -> AdminUser:
    session = db.get(AdminSession, _token_hash(token))
    if not session or session.expires_at < utcnow():
        raise HTTPException(401, "Your session has expired. Please sign in again.")
    return session.admin


def ensure_first_admin(db: Session) -> None:
    if db.query(AdminUser).first():
        return
    s = get_settings()
    db.add(AdminUser(email=s.admin_email.lower(), name=s.admin_name, password_hash=hash_password(s.admin_password)))
    db.commit()
