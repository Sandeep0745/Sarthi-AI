# Sarthi design language

## Who Sarthi is

सारथी means the one who drives for you. In the product, Sarthi is the dependable person every family has —
the nephew who knows how bank counters work and sits on hold so you do not have to.

- **Audience:** Hindi-first citizens on budget Android phones; many are older and some are new to apps. They
  have been bounced between IVR menus before and do not trust promises.
- **Primary job:** say the problem once, approve exactly what may be shared, and come away with proof.
- **Voice:** calm, short sentences, respectful "आप". Sarthi reports what it *did*, in the past tense, with evidence
  ("सारथी ने 3 दबाया — मेन्यू में असफल UPI भुगतान के लिए 3 कहा गया"). No exclamation marks, no emoji, no "AI magic",
  no apologies. It never says money was recovered.

## The idea: the call, on paper

Indian citizens trust paper: the stamped रसीद, the entry in the office register, the carbon copy. A helpline call
is the opposite — invisible, unrecorded, deniable. Sarthi turns the call into a record you can see while it
happens and keep afterwards. The visual vocabulary is borrowed from that office paper — ballpoint-blue ink,
stamp-pad violet, ruled register lines — but drawn flat and modern, with no textures or fake paper grain.

## Tokens

| Name | Hex | Use |
|---|---|---|
| Inland | `#E8EDF4` | page ground; the pale blue of an inland letter |
| Sheet | `#FFFFFF` | surfaces that hold a record |
| Ink | `#141B3D` | text; ballpoint navy, never grey-black |
| Ink-soft | `#4A5473` | helpline speech, secondary text |
| Rule | `#C9D3E3` | register lines and borders |
| Ballpoint | `#1F3BB3` | Sarthi's own actions and the primary button |
| Stamp | `#5B2A93` | proof: the verified reference stamp, "shared" marks |
| Stop | `#B42318` | stop/revoke, blocked actions |
| Hold | `#F6EFD9` | hold-music gaps in the call log (the only warm tint) |

**Meaning is carried by line style, not by colour alone**
- Solid stamp border means verified by the system (the reference was minted by the helpline ledger).
- A dashed border means not real or not sent: the "simulated" tag and escalation drafts.
- A red double rule means a blocked action.

**Type**
- Display: **Anek Devanagari**, an Indian typeface designed for Devanagari and Latin together (Ek Type). Headlines
  are set bold at a slightly condensed width (`wdth` 85), so Hindi lines stay short on a 360 px phone.
- Body: **Mukta**, also by Ek Type, so it matches Anek. Body text is at least 18 px; older eyes come first.
- Reference numbers: Anek with tabular figures and wide tracking (`wdth` 110), so they can be read aloud digit by digit.
- Not used: a serif display face, monospace for labels, or all-caps labels.

**Shape**
- Sheets: 14 px radius.
- Buttons: 12 px radius, at least 56 px tall.
- Only the mic is a circle, because it is the one thing you press with your thumb without looking.
- No drop shadows except under the mic and the stamp.

## Layout

```
mobile (primary)                    desktop, during a call
┌──────────────────────┐            ┌─────────────┬──────────────────────────┐
│ Sarthi        हिं|En │            │ What you    │ ☎ Sahyog Bank   02:14    │
│ आप एक बार बोलिए।     │            │ approved    │ ──────────────────────── │
│ कॉल सारथी करेगा।      │            │ ✓ amount    │ Helpline: menu…          │
│                      │            │ ✓ date      │        Sarthi pressed [3]│
│        (mic)         │            │ · merchant  │ ─ hold 0:12 ─            │
│ [type instead.....]  │            │             │ ✕ OTP request blocked    │
│ 1 you tell 2 approve │            │ [Stop call] │ ┌ stamp: SIMBANK-… ┐     │
│ 3 Sarthi calls       │            └─────────────┴──────────────────────────┘
└──────────────────────┘
```
- Text is left-aligned. Centring is used only for the mic.
- The call log is the hero of the product. Helpline lines sit at the left in ink-soft. Sarthi's actions sit
  indented with a ballpoint rule, and digit presses are drawn as keypad keys.
- The "what you approved" panel ticks each field the moment Sarthi says it on the call. The citizen can see
  that nothing beyond their consent left the room.

## Motion

- **The one orchestrated moment:** the reference stamp lands. It scales from 1.15 to 1, rotates −4°, and the
  ink settles, all in 380 ms.
- **Driven by the user:** the mic ring follows the real microphone level.
- **Driven by live data:** new call-log lines fade in over 150 ms.
- **Reduced motion:** with `prefers-reduced-motion`, everything is static and the stamp simply appears.

## Words

- Name things the way the citizen does: "शिकायत संख्या", not "reference ID". "रोकें", not "revoke".
- A button names its result: "अनुमति देकर कॉल शुरू करें". The confirmation repeats the same verb.
- Errors say what happened and what to do next. They never apologise and never show raw codes first.
