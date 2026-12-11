"""Password hashing (PBKDF2), JWT sessions, role checks and a simple login throttle."""
import hashlib
import hmac
import secrets
import time

import jwt
from fastapi import Depends, Header, HTTPException

from . import config, db

ITERATIONS = 600_000
_failures: dict[str, list[float]] = {}


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    key = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)
    return f"{salt.hex()}${key.hex()}"


def check_password(password: str, stored: str) -> bool:
    salt, key = stored.split("$")
    test = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), ITERATIONS)
    return hmac.compare_digest(test.hex(), key)


def throttle(username: str) -> None:
    recent = [t for t in _failures.get(username, []) if time.time() - t < 300]
    _failures[username] = recent
    if len(recent) >= 5:
        raise HTTPException(429, "Too many failed sign-ins. Try again in 5 minutes.")


def record_failure(username: str) -> None:
    _failures.setdefault(username, []).append(time.time())


def clear_failures(username: str) -> None:
    _failures.pop(username, None)


def make_token(user: dict) -> str:
    payload = {"sub": user["username"], "exp": int(time.time()) + 8 * 3600}
    return jwt.encode(payload, config.jwt_secret(), algorithm="HS256")


def current_user(authorization: str = Header(default="")) -> dict:
    try:
        token = authorization.removeprefix("Bearer ")
        payload = jwt.decode(token, config.jwt_secret(), algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(401, "Sign in to continue.")
    user = db.one("SELECT id,username,role FROM users WHERE username=?", (payload["sub"],))
    if not user:
        raise HTTPException(401, "Sign in to continue.")
    return user


def admin(user: dict = Depends(current_user)) -> dict:
    if user["role"] != "admin":
        raise HTTPException(403, "Only an admin can do this.")
    return user
