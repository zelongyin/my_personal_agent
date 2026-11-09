"""Private API, 127.0.0.1:8081, exposed only via `tailscale serve /api`. Every request passes core/auth.py.

  POST /api/feedback   {item_id, verdict (-1|0|1), note?}
  POST /api/jobs       {kind, item_id?, payload?}          -> queued job (worker arrives in Phase 3)
  POST /api/inbox      {text}                               -> inbox row (resident reads it)
  GET  /api/health     last run time + status (no auth: tailnet-only anyway, nothing sensitive)
  GET  /api/me         who Tailscale says you are
"""
from __future__ import annotations

import json

from fastapi import Depends, FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

from core import db
from core import inbox as inbox_mod
from core.auth import owner_login
from core.config import settings

app = FastAPI(title="pa", docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def accept_stripped_prefix(request: Request, call_next):
    """`tailscale serve --set-path /api` strips the prefix before proxying, so /api/feedback arrives as
    /feedback. Accept both so local (127.0.0.1:8081/api/...) and tailnet (/api/... → /...) agree."""
    path = request.scope["path"]
    if not path.startswith("/api/"):
        request.scope["path"] = "/api" + path
        request.scope["raw_path"] = request.scope["path"].encode()
    return await call_next(request)


class Feedback(BaseModel):
    item_id: int
    verdict: int = Field(ge=-1, le=1)
    note: str = ""


class JobIn(BaseModel):
    kind: str = Field(pattern=r"^(repo-change|explain-html|explain-video|rerank|query)$")
    item_id: int | None = None
    payload: dict = Field(default_factory=dict)
    public: bool = True


class InboxIn(BaseModel):
    text: str = Field(min_length=1, max_length=8000)


def conn():
    c = db.connect()
    try:
        yield c
    finally:
        c.close()


@app.get("/api/health")
def health(c=Depends(conn)):
    row = c.execute("SELECT id, started_at, finished_at, status, n_new, cost_usd FROM runs WHERE app='digest'"
                    " ORDER BY started_at DESC LIMIT 1").fetchone()
    return {"ok": True, "last_run": dict(row) if row else None}


@app.get("/api/me")
def me(login: str = Depends(owner_login)):
    return {"login": login}


@app.post("/api/feedback")
def feedback(fb: Feedback, login: str = Depends(owner_login), c=Depends(conn)):
    if not c.execute("SELECT 1 FROM items WHERE id=?", (fb.item_id,)).fetchone():
        raise HTTPException(404, "no such item")
    c.execute("INSERT INTO feedback(item_id, verdict, note) VALUES (?,?,?)", (fb.item_id, fb.verdict, fb.note.strip()[:500]))
    c.commit()
    return {"ok": True}


@app.post("/api/jobs")
def jobs(j: JobIn, login: str = Depends(owner_login), c=Depends(conn)):
    s = settings()
    payload = dict(j.payload, public=j.public)
    cur = c.execute(
        "INSERT INTO jobs(kind, app, item_id, payload, budget_tokens, budget_seconds) VALUES (?,?,?,?,?,?)",
        (j.kind, "digest", j.item_id, json.dumps(payload), int(s.budgets.job_default_budget_tokens),
         int(s.budgets.job_default_budget_seconds)),
    )
    c.commit()
    return {"ok": True, "job_id": cur.lastrowid, "status": "queued"}


@app.get("/api/jobs")
def list_jobs(login: str = Depends(owner_login), c=Depends(conn)):
    rows = c.execute("SELECT id, kind, item_id, status, cost_usd, error, created_at, finished_at FROM jobs"
                     " ORDER BY id DESC LIMIT 50").fetchall()
    return [dict(r) for r in rows]


@app.post("/api/inbox")
def inbox(m: InboxIn, request: Request, login: str = Depends(owner_login), c=Depends(conn)):
    iid = inbox_mod.append(c, door="web", door_user_id=login, text=m.text)
    return {"ok": True, "inbox_id": iid}


@app.get("/api/conversation")
def conversation(login: str = Depends(owner_login), c=Depends(conn)):
    return [dict(r) for r in inbox_mod.recent(c)]


def main() -> None:
    import uvicorn

    s = settings()
    uvicorn.run("core.web.api:app", host="127.0.0.1", port=int(s.web.api_port), log_level="info")


if __name__ == "__main__":
    main()
