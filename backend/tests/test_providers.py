import io
import json
import wave

import httpx
import pytest
from fastapi.testclient import TestClient

from app.agent.claude_common import BUILTIN_TOOLS, build_options, make_can_use_tool
from app.agent.claude_nav import ClaudeNavigator
from app.agent.heuristic import FixedPathBaseline, HeuristicNavigator
from app.agent.tools import CallContext, TOOL_NAMES, ToolExecutor
from app.config import Settings
from app.db import Database
from app.events import EventBus
from app.extraction.claude_ext import ClaudeExtractor
from app.main import create_app
from app.models import ProviderError
from app.safety.gateway import SafetyGateway
from app.service import Service
from app.simulator.engine import InProcessTransport, MemoryLedger
from app.voice.elevenlabs import VoiceService
from tests.helpers import UPI_TEXT, approve, drive_to_confirming, new_session, wait_state
from tests.test_safety import mk_exec, mk_session


class Result:
    def __init__(self, **kw):
        self.is_error, self.subtype, self.result, self.structured_output = False, "success", "", None
        self.total_cost_usd, self.duration_ms, self.num_turns, self.usage, self.api_error_status = 0.001, 5, 1, {}, None
        self.__dict__.update(kw)


Result.__name__ = "ResultMessage"


class FakeClient:
    def __init__(self, options, driver=None, result=None, boom=None):
        self.options, self.driver, self.result, self.boom = options, driver, result or Result(), boom

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    async def query(self, prompt):
        if self.boom:
            raise self.boom
        self.prompt = prompt

    async def receive_response(self):
        if self.driver:
            await self.driver()
        yield self.result


def settings_with_key(tmp_path, **env):
    return Settings.load(env={"SARTHI_DB_PATH": str(tmp_path / "k.db"), "ANTHROPIC_API_KEY": "sk-test-not-real", **env})


# ---- Agent SDK configuration ------------------------------------------------
def test_sdk_options_locked_down(tmp_path):
    s = mk_session()
    ex, _ = mk_exec(s)
    nav = ClaudeNavigator(s, settings_with_key(tmp_path))
    opts, handlers = nav.build_options(ex)
    assert opts.tools == [] and opts.setting_sources == [] and opts.model == "claude-haiku-5-5"
    assert opts.allowed_tools and all(t.startswith("mcp__sarthi__") for t in opts.allowed_tools)
    assert {f"mcp__sarthi__{n}" for n in TOOL_NAMES} == set(opts.allowed_tools)
    assert set(BUILTIN_TOOLS) <= set(opts.disallowed_tools) and {"Bash", "Read", "Write", "Edit", "WebFetch", "Task"} <= set(opts.disallowed_tools)
    assert 0 < opts.max_turns <= 40 and opts.can_use_tool is not None and "sarthi" in opts.mcp_servers
    assert str(opts.cwd).startswith("/tmp") or "sarthi-agent" in str(opts.cwd)


async def test_can_use_tool_denies_by_default():
    cb = make_can_use_tool(set(TOOL_NAMES))
    assert (await cb("mcp__sarthi__press_digit", {}, None)).behavior == "allow"
    for bad in ("Bash", "Read", "WebFetch", "mcp__other__thing", "mcp__sarthi__transfer_money"):
        assert (await cb(bad, {}, None)).behavior == "deny"


def test_options_pass_oauth_token_via_env(tmp_path):
    st = Settings.load(env={"SARTHI_DB_PATH": str(tmp_path / "o.db"), "CLAUDE_CODE_OAUTH_TOKEN": "tok"})
    assert st.claude_auth == "oauth_token" and st.default_mode == "live_ai"
    assert build_options(st, "x").env == {"CLAUDE_CODE_OAUTH_TOKEN": "tok"}


async def test_claude_navigator_completes_with_fake_client(tmp_path):
    s = mk_session()
    ex, ctx = mk_exec(s)
    st = settings_with_key(tmp_path)
    nav = ClaudeNavigator(s, st)

    async def driver():  # stands in for the model: reads the observation, calls tools via the SDK handlers
        h = nav.client_factory.handlers
        heur = HeuristicNavigator(s)
        obs = ctx.last_obs
        for _ in range(40):
            if ex.done:
                return
            tool, args = heur.decide(obs, ex, 0)
            r = ex.call(tool, args)
            obs = r.obs or obs

    def factory(options):
        return FakeClient(options, driver)

    factory.handlers = None
    nav.client_factory = factory
    await nav.run(ex)
    assert ctx.outcome == "registered" and ctx.reference.startswith("SIMBANK-UPI-")


