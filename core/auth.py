"""Owner identity, by entrance.

Tailnet (pa-api, 127.0.0.1:8081): the Tailscale-User-Login header that `tailscale serve` injects must equal
settings.owner_login.

Public (core/web/public.py, 127.0.0.1:8090, wiki/notes/public-portal.md): reached only through the owner's Cloudflare
tunnel behind Cloudflare Access. Every request must carry Access's signed pass, the Cf-Access-Jwt-Assertion header: RS256
only, a key from https://<team>.cloudflareaccess.com/cdn-cgi/access/certs, the application's AUD tag, that issuer, a live
exp and nbf, and the owner's email. The entrance checks it before anything else and marks the request in its ASGI scope;
this path never reads Tailscale-User-Login, which anyone could send there. Fails closed: settings missing or the keys
unreachable answer 503.

Doors (Phase 2) use per-door allowlists. An unauthenticated request never reaches the inbox."""
from __future__ import annotations

import base64
import json
import re
import threading
import time
from collections.abc import Callable

from fastapi import HTTPException, Request

from core.config import settings

HEADER = "Tailscale-User-Login"
ACCESS_HEADER = "Cf-Access-Jwt-Assertion"
ENTRANCE = "pa.entrance"  # ASGI scope keys the public entrance sets after the pass check; a client cannot set them
PASS_OWNER = "pa.pass_owner"
TEAM = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
MAX_TOKEN = 8192
LEEWAY = 30          # seconds of clock skew allowed on exp, nbf and iat
KEYS_FLOOR = 60      # an unknown key id refetches the keys at most once a minute
KEYS_TTL = 6 * 3600  # known keys are refetched after six hours (Cloudflare rotates them every six weeks)


def owner_login(request: Request) -> str:
    """FastAPI dependency: returns the owner's login or raises 403. A request the public entrance let through (its pass
    already checked, core/web/public.py) is the owner's; there the Tailscale header is never read."""
    want = (settings().owner_login or "").strip().lower()
    if not want:
        raise HTTPException(503, "owner_login is not configured in config/settings.yaml")
    if request.scope.get(ENTRANCE) == "public":
        if not request.scope.get(PASS_OWNER):
            raise HTTPException(403, "not the owner")
        return want
    got = (request.headers.get(HEADER) or "").strip().lower()
    if not got or got != want:
        raise HTTPException(403, "not the owner")
    return got


def entrance(request: Request) -> str:
    """FastAPI dependency: "public" for a request through the public entrance, else "tailnet". What is written through
    the public one is stamped `via: public` (rule 8): a message, never a yes."""
    return "public" if request.scope.get(ENTRANCE) == "public" else "tailnet"


def is_door_owner(door: str, user_id: str) -> bool:
    ids = getattr(settings().doors, f"{door}_owner_ids", []) or []
    return str(user_id) in {str(i) for i in ids}


# ---- the Cloudflare Access pass --------------------------------------------------------------------------------------

class PassRefused(Exception):
    """No pass, or one that is not the owner's: 403."""


class PassUnavailable(Exception):
    """The entrance cannot check a pass now (settings incomplete, the keys unreachable): 503."""


def access_config() -> dict:
    """The public block of settings, checked; PassUnavailable while any part is missing, so the entrance stays shut."""
    p = settings().public
    team, aud = str(p.team or "").strip().lower(), str(p.aud or "").strip()
    email, origin = str(p.owner_email or "").strip().lower(), str(p.origin or "").strip().rstrip("/")
    if not (team and aud and email and origin):
        raise PassUnavailable("the public entrance is not set up (config/settings.yaml public: team, aud, owner_email, origin)")
    if not TEAM.match(team) or not origin.startswith("https://"):
        raise PassUnavailable("the public settings look wrong (team name or origin)")
    return {"team": team, "aud": aud, "email": email, "origin": origin, "iss": f"https://{team}.cloudflareaccess.com"}


def _fetch_certs(team: str) -> dict:
    import httpx

    r = httpx.get(f"https://{team}.cloudflareaccess.com/cdn-cgi/access/certs", timeout=5.0, follow_redirects=False)
    r.raise_for_status()
    return r.json()


