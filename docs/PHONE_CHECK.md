# Real-phone microphone check (Phase 1)

Automated tests use a scripted recogniser. They prove the wiring only. This check is the evidence that a
**real human voice** reaches the complaint extractor with no paid key. One team member, about 5 minutes.

## Setup (keyless, no `.env`)
1. On the laptop: `cd backend && uv run uvicorn app.main:create_app --factory --host 0.0.0.0 --port 8000`
   and `cd frontend && npm run build && BACKEND_URL=http://localhost:8000 node .next/standalone/server.js`
   (or `docker compose up --build`).
2. Browsers allow the microphone only on `https://` or `localhost`. For a phone, either
   - Android: connect USB, enable USB debugging, open `chrome://inspect` on the laptop, add port forwarding
     `3000 -> localhost:3000`, then open `http://localhost:3000/file` on the phone; or
   - any phone: run a temporary HTTPS tunnel to port 3000 that you control. A tunnel publishes the
     page; do this only with team approval and stop it afterwards.

## Steps
1. Open `/file`. **Before tapping**, note the grey line under the mic. Expected on Chrome/Android:
   "आवाज़ पहचान: आपका ब्राउज़र (हिंदी, hi-IN) ...". Write down exactly what it says.
2. Tap the mic once, accept the PIN warning, allow microphone permission.
3. Say clearly, then stop talking: **"Kal PhonePe se do hazaar rupaye kate, lekin college ko payment nahi mili"**
4. Without touching anything, the transcript should appear under "आपने कहा" and Sarthi should ask a follow-up
   (merchant or bank). Do not type anything.
5. Open `/control` on the laptop: the event "Citizen said: ..." should carry `stt_provider: browser`.
6. Fallbacks (one try each): tap the mic and stay silent ~10 s (expect "कुछ सुनाई नहीं दिया"); deny mic
   permission in site settings and tap again (expect the typing fallback).

## Record the result here (do not fill in on someone's behalf)
| Date | Phone model | OS version | Browser + version | UI language | Route line shown | Transcript shown | Amount extracted | Pass? | Tester |
|---|---|---|---|---|---|---|---|---|---|
| | | | | | | | | | |

Known limits to note if seen: Firefox has no speech recognition (typing route is shown instead);
iOS Safari needs Siri/Dictation enabled; Chrome sends audio to Google's speech service.


# Phase 2: flagship voice journey and the 30–45 s phone shot

Open `/file?timing=1` (shows latency under the page). Hindi UI. Speak only; tap only the mic, the PIN warning once, and nothing else.

| # | Tap | Say | Expect |
|---|---|---|---|
| 1 | mic (+ PIN "समझ गया" once) | "Kal maine PhonePe se Sharma Kirana Store ko bees hazaar rupaye bheje, paise kat gaye par dukaan ko nahi mile" | Sarthi asks for the bank |
| 2 | mic | "Sahyog Bank" | Readback shows ₹20,000 and speaks it |
| 3 | mic | "Nahi, bees hazaar nahi, do hazaar rupaye" | Sarthi says "राशि ₹20,000 से बदलकर ₹2,000 किया", readback shows ₹2,000, date unchanged |
| 4 | mic | "Haan, sahi hai" | Permission screen opens and is read aloud: Sahyog Bank (simulated), exactly the listed details |
| 5 | mic | "Haan, main anumati deta hoon, call kijiye" (or tap the green button) | Simulated call runs on screen |
| 6 | – | – | Reference appears and is read out digit by digit ("शून्य, …") |

**Recording the shot (30–45 s):** phone in portrait, screen recording on with microphone audio. Start on `/file`
already past the PIN warning (do one throwaway turn earlier, then "शुरू से बताइए"). Record rows 1–4 live; for
row 5 tap the green button (clearer on video); let the call run, end on the spoken reference. Keep the
"सिम्युलेटेड" badge in frame. If a turn is misheard, stop and restart the take; do not edit words in.
Sarthi refuses to file the same complaint twice within 7 days, so for each new take change the shop name
(e.g. "Gupta Medicals", "Verma Sweets") or the day ("parson").

Record per take: phone, browser, taps, any misrecognition, and the three numbers shown with `?timing=1`
(reply shown, voice started, end-of-speech wait) for turns 1–4.

| Date | Phone / browser | Taps | Misheard turns | Reply shown ms (t1–t4) | Voice started ms (t1–t4) | Pass? | Tester |
|---|---|---|---|---|---|---|---|
| | | | | | | | |
