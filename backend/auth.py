"""口令哈希与登录会话。"""
import hashlib
import hmac
import secrets

from .database import execute, query_one


def make_password(password: str, salt: str = None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120000)
    return digest.hex(), salt


def verify_password(password: str, password_hash: str, salt: str) -> bool:
    digest, _ = make_password(password, salt)
    return hmac.compare_digest(digest, password_hash)


def create_session(user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    execute("INSERT INTO sessions(token, user_id) VALUES(?,?)", (token, user_id))
    return token


def user_by_token(token: str):
    if not token:
        return None
    return query_one(
        "SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token = ?",
        (token,),
    )


def drop_session(token: str):
    if token:
        execute("DELETE FROM sessions WHERE token = ?", (token,))