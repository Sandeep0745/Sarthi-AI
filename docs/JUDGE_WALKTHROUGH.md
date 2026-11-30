# Judge walkthrough (about five minutes)

Everything below runs keyless: no `.env`, no API keys. All helplines, institutions and reference numbers are **simulated**.

## 1. Start
```bash
docker compose up
```
Open **http://localhost:3000/file** (citizen) and **http://localhost:3000/control** (Judge Control Room).
Health: http://localhost:8000/api/health shows `"mode": "keyless"` and `"speech": {"server_stt": false, ...}`.

## 2. Citizen journey, by voice (Chrome) or by typing
1. Under the mic, a grey line says where your voice goes (the browser's own speech recognition).
2. Say or type: *"Kal PhonePe se Sharma Kirana Store ko bees hazaar rupaye bheje, paise kat gaye par dukaan ko nahi mile"*.
   Sarthi asks only what is missing (the bank).
3. Correct it: *"Nahi, bees hazaar nahi, do hazaar rupaye"*. The readback changes to ₹2,000 and Sarthi says what changed.
4. *"Haan, sahi hai"* opens one permission preview (destination, exact details, actions). A bare "haan" is not permission;
   press the green button.
5. Watch the simulated call; the verified reference is read out digit by digit and appears on the receipt.
6. Optional: pick **ਪੰਜਾਬੀ** (or Tamil, Bengali…) in the language menu and repeat; switch to Hindi mid-case and the complaint
   stays the same.

## 3. Judge Control Room (`/control`)
- **Run with sample complaint** on the `reordered` or `chaos` menu: every key press, safety decision and the reference stream
  live. On `scam`, Sarthi Shield stops the call.
- **Sarthi Shield: held-out evaluation**: before/after numbers on a pre-registered set, and the lines still missed.
- **Usability evaluation**: dashboard computed from data rows. The rows shown are **synthetic demonstration data**, labelled
  as such; real participant testing is pending.

## 4. Sarthi Shield on the citizen screen
Open **http://localhost:3000/file?helpline=scam** (the `helpline` switch picks the simulated helpline variant for that visit;
`reordered` and `chaos` also work). File the same complaint, approve, and the simulated representative asks for a refund fee
and a remote-access app. The Shield card lists: the suspicious request, scam category, risk and explanation, the action blocked,
the information protected, the call suspended, the warning in the citizen's language, safe next steps, and the audit-trail
event number.

## 5. Where the evidence is
| What | File |
|---|---|
| Every claim with its status | `CLAIMS.md` |
| All measured results, one table | `docs/EVALUATION.md` |
| Shield evaluation method and failures | `docs/SHIELD_EVALUATION.md` |
| Languages: what is tested and what awaits fluent review | `docs/LANGUAGES.md` |
| Usability: protocol, synthetic vs real | `docs/USABILITY_TEST.md` |
| Wispr Flow development evidence (currently 0 verified) | `docs/built-with-wispr.md` |

## What is not claimed
No real calls, no real banks, no money recovered, no real participant results yet, no fluent-speaker verification of the
regional languages yet, and no verified Wispr Flow session yet.
