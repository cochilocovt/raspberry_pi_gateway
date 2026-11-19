"""Auth, reads, and explicit request dispatch for the private ETO dashboard."""
import asyncio
import csv
import hashlib
import io
import json
import logging
import os
import secrets
import time
from contextlib import asynccontextmanager, closing
from datetime import date, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import psycopg
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from psycopg.types.json import Jsonb
from starlette.staticfiles import StaticFiles

from eto_gateway import wire as w
from eto_gateway.pi import canonical, eligibility, mqtt_client
from .analytics import analyze
from .store import Ingest, connect, live, reconcile

log = logging.getLogger("eto.api")
COOKIE = "eto_session"
PASSWORDS = PasswordHasher()


class Credentials(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=256)


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid")
    cmd_id: UUID
    epoch: UUID
    action: str
    recipe: int | None = Field(default=None, ge=1, le=255)
    revision: int | None = Field(default=None, ge=1, le=255)
    run_id: UUID | None = None


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def public(row):
    return dict(id=str(row["id"]), actor=row["actor"], status=row["status"], reason=row["reason"],
                action=row["body"]["action"], issued_at=row["issued_at"].isoformat(),
                updated_at=row["updated_at"].isoformat(), recipe=row["body"].get("recipe"),
                run_id=row["body"].get("run_id"))


def strokes(db, recipe=None, revision=None, start=None, end=None, run_id=None):
    rows = db.execute("""
        SELECT body FROM eto.events
        WHERE body->>'kind'='stroke'
          AND (%(recipe)s::int IS NULL OR (body->>'recipe')::int=%(recipe)s)
          AND (%(rev)s::int IS NULL OR (body->>'revision')::int=%(rev)s)
          AND (%(start)s::text IS NULL OR body->>'ts'>=%(start)s)
          AND (%(end)s::text IS NULL OR body->>'ts'<%(end)s)
          AND (%(run)s::text IS NULL OR body->>'run_id'=%(run)s)
        ORDER BY body->>'run_id', (body->>'stroke')::int LIMIT 5001
    """, dict(recipe=recipe, rev=revision, start=start.isoformat() if start else None,
              end=(end + timedelta(days=1)).isoformat() if end and end < date.max else None,
              run=str(run_id) if run_id else None)).fetchall()
    if len(rows) > 5000:
        raise HTTPException(422, "Narrow the date range or select a run (5,000-stroke limit)")
    return [row["body"] for row in rows]


def publish(cfg, command):
    settings = cfg["command_mqtt"]
    client = mqtt_client(settings, "eto-request-" + command["cmd_id"])
    try:
        client.connect(settings["host"], settings["port"], keepalive=5)
        client.loop_start()
        for _ in range(20):
            if client.is_connected():
                break
            time.sleep(0.025)
        if not client.is_connected() or w.ms() >= command["expires_ms"]:
            return
        client.publish(w.ROOT + "/cmd", canonical(command), qos=1, retain=False).wait_for_publish(1)
    except (OSError, RuntimeError, ValueError) as exc:
        log.warning("Dispatch %s uncertain (%s)", command["cmd_id"], type(exc).__name__)
    finally:
        client.disconnect()
        client.loop_stop()


