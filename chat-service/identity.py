# chat-service/identity.py
"""Works out who is calling and which conversation they are in.

- Signed-in callers send a JWT; their user ID is the verified `sub` claim.
- Callers without a token are guests. Each guest conversation is its own user,
  so guests never share chat history, trip details or memories. Its thread ID is
  what lets a guest continue the conversation, so clients must send it back.
"""
from __future__ import annotations

import os
import uuid
from typing import Optional

import jwt
from fastapi import HTTPException, status

GUEST_PREFIX = "guest:"


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def verified_user_id(authorization: Optional[str]) -> Optional[str]:
    """Return the signed-in user's ID, or None when no token was sent.

    Raises 401 for a token that cannot be verified, rather than quietly
    treating that caller as a guest.
    """
    if not authorization:
        return None

    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise _unauthorized("missing_bearer_token")

    secret = os.getenv("JWT_SECRET")
    if not secret:
        # Never fall back to a built-in secret: anyone could forge tokens with it.
        raise _unauthorized("sign_in_not_configured")

    try:
        claims = jwt.decode(
            token.strip(),
            secret,
            algorithms=[os.getenv("JWT_ALG", "HS256")],
            audience=os.getenv("JWT_AUD", "ai-travel"),
            issuer=os.getenv("JWT_ISS", "https://your-issuer.example"),
            options={"require": ["sub"]},
        )
    except jwt.PyJWTError as exc:
        raise _unauthorized("invalid_token") from exc

    user_id = claims["sub"]
    if not user_id or user_id.startswith(GUEST_PREFIX):
        raise _unauthorized("invalid_token")
    return user_id


def requested_thread_id(raw: Optional[str]) -> tuple[Optional[str], bool]:
    """Return (thread_id, wants_new) for the thread_id a client sent.

    Clients send the text "None" to start a new conversation.
    """
    thread_id = (raw or "").strip()
    if thread_id.lower() == "none":
        return None, True
    return thread_id or None, False


def new_thread_id() -> str:
    return str(uuid.uuid4())


def guest_user_id(thread_id: str) -> str:
    return f"{GUEST_PREFIX}{thread_id}"


def conversation_key(user_id: str, thread_id: str) -> str:
    """Key for anything stored per conversation.

    Includes the user, so knowing another user's thread ID gives no access to it.
    """
    return f"{user_id}:{thread_id}"
