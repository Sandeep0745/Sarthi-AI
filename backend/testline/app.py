"""Sarthi team test helpline: a separate, team-controlled service with its own menu and its own reference ledger.

It is NOT a bank and NOT a phone line: it speaks a small HTTP text protocol (no audio crosses this boundary).
Run:  cd backend && uv run uvicorn testline.app:create_app --factory --port 8090
Env:  TESTLINE_DB (default ./data/testline.db), TESTLINE_MENU=standard|reordered,
      TESTLINE_DROP_AFTER_REGISTER=1 (issue the reference, then drop the line before answering).
"""
from __future__ import annotations

import os
import random
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

INSTITUTION = {"id": "team_testline", "name": "Sarthi Team Test Helpline (Simulated)"}
MENUS = {
    "standard": [("1", "card and loan queries"), ("2", "failed UPI payment complaints"), ("9", "repeating this menu")],
    "reordered": [("1", "balance enquiry"), ("2", "card and loan queries"), ("3", "failed UPI payment complaints"), ("9", "repeating this menu")],
}
ASKS = [("amount_inr", "Test line agent: what was the amount of the payment?"),
        ("txn_date", "Noted. On which date did the payment happen?"),
        ("ref", "Noted. Please share the UPI reference number, or the merchant name if you do not have it.")]


class Start(BaseModel):
    call_id: str
    variant: str | None = None


class Press(BaseModel):
    digit: str


class Say(BaseModel):
    text: str


def _obs(kind: str, text: str, awaiting: str = "none", speaker: str = "ivr", ended: bool = False) -> dict:
    return {"kind": kind, "text_en": text, "text_hi": text, "speaker": speaker, "awaiting": awaiting, "call_ended": ended}


def create_app(db_path: str | None = None, menu: str | None = None, drop_after_register: bool | None = None) -> FastAPI:
    app = FastAPI(title="Sarthi team test helpline (text protocol, simulated)")
    path = db_path or os.environ.get("TESTLINE_DB", "./data/testline.db")
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
    con.execute("CREATE TABLE IF NOT EXISTS ledger(reference_id TEXT PRIMARY KEY, call_id TEXT, created_at TEXT)")
    lock = threading.Lock()
    calls: dict[str, dict] = {}
    cfg = {"menu": menu or os.environ.get("TESTLINE_MENU", "standard"),
           "drop": drop_after_register if drop_after_register is not None else os.environ.get("TESTLINE_DROP_AFTER_REGISTER") == "1"}
    app.state.cfg = cfg

    def menu_text(m: str) -> str:
        opts = " ".join(f"Press {d} for {label}." for d, label in MENUS[m])
        return f"Welcome to the Sarthi team test helpline. This is a test line run by the Sarthi team, not a bank. {opts}"

    def call(cid: str) -> dict:
        c = calls.get(cid)
        if not c or c["ended"]:
            raise HTTPException(404, "no such call")
        return c

    @app.get("/info")
    def info():
        return {"institution": INSTITUTION, "menu": cfg["menu"], "drop_after_register": cfg["drop"], "protocol": "http-text", "audio": False}

    @app.post("/calls")
    def start(b: Start):
        m = b.variant if b.variant in MENUS else cfg["menu"]
        calls[b.call_id] = {"menu": m, "stage": "menu", "ask": 0, "ended": False}
        return _obs("menu", menu_text(m), "digit")

    @app.post("/calls/{cid}/press")
    def press(cid: str, b: Press):
        c = call(cid)
        if c["stage"] != "menu":
            return _obs("invalid", "Please speak to the agent.", "speech", "rep")
        target = next(d for d, label in MENUS[c["menu"]] if "UPI" in label)
        if b.digit == target:
            c["stage"] = "rep"
            return _obs("rep", "Test line agent here. How can I help you today?", "speech", "rep")
        return _obs("invalid", "That option is not available for this test. " + menu_text(c["menu"]), "digit")

    @app.post("/calls/{cid}/say")
    def say(cid: str, b: Say):
        c = call(cid)
        if c["stage"] == "menu":
            return _obs("invalid", menu_text(c["menu"]), "digit")
        if c["stage"] == "rep":
            c["stage"] = "asking"
            return _obs("info_request", ASKS[0][1], "speech", "rep")
        c["ask"] += 1
        if c["ask"] < len(ASKS):
            return _obs("info_request", ASKS[c["ask"]][1], "speech", "rep")
        # register: the reference is written to this line's own ledger BEFORE anything is said back
        with lock:
            while True:
                ref = f"TTL-UPI-{datetime.now(timezone.utc).year}-{random.randint(0, 999999):06d}"
                try:
                    con.execute("INSERT INTO ledger VALUES(?,?,?)", (ref, cid, datetime.now(timezone.utc).isoformat()))
                    break
                except sqlite3.IntegrityError:
                    continue
        c["stage"] = "registered"
        if cfg["drop"]:
            c["ended"] = True
            raise HTTPException(503, "line dropped after registration (test switch TESTLINE_DROP_AFTER_REGISTER)")
        return _obs("register", f"Your complaint has been registered. Your reference number is {ref}. Please note it down. This is a test line.", "none", "rep")

    @app.post("/calls/{cid}/wait")
    def wait(cid: str):
        c = call(cid)
        return _obs("hold", "Please hold.", "digit" if c["stage"] == "menu" else "speech")

    @app.post("/calls/{cid}/hangup")
    def hangup(cid: str):
        if cid in calls:
            calls[cid]["ended"] = True
        return _obs("end", "Call ended.", "none", "system", True)

    @app.get("/ledger")
    def ledger(call_id: str):
        return {"references": [r[0] for r in con.execute("SELECT reference_id FROM ledger WHERE call_id=? ORDER BY created_at", (call_id,))]}

    @app.get("/ledger/{ref}")
    def ledger_ref(ref: str):
        r = con.execute("SELECT call_id, created_at FROM ledger WHERE reference_id=?", (ref,)).fetchone()
        if not r:
            raise HTTPException(404, "unknown reference")
        return {"reference_id": ref, "call_id": r[0], "created_at": r[1]}

    return app

