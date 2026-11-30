"""FastAPI app. Run: uvicorn app.main:create_app --factory --host 0.0.0.0 --port 8000"""
from __future__ import annotations

import asyncio
import os
import re
import json
import logging
import time
from datetime import date
from pathlib import Path

from fastapi import FastAPI, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel

from app.config import Settings
from app.i18n import is_supported
from app.usability import datasets as usability_datasets
from app.i18n.matrix import capability_matrix
from app.models import ProviderError
from app.service import DEFAULT_OWNER, Service, ServiceError
from app.simulator.engine import list_scenarios
from app.receipts.receipt import render_receipt
from app.workflow.machine import TERMINAL

log = logging.getLogger("sarthi")


class TokenBuckets:
    """In-memory token bucket per client IP."""

    def __init__(self, per_min: int):
        self.cap, self.rate, self.state = float(per_min), per_min / 60.0, {}

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        tokens, last = self.state.get(key, (self.cap, now))
        tokens = min(self.cap, tokens + (now - last) * self.rate)
        ok = tokens >= 1
        self.state[key] = (tokens - 1 if ok else tokens, now)
        return ok


INPUT_MODES = ("typed", "browser_stt")
OWNER_RE = re.compile(r"^[A-Za-z0-9_-]{16,64}$")


def owner_of(request: Request) -> str:
    """Anonymous owner token: a random id each browser profile keeps in localStorage. Header first; the query parameter
    exists only for requests a browser cannot add headers to (EventSource, receipt links, <audio>)."""
    o = request.headers.get("x-sarthi-owner") or request.query_params.get("owner")
    if o is None:
        return DEFAULT_OWNER
    if not OWNER_RE.fullmatch(o):
        raise ServiceError(400, "bad_owner")
    return o


class SessionIn(BaseModel):
    language: str = "en"
    mode: str | None = None


class TextIn(BaseModel):
    text: str
    # How the words reached us. browser_stt = the browser's own speech recogniser; typed may include keyboard dictation.
    input_mode: str = "typed"


class ConsentIn(BaseModel):
    decision: str
    complaint_version: int
    preview_digest: str | None = None  # the consent preview shown; required for voice approval
    via: str = "button"
    utterance: str | None = None  # the spoken approval, when via == "voice"


class CallIn(BaseModel):
    scenario_variant: str | None = None
    seed: int | None = None
    navigator: str | None = None  # test hook (baseline) - needs SARTHI_ENABLE_TEST_HOOKS=1
    test_hooks: dict | None = None  # {fake_reference: bool, inject_text: str} - needs SARTHI_ENABLE_TEST_HOOKS=1


class HandoffIn(BaseModel):
    action: str


class TtsIn(BaseModel):
    text: str
    role: str = "sarthi"
    language: str = "en"


class StatusIn(BaseModel):
    text: str | None = None


