from __future__ import annotations

import hashlib
import secrets
from typing import Any

from backend.db.connection import fetch_one, get_connection

_SESSIONS: dict[str, dict[str, Any]] = {}


def hash_password(raw: str) -> str:
    return hashlib.sha256(f"glassdraw::{raw}".encode("utf-8")).hexdigest()


def verify_user(username: str, password: str) -> dict[str, Any] | None:
    conn = get_connection()
    try:
        row = fetch_one(
            conn,
            "SELECT id, username, display_name, role, active FROM users "
            "WHERE username = ? AND password_hash = ?",
            (username, hash_password(password)),
        )
        if not row or not row.get("active"):
            return None
        return row
    finally:
        conn.close()


def create_session(user: dict[str, Any]) -> str:
    token = secrets.token_urlsafe(32)
    _SESSIONS[token] = {
        "user_id": user["id"],
        "username": user["username"],
        "display_name": user.get("display_name") or user["username"],
        "role": user["role"],
    }
    return token


def resolve_session(token: str | None) -> dict[str, Any] | None:
    if not token:
        return None
    return _SESSIONS.get(token)


def revoke_session(token: str | None) -> None:
    if token and token in _SESSIONS:
        del _SESSIONS[token]