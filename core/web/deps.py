"""What a piece's own routes take from the frame: a database connection per request and the owner-only sign-in.

A piece may bring its routes in apps/<piece>/routes.py (an APIRouter named `router`); core/web/api.py mounts them
without naming the piece (module standard, step 5). Every such route must depend on `owner_login`; a test checks it.
"""
from __future__ import annotations

from core import db
from core.auth import owner_login  # noqa: F401  (for pieces: Depends(owner_login))


def conn():
    c = db.connect()
    try:
        yield c
    finally:
        c.close()