async def test_claude_navigator_that_stops_early_is_an_error(tmp_path):
    s = mk_session()
    ex, _ = mk_exec(s)
    nav = ClaudeNavigator(s, settings_with_key(tmp_path), client_factory=lambda o: FakeClient(o))
    with pytest.raises(ProviderError):
        await nav.run(ex)


async def test_claude_extractor_structured_output_and_errors(tmp_path):
    st = settings_with_key(tmp_path)
    out = {"category": "upi_failed_merchant", "correction": False, "fields": {"amount_inr": 20000, "bank": "Sahyog Bank"}}
    r = await ClaudeExtractor(st, lambda o: FakeClient(o, result=Result(structured_output=out))).extract("x")
    assert r["provider"] == "claude" and r["fields"]["amount_inr"] == 20000
    with pytest.raises(ProviderError):
        await ClaudeExtractor(st, lambda o: FakeClient(o, boom=RuntimeError("auth failed"))).extract("x")
    with pytest.raises(ProviderError):
        await ClaudeExtractor(st, lambda o: FakeClient(o, result=Result(is_error=True, api_error_status=529))).extract("x")
    with pytest.raises(ProviderError):
        await ClaudeExtractor(st, lambda o: FakeClient(o, result=Result())).extract("x")  # no structured output


def live_client(tmp_path, factory):
    st = settings_with_key(tmp_path)
    return TestClient(create_app(st, Service(st, claude_client_factory=factory)))


def test_provider_failure_on_extraction_is_visible_http_error_and_event(tmp_path):
    with live_client(tmp_path, lambda o: FakeClient(o, boom=RuntimeError("401 invalid key"))) as c:
        sid = c.post("/api/sessions", json={"language": "en"}).json()["id"]
        r = c.post(f"/api/sessions/{sid}/utterance", json={"text": UPI_TEXT})
        assert r.status_code == 502 and r.json()["error"] == "provider_error" and r.json()["provider"] == "claude"
        assert any(e.type == "error" for e in c.app.state.svc.bus.history(sid))
        assert c.get(f"/api/sessions/{sid}").json()["complaint"] is None  # no scripted fallback


def test_provider_failure_during_call_fails_the_run(tmp_path):
    ext = {"category": "upi_failed_merchant", "correction": False, "fields": {"amount_inr": 20000, "txn_date": "2026-11-27", "merchant_name": "Sharma Kirana Store", "bank": "Sahyog Bank"}}

    def factory(options):
        if options.output_format:
            return FakeClient(options, result=Result(structured_output=ext))
        return FakeClient(options, boom=RuntimeError("529 overloaded"))

    with live_client(tmp_path, factory) as c:
        sid = c.post("/api/sessions", json={"language": "en"}).json()["id"]
        assert c.post(f"/api/sessions/{sid}/utterance", json={"text": "payment failed"}).json()["extraction_provider"] == "claude"
        approve(c, sid)
        assert c.post(f"/api/sessions/{sid}/call", json={}).status_code == 202
        s = wait_state(c, sid, {"failed", "registered"})
        assert s["state"] == "failed" and s["complaint_id"] is None
        evs = c.app.state.svc.bus.history(sid)
        assert any(e.type == "error" and "claude" in e.text for e in evs)
        assert not any(e.type == "outcome" and e.data.get("outcome") == "registered" for e in evs)


def test_health_reports_providers_individually(tmp_path):
    st = Settings.load(env={"SARTHI_DB_PATH": str(tmp_path / "h.db"), "ELEVENLABS_API_KEY": "x"})
    with TestClient(create_app(st)) as c:
        h = c.get("/api/health").json()
        assert h["mode"] == "keyless" and h["providers"]["elevenlabs"]["live"] and not h["providers"]["claude"]["live"]
        assert h["providers"]["elevenlabs"]["attribution"] == "Voice by ElevenLabs"
        assert h["budget"]["elevenlabs_chars_limit"] == 6000


# ---- baseline vs heuristic ---------------------------------------------------
@pytest.mark.parametrize("variant,heuristic_ok,baseline_ok", [("standard", True, True), ("reordered", True, False), ("nested", True, False)])
async def test_baseline_breaks_on_changed_menus(variant, heuristic_ok, baseline_ok):
    for nav_cls, expect in ((HeuristicNavigator, heuristic_ok), (FixedPathBaseline, baseline_ok)):
        s = mk_session()
        ex, ctx = mk_exec(s, variant=variant)
        await nav_cls(s).run(ex)
        assert (ctx.outcome == "registered") == expect, (variant, nav_cls.__name__, ctx.outcome)


