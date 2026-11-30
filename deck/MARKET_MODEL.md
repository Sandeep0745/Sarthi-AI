# Sarthi AI | Market and unit economics

**Decision under test.** A community sponsor pays ₹50 per completed assisted case. Citizens pay ₹0. An operator introduces Sarthi, explains independent official options, verifies consent and helps the citizen keep a receipt. This is a proposed service with zero contracted sites or sponsors. The sponsor would buy assistance and an auditable handoff. Paying per recovered rupee or per escalation would create a poor incentive.

## What counts as one case

One unique domestic failed UPI merchant payment or disputed electricity bill, presented by a citizen seeking help at a participating centre. At authorized launch the deliverable would be a citizen-approved case summary, a provider-confirmed reference or acknowledged human handoff, and next steps. Duplicate visits, repeated calls, abandoned attempts and auto-reversed payments screened out before intake earn no additional fee. Sponsors would approve the definition before enrollment. In shadow testing, only simulated receipts and completion counts exist.

## An assisted-channel opportunity

Annual gross service revenue = active centres × eligible cases presented per centre per month × share reaching a sponsor-covered completion × 12 × sponsor fee per completion. The planning base assumes eight relevant presentations monthly and four paid completions (50%). Both figures require observation. The centre count comes from government reporting on functioning Common Services Centres as of 31 October 2025. It is a stock of possible locations. No sites have been secured. [Lok Sabha, question 2842, 17 December 2025](https://sansad.in/getFile/loksabhaquestions/annex/186/AU2842_gC4aMr.pdf?source=pqals)

| Annual scenario | Sites | Eligible presentations | Completed cases | Gross service revenue at ₹50 |
|---|---:|---:|---:|---:|
| TAM, nationwide assisted-channel ceiling | 567,000 | 54,432,000 | 27,216,000 | ₹136.08 crore |
| SAM, Mau + Ballia district ceiling | 2,626 | 252,096 | 126,048 | ₹63.024 lakh |
| SOM, 10-site pilot footprint at steady state | 10 | 960 | 480 | ₹24,000 |

The district ceiling comprises 1,127 centres in Mau and 1,499 in Ballia. These eastern Uttar Pradesh districts give a single-state testing ground for the electricity workflow. Service in Hindi must first be tested with residents who use Bhojpuri or other varieties. National deployment would require localized rules, languages, payer budgets, authorization and acquisition. The 10-site footprint represents 0.38% of district centres. An eight-week trial targets 80 completions across those ten sites using two planning months. ₹4,000 would be equivalent trial billings if a sponsor paid the test price. An unpaid shadow pilot would generate zero revenue.

| Demand sensitivity at ₹50 | Billable completions per site/month | National ceiling/year | Two-district ceiling/year | Ten active sites/year |
|---|---:|---:|---:|---:|
| Low | 2 | ₹68.04 crore | ₹31.512 lakh | ₹12,000 |
| Base | 4 | ₹136.08 crore | ₹63.024 lakh | ₹24,000 |
| High | 8 | ₹272.16 crore | ₹126.048 lakh | ₹48,000 |

A 20% fall in fee or in active sites reduces revenue by 20% at constant throughput. Actual presentations may cluster at very few sites. We would log consecutive eligible and ineligible visits, duplicates, opt-outs, sponsor coverage and completions by centre. Headcount, transaction value and time spent on hold do not enter the calculation.

## Cost of a future authorized case

The actual prototype uses simulated helplines and SQLite. The live in-process matrix recorded $0.0308 of SDK navigation cost across 16 simulated runs, roughly $0.0019 per run. The full-voice API check synthesized three phrases totaling 69 characters. Repeats came from cache with the ledger still at 69. The free-tier ledger caps synthesis and the spike used synthetic audio for transcription. These are component observations. An end-to-end cost for a representative live citizen complaint remains unmeasured. [Live evaluation and raw files](../eval/results/latest.md)

Illustrative rupees per attempt unless marked otherwise. A paid attempt may need retries. The multiplier allocates *all* starts, including wasted or abandoned attempts, over completed cases. The operator earns the assumed distribution share once per completed case.

| Driver | Lean | Base | Stress |
|---|---:|---:|---:|
| Model and tool turns | 1.00 | 2.00 | 4.00 |
| Speech recognition and synthesis | 2.00 | 4.00 | 8.00 |
| Telephony including hold | 2.00 | 4.00 | 9.00 |
| Central human support | 2.00 | 3.00 | 8.00 |
| Hosting, event storage and monitoring | 1.00 | 1.00 | 1.00 |
| Total per attempt | 8.00 | 14.00 | 30.00 |
| Attempts charged to one completion | 1.10 | 1.25 | 1.60 |
| Centre distribution per completion | 8.00 | 10.00 | 10.00 |
| **Variable cost per completion** | **16.80** | **27.50** | **58.00** |
| Contribution at ₹50 | ₹33.20 | ₹22.50 | −₹8.00 |
| Contribution as % of fee | 66.4% | 45.0% | −16.0% |

**Worked base case.** ₹14 × 1.25 + ₹10 = ₹27.50. Fee sensitivity at this cost gives ₹12.50 contribution at ₹40, ₹22.50 at ₹50, ₹32.50 at ₹60. At ten sites the base case contributes ₹10,800 annually before fixed costs. One site contributes only ₹1,080/year at four monthly cases. A high-touch sales visit per operator is unlikely to scale at that yield. Test sponsoring a group of centres and measure sponsor acquisition, centre activation and renewal costs separately.

**How to replace allowances with quotes.** For planning only, assume ₹90/USD. Anthropic lists $0.10 per million input tokens and $0.50 per million output tokens for Haiku 5.5 prompts up to 100k tokens. Across multiple turns, 100k input plus 10k output tokens at those rates gives ₹1.35 before retries, cache pricing and taxes. ElevenLabs lists $0.05/1,000 Flash/Turbo characters and $0.22/hour Scribe v2. Assuming 700 uncached characters and 2.5 minutes of transcribed speech gives about ₹3.98. A four-minute leg at an assumed ₹1/min gives ₹4 carrier spend. Central support assumes one minute at ₹180/hour. Speed, character count, call legs, billing pulses, human minutes and FX are planning inputs. Exotel excludes voice streaming from listed phone-system plans. Obtain an all-in quote. Confirm a commercial voice licence and any minimum commitment. [Haiku pricing](https://www.anthropic.com/claude-haiku-5-5) · [ElevenLabs API pricing](https://elevenlabs.io/pricing/api) · [ElevenLabs licensing](https://elevenlabs.io/docs/overview/administration/billing) · [Exotel plans](https://exotel.com/pricing/business-phone-system/)

Contribution excludes tax, sales, product development, partner onboarding, compliance, fixed number rental, monthly vendor minimums and management overhead. For each provider, reconcile invoice line items, retries, cached characters, failed calls and operator time against distinct completed cases. Obtain a net-of-tax sponsor budget. Low volumes could make minimum charges dominate.

## Pilot and commercial gates

1. Seek a community sponsor, ten operators split between Mau and Ballia, and a bank and a distribution utility willing to define an authorized handoff. Introductions and discussions are the ask. Explain the free official channels at intake. Test the workflow on fictional cases first.
2. With permissions and safety fixes in place, compare active citizen minutes and case completion against the ordinary assisted process by workflow and site. Log every eligible presentation and invite a comparable group to use ordinary help. Small samples and self-selection limit causal inference. Verify registration and any eventual resolution separately against an institutional record with the citizen's consent.
3. Measure completed cases per active site per month, variable cost per completion, sponsor willingness to pay, operator take-home and citizen comprehension of consent. Check repeat purchases from the sponsor. Seek a paid renewal at a fee above the observed all-in case cost.

A consumer freemium offer could provide self-serve guidance alongside paid assistance, but willingness to pay is unknown and public routes are free. A bank or utility could later sponsor assistance if it accepts transparent data sharing and permits citizens to escalate complaints against it. A community sponsor is the first hypothesis because its payment need not depend on the institution being challenged. The limited revenue per site makes a broader business contingent on common integrations, more proven workflows and efficient distribution.
