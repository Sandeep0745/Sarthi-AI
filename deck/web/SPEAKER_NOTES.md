# Sarthi AI deck: speaker notes

About 4 minutes at 135 words a minute. The gutter clock on each slide is the cue time. Every figure is from `docs/DECK_FACTS.md` or `eval/results/latest.md`. Rameshwar ji is illustrative.

**00:00 The promise.** When a bank answers a call, it has software on its side. What does the caller have? Sarthi gives the citizen an agent of their own. You speak once; Sarthi makes the calls. (In Hindi: aap ek baar boliye, call Sarthi karega.) Today those calls happen inside our simulator, and the reference you see is simulated.

**00:15 Rameshwar ji.** Picture Rameshwar ji, an illustrative retired teacher in Gorakhpur. Twenty thousand rupees leave his account for his granddaughter's college fee; the college sees no confirmation. Then his electricity bill doubles. He knows what went wrong. Now he has to learn two complaint systems.

**00:35 Scale.** He is not alone. The RBI Ombudsman received 13.3 lakh complaints last year. UP's 1912 helpline logged about 95 lakh. And 138 million Indians are over sixty. These are volumes, not failure rates.

**00:55 The rules.** The rules are already on a clock: T+5 for a failed merchant payment, then ₹100 a day; thirty days for the bank to reply, then the Ombudsman. A rule existing does not mean a citizen gets it.

**01:10 Four steps.** He says it once. Sarthi reads it back and lists exactly what it may share. The agent makes the call. He keeps the receipt.

**01:30 Readback and consent.** On screen he sees each field he is authorising. Consent covers this version of this complaint. OTP and PIN are never on the list.

**01:50 Control room.** Judges can open `/control` and watch every tool call, its rationale and the safety gateway. The reference is checked against the simulator's ledger before it is saved.

**02:05 Evaluation.** We kept changing the menu: reordered options, an extra submenu, a sudden OTP request. Our keyless navigator registered 24 of 24. A fixed key sequence managed 8. Live Claude also registered 24 of 24 in a separate run.

**02:25 Sarthi Shield.** When the call turns risky, Sarthi stops. OTP requests, refund fees, AnyDesk, QR codes, safe accounts, personal WhatsApp: the gateway catches them in code, pauses the call and tells him in Hindi. 39 tests cover it, including warnings that must not trigger it. It is rule-based and verified on the simulator only.

**02:45 Why now.** Voice now works on both ends. The citizen speaks Hinglish; the helpline speaks a menu. Google's Call for Me proves the pattern in the US, but not in India or Indian languages.

**02:55 Languages.** Today Sarthi works in English, Hindi and Hinglish, the way people actually talk. Hindi alone is the mother tongue of 43.6% of Indians, and the Constitution lists 22 scheduled languages. Next we plan to add 10+ Indian languages: Bengali, Marathi, Telugu, Tamil, Gujarati, Kannada, Malayalam, Punjabi, Odia and Bhojpuri. The agent and the safety gateway stay the same; each language needs speech recognition, a translated readback and native-speaker testing. That is a roadmap, not built yet.

**03:00 Market.** We count from the counter up: ten centres, four cases a month, fifty rupees from a sponsor. Twenty-four thousand rupees a year. The nationwide ceiling is ₹136 crore. These are assumptions; nothing is contracted.

**03:15 Alternatives.** Others help institutions answer. Sarthi helps the citizen ask, and keeps consent, call, reference and draft in one record.

**03:30 Who pays.** A sponsor pays per completed case; the citizen pays nothing. We propose eight weeks in Mau and Ballia, ten centres, eighty simulated completions, measuring completion, time and where people need help.

**03:50 Tech and trust.** Claude chooses the next action; our code decides whether it is allowed. No real calls yet: that needs a telephony provider and a willing institution. Registered, resolved and refunded are three different things.

**04:10 The ask.** We are asking for introductions to service-counter operators in two districts, and one sponsor. The promise to Rameshwar ji is small: say it in your own words, and leave knowing what happens next.
