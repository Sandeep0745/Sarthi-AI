"""Cross-process check: backend (SARTHI_TRANSPORT=testline) + testline service (TESTLINE_MENU=reordered, TESTLINE_DROP_AFTER_REGISTER=1).
See docs/TESTLINE.md for how to start both. Prints the reference as Sarthi recorded it and as the test line ledger holds it."""
import httpx, time, json
H = {"x-sarthi-owner": "livecheck-0123456789ab"}
c = httpx.Client(base_url="http://localhost:8043/api", headers=H, timeout=10)
sid = c.post("/sessions", json={"language": "en"}).json()["id"]
c.post(f"/sessions/{sid}/utterance", json={"text": "mera 20k ka UPI payment kal Sharma Kirana Store pe fail ho gaya, paise kat gaye, PhonePe se, Sahyog Bank. UPI ref 823456789012"})
pv = c.get(f"/sessions/{sid}/consent-preview").json()
print("consent destination:", pv["institution"]["name"])
c.post(f"/sessions/{sid}/consent", json={"decision": "approve", "complaint_version": pv["complaint_version"], "preview_digest": pv["digest"]})
run = c.post(f"/sessions/{sid}/call", json={"scenario_variant": "reordered"}).json(); print("run:", run)
for _ in range(100):
    s = c.get(f"/sessions/{sid}").json()
    if s["state"] in ("registered", "failed"): break
    time.sleep(0.2)
print("sarthi state:", s["state"], "recovery:", s.get("recovery"))
cmp = c.get(f"/complaints/{s['complaint_id']}").json() if s.get("complaint_id") else {}
print("sarthi reference:", cmp.get("reference_id"))
print("testline ledger :", httpx.get("http://localhost:8090/ledger", params={"call_id": run["run_id"]}).json())
print("testline info   :", httpx.get("http://localhost:8090/info").json())
