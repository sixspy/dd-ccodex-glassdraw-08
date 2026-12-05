from __future__ import annotations

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

from backend.identity.auth import create_session, resolve_session, revoke_session, verify_user

router = APIRouter(tags=["identity"])


class LoginBody(BaseModel):
    username: str = Field(min_length=2, max_length=32)
    password: str = Field(min_length=2, max_length=64)


@router.post("/auth/login")
def login(body: LoginBody) -> dict:
    user = verify_user(body.username, body.password)
    if not user:
        raise HTTPException(status_code=401, detail="用户名或口令不正确")
    token = create_session(user)
    return {
        "token": token,
        "display_name": user["display_name"],
        "role": user["role"],
    }


@router.post("/auth/logout")
def logout(authorization: str | None = Header(default=None)) -> dict:
    token = _extract_bearer(authorization)
    revoke_session(token)
    return {"ok": True}


@router.get("/auth/me")
def me(authorization: str | None = Header(default=None)) -> dict:
    session = _require_session(authorization)
    return session


def _extract_bearer(header: str | None) -> str | None:
    if not header:
        return None
    parts = header.split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1]
    return header


def _require_session(authorization: str | None) -> dict:
    token = _extract_bearer(authorization)
    session = resolve_session(token)
    if not session:
        raise HTTPException(status_code=401, detail="未登录或会话失效")
    return session