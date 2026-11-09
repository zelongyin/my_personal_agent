"""Owner identity. Private API: Tailscale-User-Login header injected by `tailscale serve` must equal
settings.owner_login. Doors (Phase 2) use per-door allowlists. An unauthenticated request never reaches the inbox."""
from __future__ import annotations

from fastapi import HTTPException, Request

from core.config import settings

HEADER = "Tailscale-User-Login"


def owner_login(request: Request) -> str:
    """FastAPI dependency: returns the owner's login or raises 403."""
    want = (settings().owner_login or "").strip().lower()
    got = (request.headers.get(HEADER) or "").strip().lower()
    if not want:
        raise HTTPException(503, "owner_login is not configured in config/settings.yaml")
    if not got or got != want:
        raise HTTPException(403, "not the owner")
    return got


def is_door_owner(door: str, user_id: str) -> bool:
    ids = getattr(settings().doors, f"{door}_owner_ids", []) or []
    return str(user_id) in {str(i) for i in ids}
