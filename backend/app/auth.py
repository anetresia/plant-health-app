import os
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.person import Person

bearer = HTTPBearer(auto_error=False)


def secret():
    value = os.environ.get("JWT_SECRET", "")
    if len(value.encode()) < 32:
        raise HTTPException(503, "Authentication is not configured.")
    return value


def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt),
                            n=32768, r=8, p=3, maxmem=64 * 1024 * 1024)
    return f"{salt}:{digest.hex()}"


def token_for(person):
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": str(person.id), "iat": now,
                       "exp": now + timedelta(minutes=30),
                       "iss": "plantcare", "aud": "plantcare-web"},
                      secret(), algorithm="HS256")


def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
                 db: Session = Depends(get_db)):
    if credentials:
        try:
            claims = jwt.decode(credentials.credentials, secret(), algorithms=["HS256"],
                                issuer="plantcare", audience="plantcare-web",
                                options={"require": ["sub", "iat", "exp"]})
            person = db.get(Person, int(claims["sub"]))
            if person and person.password_hash:
                return person
        except (jwt.InvalidTokenError, ValueError):
            pass
    raise HTTPException(401, "Please sign in.", headers={"WWW-Authenticate": "Bearer"})