def create_app(cfg):
    users = json.loads(Path(cfg["users_file"]).read_text())
    invalid_hash = PASSWORDS.hash(secrets.token_urlsafe())
    local_origin = "http://127.0.0.1:3080"

    @asynccontextmanager
    async def lifespan(app):
        ingest = Ingest(cfg)
        ingest.start()
        try:
            yield
        finally:
            ingest.close()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def headers(request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'"
        )
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(psycopg.Error)
    def unavailable(request, exc):
        log.warning("database request failed (%s)", type(exc).__name__)
        return JSONResponse(status_code=503, content={"detail": "Database unavailable"})

    def same_origin(request):
        origin = request.headers.get("origin")
        if origin == cfg["origin"]:
            return
        if origin != local_origin or request.headers.get("host") != "127.0.0.1:3080":
            raise HTTPException(403, "Origin not allowed")

    def session(request: Request):
        token = request.cookies.get(COOKIE)
        if not token or len(token) > 100:
            raise HTTPException(401, "Sign in to continue")
        with closing(connect(cfg)) as db:
            result = db.execute("""SELECT actor,role,csrf FROM eto.sessions
                                   WHERE token=%s AND expires_at>now()""", (token_hash(token),)).fetchone()
        if not result:
            raise HTTPException(401, "Session expired")
        return result

    def authorized_change(request, user):
        same_origin(request)
        if not secrets.compare_digest(request.headers.get("x-eto-csrf", ""), user["csrf"]):
            raise HTTPException(403, "Request verification failed")

    def snapshot():
        with closing(connect(cfg)) as db, db.transaction():
            reconcile(db)
            state = live(db)
            commands = [public(row) for row in db.execute("SELECT * FROM eto.commands ORDER BY issued_at DESC LIMIT 20")]
            recent = [row["body"] for row in db.execute("""
                SELECT body FROM eto.events WHERE body->>'kind'='stroke' ORDER BY body->>'ts' DESC LIMIT 8
            """)]
            gaps = [row["body"] for row in db.execute("""
                SELECT body FROM eto.events WHERE body->>'kind'='gap' ORDER BY received_at DESC LIMIT 20
            """)]
            conflicts = db.execute("SELECT count(*) AS n FROM eto.integrity").fetchone()["n"]
        return dict(state=state, commands=commands, recent=recent, gaps=gaps,
                    integrity_conflicts=conflicts, recipes=list(w.RECIPES.values()))

    @app.get("/healthz")
    def health():
        with closing(connect(cfg)) as db:
            db.execute("SELECT 1 FROM eto.live LIMIT 1")
        return {"database": "ok"}

    @app.post("/api/login")
    def login(credentials: Credentials, request: Request, response: Response):
        same_origin(request)
        user = users.get(credentials.username)
        try:
            PASSWORDS.verify(user["hash"] if user else invalid_hash, credentials.password)
        except VerificationError:
            raise HTTPException(401, "Invalid credentials") from None
        if not user or user["role"] not in {"operator", "viewer"}:
            raise HTTPException(401, "Invalid credentials")
        token = secrets.token_urlsafe(32)
        csrf = secrets.token_urlsafe(32)
        with closing(connect(cfg)) as db, db.transaction():
            db.execute("DELETE FROM eto.sessions WHERE expires_at<=now() OR actor=%s", (credentials.username,))
            db.execute("INSERT INTO eto.sessions VALUES (%s,%s,%s,%s,now()+interval '8 hours')",
                       (token_hash(token), credentials.username, user["role"], csrf))
        response.set_cookie(COOKIE, token, httponly=True, secure=True, samesite="strict", max_age=28800)
        return dict(actor=credentials.username, role=user["role"], csrf=csrf)

    @app.post("/api/logout")
    def logout(request: Request, response: Response, user=Depends(session)):
        authorized_change(request, user)
        with closing(connect(cfg)) as db:
            db.execute("DELETE FROM eto.sessions WHERE token=%s", (token_hash(request.cookies[COOKIE]),))
        response.delete_cookie(COOKIE, secure=True, httponly=True, samesite="strict")
        return {"ok": True}

    @app.get("/api/me")
    def me(user=Depends(session)):
        return user

    @app.get("/api/snapshot")
    def get_snapshot(user=Depends(session)):
        return snapshot()

    @app.get("/api/stream")
    async def stream(request: Request, user=Depends(session)):
        async def events():
            while not await request.is_disconnected():
                try:
                    await run_in_threadpool(session, request)
                    data = await run_in_threadpool(snapshot)
                except HTTPException as exc:
                    if exc.status_code == 401:
                        yield "event: signed-out\ndata: {}\n\n"
                    return
                except psycopg.Error:
                    return
                yield "data: " + canonical(data) + "\n\n"
                await asyncio.sleep(0.85)

        return StreamingResponse(events(), media_type="text/event-stream",
                                 headers={"X-Accel-Buffering": "no", "Cache-Control": "no-cache"})

    @app.post("/api/commands", status_code=202)
    def command(value: Command, request: Request, user=Depends(session)):
        authorized_change(request, user)
        if user["role"] != "operator":
            raise HTTPException(403, "Operator access required")
        cmd = value.model_dump(mode="json", exclude_none=True)
        recipe = w.RECIPES.get(value.recipe)
        if value.action not in w.COMMANDS:
            raise HTTPException(422, "Unknown command")
        if value.action == "stop_after_stroke":
            if not value.run_id or value.recipe is not None or value.revision is not None:
                raise HTTPException(422, "Stop requires the active run ID")
        elif value.run_id or not recipe or value.revision != recipe["revision"]:
            raise HTTPException(422, "Select an approved recipe revision")
        with closing(connect(cfg)) as db, db.transaction():
            db.execute("SELECT pg_advisory_xact_lock(506613)")
            reconcile(db)
            existing = db.execute("SELECT * FROM eto.commands WHERE id=%s", (value.cmd_id,)).fetchone()
            if existing:
                same = {k: v for k, v in existing["body"].items() if k not in {"issued_ms", "expires_ms"}} == cmd
                if not same or existing["actor"] != user["actor"]:
                    raise HTTPException(409, "Request ID already used")
                return public(existing)
            cmd["issued_ms"] = w.ms()
            cmd["expires_ms"] = cmd["issued_ms"] + w.TTL_MS
            reason = eligibility(cmd, live(db))
            if not reason and db.execute("""
                SELECT 1 FROM eto.commands WHERE status IN ('sent','accepted') AND issued_at>now()-interval '15 seconds'
            """).fetchone():
                reason = "Another request is in progress"
            status = "already_complete" if reason == "already complete" else "rejected" if reason else "sent"
            row = db.execute("""INSERT INTO eto.commands (id,actor,body,status,reason) VALUES (%s,%s,%s,%s,%s)
                              RETURNING *""", (value.cmd_id, user["actor"], Jsonb(cmd), status, reason)).fetchone()
            db.execute("INSERT INTO eto.audit (command_id,status,reason) VALUES (%s,%s,%s)",
                       (value.cmd_id, status, reason))
        if not reason:
            publish(cfg, cmd)
        return public(row)

    @app.get("/api/audit")
    def audit(user=Depends(session)):
        with closing(connect(cfg)) as db:
            return [dict(row, at=row["at"].isoformat()) for row in db.execute("""
                SELECT a.command_id::text,a.status,a.reason,a.evidence,a.at,c.actor,c.body->>'action' AS action
                FROM eto.audit a JOIN eto.commands c ON c.id=a.command_id ORDER BY a.sequence DESC LIMIT 300
            """)]

    @app.get("/api/runs")
    def runs(user=Depends(session)):
        with closing(connect(cfg)) as db:
            return [row["body"] for row in db.execute("""
                SELECT body FROM eto.events WHERE body->>'kind' IN ('run_started','run_ended')
                ORDER BY body->>'ts' DESC LIMIT 500
            """)]

    @app.get("/api/analytics")
    def analytics(recipe: int | None = None, revision: int | None = None, start: date | None = None,
                  end: date | None = None, run_id: UUID | None = None, user=Depends(session)):
        with closing(connect(cfg)) as db:
            rows = strokes(db, recipe, revision, start, end, run_id)
        return {"groups": analyze(rows), "rows": rows}

    @app.get("/api/export")
    def export(recipe: int | None = None, revision: int | None = None, start: date | None = None,
               end: date | None = None, run_id: UUID | None = None, user=Depends(session)):
        with closing(connect(cfg)) as db:
            rows = strokes(db, recipe, revision, start, end, run_id)
        output = io.StringIO(newline="")
        fields = ["ts", "run_id", "stroke", "recipe", "revision", "calibration", "force_n",
                  "dose_g", "force_valid", "dose_valid", "priming", "reason"]
        writer = csv.DictWriter(output, fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
        return Response(output.getvalue(), media_type="text/csv",
                        headers={"Content-Disposition": 'attachment; filename="eto-strokes.csv"'})

    static = Path(cfg.get("static", "/app/web"))
    if (static / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=static / "assets"), name="assets")

    @app.get("/", include_in_schema=False)
    def home():
        return FileResponse(static / "index.html")

    return app


def from_file():
    path = os.environ.get("ETO_CONFIG", "/run/eto/app.json")
    return create_app(json.loads(Path(path).read_text()))