def create_app(settings: Settings | None = None, service: Service | None = None) -> FastAPI:
    settings = settings or Settings.load()
    svc = service or Service(settings)
    limiter = TokenBuckets(settings.rate_limit_per_min)
    app = FastAPI(title="Sarthi AI backend (simulated helplines)", version="0.1.0")
    app.state.svc = svc
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["GET", "POST", "OPTIONS"], allow_headers=["*"])

    trust_fwd = os.environ.get("SARTHI_TRUST_FORWARDED") == "1"  # set only behind a trusted edge proxy (production)

    def limit(request: Request):
        ip = request.client.host if request.client else "unknown"
        if trust_fwd and request.headers.get("x-forwarded-for"):
            ip = request.headers["x-forwarded-for"].split(",")[0].strip() or ip  # leftmost entry: client IP set by the edge
        if not limiter.allow(ip):
            raise ServiceError(429, "rate_limited", "Too many requests; slow down.")

    @app.exception_handler(ServiceError)
    async def _svc_err(_, e: ServiceError):
        return JSONResponse({"error": e.error, "message": e.message, **e.extra}, status_code=e.status)

    @app.exception_handler(ProviderError)
    async def _prov_err(_, e: ProviderError):
        return JSONResponse({"error": "provider_error", "provider": e.provider, "message": e.message}, status_code=e.status)

    @app.get("/api/health")
    def health():
        return svc.health()

    @app.post("/api/sessions")
    def create_session(body: SessionIn, request: Request):
        if not is_supported(body.language):
            raise ServiceError(422, "bad_language")
        return svc.create_session(body.language, body.mode, owner_of(request))

    @app.get("/api/sessions/{sid}")
    def get_session(sid: str, request: Request):
        svc.require_owner(sid, owner_of(request))
        return svc.get_session(sid)

    @app.post("/api/sessions/{sid}/utterance")
    async def utterance(sid: str, request: Request):
        limit(request)
        svc.require_owner(sid, owner_of(request))
        ct = request.headers.get("content-type", "")
        if ct.startswith("multipart/"):
            form = await request.form()
            up = form.get("audio")
            if not isinstance(up, UploadFile) and not hasattr(up, "read"):
                raise ServiceError(422, "audio_missing")
            data = await up.read(2 * 1024 * 1024 + 1)
            return await svc.utterance(sid, audio=data, mime=up.content_type or "")
        body = TextIn.model_validate(await request.json())
        if body.input_mode not in INPUT_MODES:
            raise ServiceError(422, "bad_input_mode")
        return await svc.utterance(sid, text=body.text, input_mode=body.input_mode)

    @app.post("/api/sessions/{sid}/consent")
    def consent(sid: str, body: ConsentIn, request: Request):
        svc.require_owner(sid, owner_of(request))
        return svc.consent(sid, body.decision, body.complaint_version, body.preview_digest, body.via, body.utterance)

    @app.post("/api/sessions/{sid}/language")
    def set_language(sid: str, body: SessionIn, request: Request):
        svc.require_owner(sid, owner_of(request))
        return svc.set_language(sid, body.language)

    @app.get("/api/usability")
    def usability():
        return usability_datasets()

    @app.get("/api/locales")
    def locales():
        return capability_matrix()

    @app.get("/api/sessions/{sid}/consent-preview")
    def consent_preview(sid: str, request: Request):
        svc.require_owner(sid, owner_of(request))
        return svc.consent_preview(sid)

    @app.post("/api/sessions/{sid}/revoke")
    def revoke(sid: str, request: Request):
        svc.require_owner(sid, owner_of(request))
        return svc.revoke(sid)

    @app.post("/api/sessions/{sid}/call", status_code=202)
    async def call(sid: str, request: Request, body: CallIn | None = None):
        limit(request)
        svc.require_owner(sid, owner_of(request))
        body = body or CallIn()
        r = svc.start_call(sid, body.scenario_variant, body.seed, body.navigator, body.test_hooks)
        if r.get("duplicate"):
            return JSONResponse(r, status_code=200)
        return r

    @app.get("/api/sessions/{sid}/events")
    async def events(sid: str, request: Request):
        svc.require_owner(sid, owner_of(request))

        async def gen():
            q = svc.bus.subscribe(sid)
            last = 0
            try:
                for ev in svc.bus.history(sid):
                    last = ev.seq
                    yield f"event: agent\ndata: {ev.model_dump_json()}\n\n"
                while True:
                    s = svc.get_session(sid)
                    if s.state in TERMINAL and q.empty():
                        for ev in svc.bus.history(sid, last):
                            last = ev.seq
                            yield f"event: agent\ndata: {ev.model_dump_json()}\n\n"
                        yield f"event: done\ndata: {json.dumps({'state': s.state})}\n\n"
                        return
                    try:
                        ev = await asyncio.wait_for(q.get(), timeout=1.0)
                        if ev.seq > last:
                            last = ev.seq
                            yield f"event: agent\ndata: {ev.model_dump_json()}\n\n"
                    except asyncio.TimeoutError:
                        yield ": keepalive\n\n"
                    if await request.is_disconnected():
                        return
            finally:
                svc.bus.unsubscribe(sid, q)

        return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    @app.post("/api/sessions/{sid}/handoff/resolve")
    async def handoff(sid: str, body: HandoffIn, request: Request):
        svc.require_owner(sid, owner_of(request))
        return await svc.resolve_handoff(sid, body.action)

    @app.get("/api/complaints")
    def complaints(request: Request):
        return svc.list_complaints(owner_of(request))

    @app.get("/api/complaints/{cid}")
    def complaint(cid: str, request: Request):
        svc.require_complaint_owner(cid, owner_of(request))
        return svc.get_complaint(cid)

    @app.get("/api/complaints/{cid}/receipt")
    def receipt(cid: str, request: Request, download: int = 0):
        svc.require_complaint_owner(cid, owner_of(request))
        html = render_receipt(svc.get_complaint(cid))
        headers = {"Content-Disposition": f'attachment; filename="sarthi-receipt-{cid}.html"'} if download else {}
        return HTMLResponse(html, headers=headers)

    @app.get("/api/complaints/{cid}/escalation")
    def escalation(cid: str, request: Request):
        svc.require_complaint_owner(cid, owner_of(request))
        d = svc.escalation(cid)
        if not d["eligible"]:
            return JSONResponse({"eligible": False, "reason": d["reason"], "reason_hi": d["reason_hi"], "eligible_after": d.get("eligible_after")}, status_code=403)
        return d

    @app.post("/api/complaints/{cid}/status-query")
    async def status_query(cid: str, request: Request, body: StatusIn | None = None):
        limit(request)
        svc.require_complaint_owner(cid, owner_of(request))
        return await svc.status_query(cid, body.text if body else None)

    @app.get("/api/scenarios")
    def scenarios():
        return list_scenarios()

    @app.post("/api/tts")
    async def tts(body: TtsIn, request: Request):
        limit(request)
        if body.role not in ("sarthi", "ivr", "rep"):
            raise ServiceError(422, "bad_role")
        url, provider = await svc.voice.tts(body.text, body.role, body.language, owner=owner_of(request))
        return {"audio_url": url, "provider": provider}

    @app.get("/api/audio/{name}")
    def audio(name: str, request: Request):
        h = name[:-4] if name.endswith(".mp3") else ""
        p = svc.voice.cached_path(h)
        if not p or not svc.voice.owned(h, owner_of(request)):  # audio of a prompt is served only to whoever it was made for
            raise ServiceError(404, "audio_not_found")
        return FileResponse(p, media_type="audio/mpeg", headers={"Cache-Control": "public, max-age=86400"})

    @app.get("/api/metrics")
    def metrics():
        return svc.metrics()

    return app
