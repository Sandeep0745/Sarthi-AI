# Optional: the team test helpline

A separate service that the Sarthi team controls, with **its own menu and its own reference ledger**, used to show that Sarthi
works against a helpline it does not share code or a database with. It is **not a bank and not a phone line**: it speaks a small
HTTP **text** protocol, so no audio crosses the boundary and it must not be described as an audio call.
The default (and the judging path) remains the in-process simulator.

```bash
# terminal 1: the test line (choose the menu, and whether it drops the line right after registering)
cd backend
TESTLINE_MENU=reordered TESTLINE_DROP_AFTER_REGISTER=1 uv run uvicorn testline.app:create_app --factory --port 8090
# terminal 2: Sarthi pointed at it (UPI complaints only)
cd backend
SARTHI_TRANSPORT=testline SARTHI_TESTLINE_URL=http://localhost:8090 uv run uvicorn app.main:create_app --factory --port 8000
# terminal 3: a scripted check that prints the reference on both sides
uv run --project backend eval/testline_live_check.py   # the script expects the backend on port 8043: start terminal 2 with --port 8043
```
PowerShell: set variables with `$env:TESTLINE_MENU="reordered"` etc. before each command.

What it shows:
- The consent screen names **Sarthi Team Test Helpline (Simulated)** as the destination.
- Menu reorder (`TESTLINE_MENU=reordered`): the UPI option moves from 2 to 3; Sarthi reads the menu and presses 3.
- Disconnect after attempted registration (`TESTLINE_DROP_AFTER_REGISTER=1`): the line writes a reference to its own ledger, then
  drops before saying it. Sarthi asks that ledger and records the **same** reference, marked `recovered`. If the ledger cannot be
  read, the case is `uncertain` and Sarthi will not call again until it can check.
- `GET :8090/ledger?call_id=<run_id>` and the Sarthi receipt show the same reference.

Evidence: `eval/results/20261129T1653Z_testline_live.txt` (two processes on one PC). Tests: `backend/tests/test_testline.py`.
