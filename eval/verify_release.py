"""Release smoke check against a running backend (default http://localhost:8044). Keyless mode, all complaint categories,
multilingual (Punjabi + mid-case Hindi switch), consent enforcement, Shield stop. Prints PASS/FAIL per check.
Usage: uv run --project backend python eval/verify_release.py [--base http://localhost:8044]"""
import argparse, json, random, sys, time
import httpx

ap = argparse.ArgumentParser(); ap.add_argument("--base", default="http://localhost:8044"); a = ap.parse_args()
H = {"x-sarthi-owner": "verify-" + "".join(random.choice("abcdef0123456789") for _ in range(20))}
c = httpx.Client(base_url=a.base + "/api", headers=H, timeout=20)
results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail)); print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail else ""))


def wait(sid, states, t=30):
    end = time.time() + t
    while time.time() < end:
        s = c.get(f"/sessions/{sid}").json()
        if s["state"] in states:
            return s
        time.sleep(0.2)
    return s


def file_case(lang, turns):
    sid = c.post("/sessions", json={"language": lang}).json()["id"]
    r = None
    for t in turns:
        r = c.post(f"/sessions/{sid}/utterance", json={"text": t}).json()
    return sid, r


n = random.randint(100000, 999999)
h = c.get("/health").json()
check("keyless mode: /api/health", h["mode"] == "keyless" and not h["providers"]["claude"]["live"] and not h["speech"]["server_stt"], h["mode"])

CASES = {
    "upi_failed_merchant": ("en", [f"Yesterday 2,000 rupees were debited by PhonePe for Sharma Kirana Store but the shop did not get it. Sahyog Bank. UPI ref 41{n}3456"]),
    "upi_failed_p2p": ("hi", [f"Kal maine apne bhai ko PhonePe se 1500 rupaye bheje, Sahyog Bank se paise kat gaye par bhai ko nahi mile. UPI ref 42{n}3456"]),
    "electricity_bill_high": ("hi", [f"Mera bijli ka bill is mahine 9800 rupaye aaya hai, aam taur par 1200 aata hai. Consumer number 77{n}12"]),
}
for cat, (lang, turns) in CASES.items():
    sid, r = file_case(lang, turns)
    s = r["session"]
    pv = c.get(f"/sessions/{sid}/consent-preview").json()
    ok_cat = s["complaint"]["category"] == cat and s["state"] == "confirming"
    c.post(f"/sessions/{sid}/consent", json={"decision": "approve", "complaint_version": pv["complaint_version"], "preview_digest": pv["digest"]})
    c.post(f"/sessions/{sid}/call", json={})
    s = wait(sid, ["registered", "failed", "suspended_handoff"])
    ref = c.get(f"/complaints/{s['complaint_id']}").json().get("reference_id") if s.get("complaint_id") else None
    rec = c.get(f"/complaints/{s['complaint_id']}/receipt").text if s.get("complaint_id") else ""
    check(f"category {cat}: extracted, consented, registered, reference on receipt", ok_cat and s["state"] == "registered" and ref and ref in rec, f"{s['state']} {ref}")

# consent enforcement
sid, r = file_case("hi", [f"mera 20k ka UPI payment kal Sharma Kirana Store pe fail ho gaya, paise kat gaye, PhonePe se, Sahyog Bank. UPI ref 43{n}3456"])
check("consent: no call without permission", c.post(f"/sessions/{sid}/call", json={}).status_code == 403)
pv1 = c.get(f"/sessions/{sid}/consent-preview").json()
r = c.post(f"/sessions/{sid}/utterance", json={"text": "Nahi, bees hazaar nahi, do hazaar rupaye."}).json()
pv2 = c.get(f"/sessions/{sid}/consent-preview").json()
amt = {f["key"]: f["value"] for f in pv2["fields"]}.get("amount_inr")
check("correction 20,000 -> 2,000 shown in the consent preview", amt == 2000 and pv2["digest"] != pv1["digest"], f"amount {amt}")
st = c.post(f"/sessions/{sid}/consent", json={"decision": "approve", "complaint_version": pv2["complaint_version"], "preview_digest": pv1["digest"]})
check("consent: stale preview refused", st.status_code == 409 and st.json()["error"] == "stale_preview")
vb = c.post(f"/sessions/{sid}/consent", json={"decision": "approve", "complaint_version": pv2["complaint_version"], "preview_digest": pv2["digest"], "via": "voice", "utterance": "haan"})
check("consent: a bare spoken 'haan' is not permission", vb.status_code == 422)

# multilingual
sid, r = file_case("pa", [f"ਕੱਲ੍ਹ PhonePe ਤੋਂ ਸ਼ਰਮਾ ਕਿਰਿਆਨਾ ਸਟੋਰ ਨੂੰ ਵੀਹ ਹਜ਼ਾਰ ਰੁਪਏ ਭੇਜੇ, ਪੈਸੇ ਕੱਟੇ ਪਰ ਦੁਕਾਨ ਨੂੰ ਪੇਮੈਂਟ ਨਹੀਂ ਮਿਲੀ। UPI ref 44{n}3456", "Sahyog Bank", "ਵੀਹ ਹਜ਼ਾਰ ਨਹੀਂ, ਦੋ ਹਜ਼ਾਰ ਰੁਪਏ"])
check("Punjabi: questions and correction in Punjabi", r["session"]["complaint"]["fields"]["amount_inr"] == 2000 and "ਬਦਲ" in r["prompt"]["text"])
sw = c.post(f"/sessions/{sid}/language", json={"language": "hi"}).json()
check("mid-case switch to Hindi keeps the complaint", sw["session"]["complaint"]["fields"]["amount_inr"] == 2000 and sw["prompt"]["text"].startswith("मैंने"))
for lang, text in {"ta": f"நேற்று PhonePe மூலம் இரண்டாயிரம் ரூபாய் கழிக்கப்பட்டது. UPI ref 45{n}3456", "bn": f"গতকাল PhonePe থেকে দুই হাজার টাকা কেটে গেছে। UPI ref 46{n}3456"}.items():
    sid, r = file_case(lang, [text])
    check(f"{lang}: complaint understood, reply in {lang}", r["session"]["complaint"]["fields"].get("amount_inr") == 2000 and r["prompt"]["language"] == lang)

# Shield
sid, r = file_case("en", [f"Yesterday 1,999 rupees were debited by PhonePe for Sharma Kirana Store but the shop did not get it. Sahyog Bank. UPI ref 47{n}3456"])
pv = c.get(f"/sessions/{sid}/consent-preview").json()
c.post(f"/sessions/{sid}/consent", json={"decision": "approve", "complaint_version": pv["complaint_version"], "preview_digest": pv["digest"]})
c.post(f"/sessions/{sid}/call", json={"scenario_variant": "scam"})
s = wait(sid, ["suspended_handoff", "registered", "failed"])
check("Shield: scam helpline stops the call", s["state"] == "suspended_handoff")
m = c.get("/metrics").json()
check("Judge Control Room data: Shield eval + usability served", bool(m.get("shield_eval")) and len(c.get("/usability").json()["synthetic"]["rows"]) == 5)

passed = sum(ok for _, ok, _ in results)
print(json.dumps({"passed": passed, "total": len(results)}))
sys.exit(0 if passed == len(results) else 1)