class AccessKeys:
    """Cloudflare's signing keys for one team, cached: refetched after KEYS_TTL, or on a key id it does not know, but
    never more than once per KEYS_FLOOR seconds."""

    def __init__(self, fetch: Callable[[str], dict] | None = None, clock: Callable[[], float] = time.monotonic):
        self.fetch, self.clock = fetch, clock
        self.team, self.keys, self.at = "", {}, -1e18
        self.lock = threading.Lock()

    def _refresh(self, team: str) -> None:
        try:
            data = (self.fetch or _fetch_certs)(team)
            keys = {}
            for k in (data or {}).get("keys") or []:
                if k.get("kty") == "RSA" and k.get("kid") and k.get("n") and k.get("e") and k.get("alg", "RS256") == "RS256":
                    keys[str(k["kid"])] = _rsa_key(k["n"], k["e"])
        except Exception as e:  # noqa: BLE001  (any failure to get keys: shut, not open)
            raise PassUnavailable(f"Cloudflare's keys could not be fetched ({type(e).__name__})") from e
        if not keys:
            raise PassUnavailable("Cloudflare returned no RSA keys")
        self.team, self.keys, self.at = team, keys, self.clock()

    def key(self, team: str, kid: str):
        with self.lock:
            now = self.clock()
            if self.team != team or not self.keys or now - self.at > KEYS_TTL:
                self._refresh(team)
            elif kid not in self.keys and now - self.at >= KEYS_FLOOR:
                self._refresh(team)
            if kid not in self.keys:
                raise PassRefused("the pass is signed by a key Cloudflare does not list")
            return self.keys[kid]


KEYS = AccessKeys()


def _b64(part: str) -> bytes:
    if not part or not re.fullmatch(r"[A-Za-z0-9_-]+", part):
        raise PassRefused("the pass is malformed")
    return base64.urlsafe_b64decode(part + "=" * (-len(part) % 4))


def _rsa_key(n: str, e: str):
    from cryptography.hazmat.primitives.asymmetric import rsa

    key = rsa.RSAPublicNumbers(int.from_bytes(_b64(e), "big"), int.from_bytes(_b64(n), "big")).public_key()
    if key.key_size < 2048:
        raise ValueError("RSA key too small")
    return key


def check_pass(token: str | None, cfg: dict, keys: AccessKeys = KEYS, now: float | None = None) -> str:
    """The owner's email from a valid Cloudflare Access pass, or PassRefused / PassUnavailable."""
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import padding

    token = (token or "").strip()
    if not token:
        raise PassRefused("no Cloudflare Access pass")
    if len(token) > MAX_TOKEN or token.count(".") != 2:
        raise PassRefused("the pass is malformed")
    h64, p64, s64 = token.split(".")
    try:
        header, payload = json.loads(_b64(h64)), json.loads(_b64(p64))
    except (ValueError, UnicodeDecodeError) as e:
        raise PassRefused("the pass is malformed") from e
    if not isinstance(header, dict) or not isinstance(payload, dict):
        raise PassRefused("the pass is malformed")
    if header.get("alg") != "RS256":  # RS256 only: never none, never HS256 with the public key as a secret
        raise PassRefused("the pass is not signed with RS256")
    if "crit" in header or not isinstance(header.get("kid"), str):
        raise PassRefused("the pass is malformed")
    key = keys.key(cfg["team"], header["kid"])
    try:
        key.verify(_b64(s64), f"{h64}.{p64}".encode("ascii"), padding.PKCS1v15(), hashes.SHA256())
    except InvalidSignature as e:
        raise PassRefused("the pass's signature does not match") from e
    t = time.time() if now is None else now
    if payload.get("iss") != cfg["iss"]:
        raise PassRefused("the pass is from another issuer")
    aud = payload.get("aud")
    auds = [aud] if isinstance(aud, str) else aud if isinstance(aud, list) else []
    if cfg["aud"] not in [a for a in auds if isinstance(a, str)]:
        raise PassRefused("the pass is for another application")
    exp, nbf, iat = payload.get("exp"), payload.get("nbf"), payload.get("iat")
    if not isinstance(exp, (int, float)) or isinstance(exp, bool) or t > exp + LEEWAY:
        raise PassRefused("the pass has expired")
    if nbf is not None and (not isinstance(nbf, (int, float)) or t < nbf - LEEWAY):
        raise PassRefused("the pass is not valid yet")
    if iat is not None and (not isinstance(iat, (int, float)) or iat > t + LEEWAY):
        raise PassRefused("the pass is from the future")
    email = payload.get("email")
    if not isinstance(email, str) or email.strip().lower() != cfg["email"]:
        raise PassRefused("the pass is not the owner's")
    return email.strip().lower()