# ---- ElevenLabs (mocked HTTP; no real spend) ---------------------------------
def voice_env(tmp_path, handler, budget=25):
    st = Settings.load(env={"SARTHI_DB_PATH": str(tmp_path / "v.db"), "ELEVENLABS_API_KEY": "k", "ELEVENLABS_CHAR_BUDGET": str(budget)})
    return st, Service(st, voice_transport=httpx.MockTransport(handler))


async def test_tts_cache_and_hard_budget(tmp_path):
    calls = []

    def handler(req):
        calls.append(req)
        return httpx.Response(200, content=b"ID3fakeaudio")

    st, svc = voice_env(tmp_path, handler)
    url, prov = await svc.voice.tts("namaste, kaise hain", "sarthi", "hi")  # 19 chars
    assert prov == "elevenlabs" and url.startswith("/api/audio/") and svc.voice.chars_used() == 19
    url2, prov2 = await svc.voice.tts("namaste, kaise hain", "sarthi", "hi")
    assert prov2 == "cache" and url2 == url and len(calls) == 1 and svc.voice.chars_used() == 19
    with pytest.raises(ProviderError) as e:
        await svc.voice.tts("this will exceed the budget", "ivr", "en")
    assert e.value.status == 429 and len(calls) == 1
    assert not calls[0].headers["xi-api-key"] == ""  # key sent, never logged


async def test_tts_failure_is_error_not_silence(tmp_path):
    st, svc = voice_env(tmp_path, lambda r: httpx.Response(401, json={"detail": {"message": "bad key"}}))
    with pytest.raises(ProviderError):
        await svc.voice.tts("hello", "rep", "en")
    assert svc.voice.chars_used() == 0


def test_no_audio_generated_at_startup(tmp_path):
    calls = []
    st, svc = voice_env(tmp_path, lambda r: calls.append(r) or httpx.Response(200, content=b"x"))
    with TestClient(create_app(st, svc)) as c:
        c.get("/api/health")
    assert calls == []


def wav_bytes(seconds):
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(8000)
        w.writeframes(b"\x00\x00" * 8000 * seconds)
    return b.getvalue()


def test_upload_validation():
    v = VoiceService.validate_upload
    with pytest.raises(ProviderError) as e:
        v(b"x", "application/pdf")
    assert e.value.status == 415
    with pytest.raises(ProviderError) as e:
        v(b"x" * (2 * 1024 * 1024 + 1), "audio/webm")
    assert e.value.status == 413
    with pytest.raises(ProviderError):
        v(wav_bytes(61), "audio/wav")
    v(wav_bytes(1), "audio/wav")
    v(b"abc", "audio/webm;codecs=opus")


def test_stt_via_api_success_and_failure(tmp_path):
    def ok(req):
        assert b"model_id" in req.content
        return httpx.Response(200, json={"text": UPI_TEXT, "words": [{"end": 3.0}]})

    st, svc = voice_env(tmp_path, ok)
    with TestClient(create_app(st, svc)) as c:
        sid = new_session(c)["id"]
        r = c.post(f"/api/sessions/{sid}/utterance", files={"audio": ("a.wav", wav_bytes(1), "audio/wav")})
        assert r.status_code == 200 and r.json()["stt_provider"] == "elevenlabs" and r.json()["session"]["state"] == "confirming"
        assert c.post(f"/api/sessions/{sid}/utterance", files={"audio": ("a.pdf", b"x", "application/pdf")}).status_code == 415
    st, svc = voice_env(tmp_path / "x" if False else tmp_path, lambda r: httpx.Response(500, text="boom"))
    with TestClient(create_app(st, svc)) as c:
        sid = new_session(c)["id"]
        r = c.post(f"/api/sessions/{sid}/utterance", files={"audio": ("a.wav", wav_bytes(1), "audio/wav")})
        assert r.status_code == 502 and r.json()["provider"] == "elevenlabs"


def test_stt_without_key_is_503(client):
    sid = new_session(client)["id"]
    r = client.post(f"/api/sessions/{sid}/utterance", files={"audio": ("a.wav", wav_bytes(1), "audio/wav")})
    assert r.status_code == 503


# ---- handoff resume with a stubbed Claude model layer -----------------------
EXT_UPI = {"category": "upi_failed_merchant", "correction": False,
           "fields": {"amount_inr": 20000, "txn_date": "2026-11-27", "merchant_name": "Sharma Kirana Store", "bank": "Sahyog Bank"}}
