import time

UPI_TEXT = ("mera 20k ka UPI payment kal Sharma Kirana Store pe fail ho gaya, paise kat gaye, PhonePe se, Sahyog Bank. UPI ref 123456789012")
ELEC_TEXT = "mera bijli ka bill bahut zyada aaya hai, consumer number 1234567890, October ka bill 8500 rupaye, usually 1500 aata hai"


def new_session(client, lang="en"):
    return client.post("/api/sessions", json={"language": lang}).json()


def drive_to_confirming(client, text, lang="en"):
    s = new_session(client, lang)
    r = client.post(f"/api/sessions/{s['id']}/utterance", json={"text": text}).json()
    return s["id"], r


def approve(client, sid):
    s = client.get(f"/api/sessions/{sid}").json()
    return client.post(f"/api/sessions/{sid}/consent", json={"decision": "approve", "complaint_version": s["complaint_version"]})


def wait_state(client, sid, states, timeout=10):
    end = time.time() + timeout
    while time.time() < end:
        s = client.get(f"/api/sessions/{sid}").json()
        if s["state"] in states:
            return s
        time.sleep(0.02)
    raise AssertionError(f"timeout; state={s['state']}")


def full_journey(client, text, variant="standard", seed=7, lang="en"):
    sid, _ = drive_to_confirming(client, text, lang)
    assert approve(client, sid).status_code == 200
    r = client.post(f"/api/sessions/{sid}/call", json={"scenario_variant": variant, "seed": seed})
    assert r.status_code in (200, 202), r.text
    return sid, r.json()