CANNED = "I am not able to share OTPs"


def resume_harness(tmp_path, model_quirk=None):
    """Stub model: acts like the heuristic reader; model_quirk(n_query, ex) may inject a misbehaviour. Records every prompt."""
    box = {"sid": None, "prompts": [], "n": 0}

    def factory(options):
        if options.output_format:
            return FakeClient(options, result=Result(structured_output=EXT_UPI))

        class C(FakeClient):
            async def query(self, prompt):
                box["prompts"].append(prompt)
                box["n"] += 1

        async def driver():
            svc = box["svc"]
            h, s = svc.calls[box["sid"]], svc.get_session(box["sid"])
            ex, heur, obs = h.ex, HeuristicNavigator(s), h.ctx.last_obs
            if model_quirk and model_quirk(box["n"], ex):
                return
            for _ in range(40):
                if ex.done:
                    return
                tool, args = heur.decide(obs, ex, 0)
                r = ex.call(tool, args)
                obs = r.obs or obs

        return C(options, driver)

    factory.handlers = None
    st = settings_with_key(tmp_path)
    svc = Service(st, claude_client_factory=factory)
    box["svc"] = svc
    return TestClient(create_app(st, svc)), box


def start_chaos_call(c, box):
    sid = c.post("/api/sessions", json={"language": "en"}).json()["id"]
    box["sid"] = sid
    c.post(f"/api/sessions/{sid}/utterance", json={"text": "payment failed"})
    approve(c, sid)
    assert c.post(f"/api/sessions/{sid}/call", json={"scenario_variant": "chaos", "seed": 7}).status_code == 202
    return sid, wait_state(c, sid, {"suspended_handoff", "registered", "failed"})


def said(c, sid):
    return [e.text for e in c.app.state.svc.bus.history(sid) if e.type == "agent_action" and (e.data or {}).get("allowed") and CANNED in e.text]


def test_resume_after_credential_request_continues_and_registers(tmp_path):
    c, box = resume_harness(tmp_path)
    with c:
        sid, s = start_chaos_call(c, box)
        assert s["state"] == "suspended_handoff"
        assert c.post(f"/api/sessions/{sid}/handoff/resolve", json={"action": "resume"}).status_code == 200
        s = wait_state(c, sid, {"registered", "failed"})
        assert s["state"] == "registered", [e.text for e in c.app.state.svc.bus.history(sid)][-8:]
        assert len(said(c, sid)) == 1
        p = box["prompts"][1]  # the resume prompt carries history, the refusal and the approved values
        assert "RESUMING" in p and "REFUSED" in p and "YOU SAID" in p and "Sharma Kirana Store" in p and "do NOT request another handoff" in p
        assert "<helpline_untrusted" in p


def test_agent_requested_handoff_resume_has_no_canned_refusal_and_is_bounded(tmp_path):
    def quirk(n, ex):  # model asks for a handoff right after the resume although nothing new was requested
        if n == 2 and not getattr(quirk, "done", False):
            quirk.done = True
            ex.call("request_human_handoff", {"reason": "mentions the OTP"})
            return True

    c, box = resume_harness(tmp_path, quirk)
    with c:
        sid, s = start_chaos_call(c, box)
        resolve = lambda: c.post(f"/api/sessions/{sid}/handoff/resolve", json={"action": "resume"})
        assert resolve().status_code == 200
        assert wait_state(c, sid, {"suspended_handoff", "registered", "failed"})["state"] == "suspended_handoff"
        assert len(said(c, sid)) == 1
        assert resolve().status_code == 200  # second suspension was agent-requested
        s = wait_state(c, sid, {"registered", "failed"})
        assert s["state"] == "registered"
        assert len(said(c, sid)) == 1  # canned refusal NOT repeated
        evs = c.app.state.svc.bus.history(sid)
        assert any((e.data or {}).get("code") == "repeated_agent_handoff" for e in evs)
        assert "RESUMING" in box["prompts"][2] and "chose to continue" in box["prompts"][2] and "REFUSED" not in box["prompts"][2]


async def test_heuristic_resume_after_credential_request_registers():
    s = mk_session()
    ex, ctx = mk_exec(s, variant="chaos")
    nav = HeuristicNavigator(s)
    await nav.run(ex)
    assert ctx.outcome == "handoff" and ctx.handoff_cause == "credential"
    ctx.outcome, ctx.handoff_cause = None, None
    res = ex.system_say(CANNED + ", PINs or passwords. Please continue without it.")
    await nav.run(ex, res.obs)
    assert ctx.outcome == "registered" and ctx.reference
