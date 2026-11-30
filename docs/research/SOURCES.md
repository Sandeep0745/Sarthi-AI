# Sarthi AI — Source registry

Researched 2026-11-28 (docs/research lead). Every deck, video, README or in-app claim that states a
real-world fact must cite an ID from this file. If a fact is not here, it does not go in.

Status key
- **verified** — read on the primary/official page (or an official PDF) on the "checked" date.
- **verified-secondary** — consistent across reputable secondary reports; primary page not opened (blocked or not found). Usable with "per <outlet>" attribution.
- **needs_verification** — single/aggregator source, conflicting figures, or primary text not read. Do NOT put on a slide.

## A. Grievance rules (feed `backend/app/rules/registry.yaml`)

| ID | Fact | Status | Source (URL) | Published / effective | Checked |
|---|---|---|---|---|---|
| S01 | RBI circular RBI/2019-20/67, DPSS.CO.PD No.629/02.01.014/2019-20 "Harmonisation of TAT and customer compensation for failed transactions using authorised payment systems". UPI **P2P**: "Account debited but the beneficiary account is not credited" → auto-reversal by beneficiary bank latest **T+1**; **₹100/day** beyond T+1. UPI **P2M (merchant)**: "Account debited but transaction confirmation not received at merchant location" → auto-reversal within **T+5**; **₹100/day** beyond T+5. Compensation is to be credited suo moto, without waiting for a complaint. Para 6: customer not redressed within TAT may complain under RB-IOS (as amended). | verified | https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=11693&Mode=0 | Issued 20 Sep 2019; effective 15 Oct 2019 | 2026-11-28 |
| S02 | **RB-IOS 2021 is superseded for new complaints.** RBI issued the Reserve Bank – Integrated Ombudsman Scheme, **2026** on 16 Jan 2026; in force from **1 Jul 2026**. RB-IOS 2021 continues only for complaints received before 1 Jul 2026 (and their appeals/awards). | verified | Press release: https://www.rbi.org.in/scripts/BS_PressReleaseDisplay.aspx?prid=62052 ; FAQ: https://www.rbi.org.in/Scripts/FAQView.aspx?Id=153 | 16 Jan 2026; effective 1 Jul 2026; FAQ "updated as on 1 Jul 2026" | 2026-11-28 |
| S03 | RB-IOS 2026 eligibility (RBI FAQ): must first complain to the regulated entity (RE); may approach Ombudsman if **no reply within 30 days** (or the longer period set by RBI/NPCI/card-network guidelines, if any) **or** reply unsatisfactory; Ombudsman complaint must be filed **within 90 days** after expiry of that timeline or the RE's last communication, whichever is later. Online: **https://cms.rbi.org.in**; RBI contact centre **14448** (IVRS 24x7; agents 8am–10pm Mon–Sat excl. national holidays). | verified (FAQ) | https://www.rbi.org.in/Scripts/FAQView.aspx?Id=153 | 1 Jul 2026 | 2026-11-28 |
| S04 | RB-IOS 2026 compensation changes vs 2021: consequential-loss cap ₹20 lakh → ₹30 lakh; harassment/mental anguish ₹1 lakh → ₹3 lakh; cap on disputed amount removed. | needs_verification (secondary summaries; scheme PDF not read) | https://vinodkothari.com/2026/01/rbi-integrated-ombudsman-scheme-2026-key-changes/ ; scheme PDF: https://website.rbi.org.in/documents/d/rbi/reserve-bank-integrated-ombudsman-scheme-2026-160126 | Jan 2026 | 2026-11-28 |
| S05 | RB-IOS 2021 (historical): free redress for deficiency in service by REs if not resolved satisfactorily or not replied to within 30 days. | verified (historical only) | https://website.rbi.org.in/documents/d/rbi/the-reserve-bank-integrated-ombudsman-scheme-2021 | 12 Nov 2021 | 2026-11-28 |
| S06 | NPCI UPI dispute redressal: customer raises complaint in the PSP/TPAP (UPI app); if unresolved, escalation order **PSP bank → customer's account-holding bank → NPCI**. | verified-secondary (NPCI page returned no text to our fetcher; wording matches bank-hosted copies) | https://www.npci.org.in/what-we-do/upi/dispute-redressal-mechanism ; https://www.axisbank.com/docs/default-source/default-document-library/dispute-redressal-mechanism-unified-payments-interface.pdf | n/a (living page) | 2026-11-28 |
| S07 | NPCI helpline 1800-120-1740 | needs_verification (aggregator only) | https://www.bajajfinserv.in/upi-customer-care-number | — | 2026-11-28 |
| S08 | Electricity (Rights of Consumers) Rules, 2020 — G.S.R. 818(E), Ministry of Power, under s.176 Electricity Act 2003; in force on gazette publication **31 Dec 2020**; covers billing & payment, disconnection, standards of performance, compensation, call centre, and grievance redressal via **CGRF** (with consumer representatives). First amendment G.S.R. 448(E), 28 Jun 2021. | verified-secondary (gazette copy hosted by state regulators; PIB page 403 to our fetcher) | Gazette copy: https://merc.gov.in/wp-content/uploads/2022/07/1.-Gazette_Electricity-Rights-of-Consumers-Rules-2020-1.pdf ; PIB: https://pib.gov.in/PressReleasePage.aspx?PRID=1682384 | 31 Dec 2020 | 2026-11-28 |
| S09 | CGRF and Electricity Ombudsman are created under Electricity Act 2003 s.42(5)–(8); procedures/timelines are **state-specific** (UPERC regulations for UP: UPERC (CGRF) Regulations 2022, dated 31 Aug 2022). | verified-secondary (regulation listing only; text not read) | https://cer.iitk.ac.in/ERC_Hub/ercs?erc=UPERC | 31 Aug 2022 | 2026-11-28 |
| S10 | UP CGRF decision deadline (45/60/90 days?) and Ombudsman appeal window (30 days?) | **needs_verification — sources conflict.** Keep `verification: needs_verification` in registry; do not state a number. | aggregators (complainthub.org) — not citable | — | 2026-11-28 |
| S11 | UPPCL (Uttar Pradesh Power Corporation Ltd) helpline **1912**: 95,11,309 complaints received 1 Apr 2025–11 Apr 2026, 98.88% reported resolved; incl. **8,87,131 bill-revision** complaints and 13,80,039 meter complaints. Figures are official statements as reported, not independently audited. | verified-secondary (news, quoting UPPCL) | https://www.millenniumpost.in/nation/helpline-1912-becomes-a-support-system-for-electricity-consumers-around-99-complaints-resolved-in-2025-26-655830 | 13 Apr 2026 | 2026-11-28 |

## B. Market / population

| ID | Fact | Status | Source | Published | Checked |
|---|---|---|---|---|---|
| S20 | UPI monthly volume 2026: Aug **24.51 bn** txns (₹29.82 lakh cr), Sep **24.07 bn**; FY26 total ~**21,860 crore** (≈218.6 bn) txns. Definition: NPCI-reported UPI financial transactions (all P2P+P2M). | verified-secondary (NPCI stats page did not render for our fetcher) | https://www.freepressjournal.in/india/upi-transactions-hit-record-2451-billion-in-august-festive-demand-drives-growth ; https://www.businesstoday.in/india/story/upi-processes-21860-crore-transactions-in-fy26-peak-growth-seen-in-dec-jan-months-523412-2026-03-31 ; primary: https://www.npci.org.in/what-we-do/upi/product-statistics | Sep–Oct 2026; 31 Mar 2026 | 2026-11-28 |
| S21 | RBI Ombudsman: **13,34,244** complaints in FY2024-25 (+13.55% vs 11,75,075 in FY24); 91.22% lodged digitally; loans & advances top category. Limitation: covers all RE complaints, not UPI only; no clean UPI share extracted. | verified-secondary | https://www.tribuneindia.com/news/business/rbi-ombudsman-sees-13-34-lakh-complaints-in-fy25-loans-credit-cards-dominate ; primary: https://rbi.org.in/Scripts/PublicationsView.aspx?id=23441 | 1 Dec 2025 | 2026-11-28 |
| S22 | India population aged 60+: ~**138 million** in 2021 (10.1%), projected **~194 million** (13.1%) in 2031. Definition: projections by Technical Group on Population Projections 2011–2036 — estimates, not census counts. | verified-secondary | MoSPI/NSO "Elderly in India 2021"; https://theprint.in/india/indias-elderly-population-to-rise-41-over-next-decade-to-touch-194-mn-in-2031-govt-report/710476/ | Aug 2021 | 2026-11-28 |
| S23 | LASI Wave 1 (2017-18; exec summary Jan 2021): "Three-fifths of the older adult women and a third of the older adult men age 45 and above have **never attended school**"; no-schooling higher among women 60+. Limitation: age 45+ sample, 2017-18 fieldwork. | verified (read PDF) | https://iipsindia.ac.in/sites/default/files/LASI_India_Executive_Summary_0.pdf (p. 9) | Jan 2021 | 2026-11-28 |
| S24 | Census 2011: **43.63%** report Hindi as mother tongue (~52.8 crore); 121 languages, 22 Scheduled; 96.71% have a Scheduled language as mother tongue. Limitation: 2011 data (no later language census). | verified-secondary | Census 2011 language tables (ORGI): https://censusindia.gov.in/nada/index.php/catalog/10226 | 2018 release | 2026-11-28 |
| S25 | CSC network: **5.67 lakh** functional CSCs (rural+urban) as of Oct 2025, of which **4.41 lakh** at Gram Panchayat level. | verified-secondary (PIB page 403 to fetcher; quoted in search index) | https://pib.gov.in/PressReleasePage.aspx?PRID=2202905 | ~Dec 2025 | 2026-11-28 |

## C. Customer-service friction

| ID | Fact | Status | Source | Published | Checked |
|---|---|---|---|---|---|
| S30 | Genesys India CX report: inability to reach a human agent is Indian consumers' top service frustration. | needs_verification (headline seen in search; exact % not read) | https://www.genesys.com/en-sg/company/newsroom/announcements/new-genesys-report-finds-indian-consumers-demand-more-from-customer-service-with-quality-and-personalisation-driving-loyalty | 2025 | 2026-11-28 |
| S31 | No LocalCircles IVR survey found. Do not cite "X% Indians struggle with IVR" without a source. | not found | — | — | 2026-11-28 |

## D. Voice AI landscape / competitors

| ID | Fact | Status | Source | Published | Checked |
|---|---|---|---|---|---|
| S40 | Wispr Flow India (TechCrunch, 9 May 2026): India is its fastest-growing and 2nd-largest market; Hinglish model; Android launch Feb 2026; India 14% of installs (Sensor Tower, Oct 2025–Apr 2026); India price ₹320/mo on annual plan. Company-stated growth figures are claims. | verified-secondary | https://techcrunch.com/2026/05/09/voice-ai-in-india-is-hard-wispr-flow-is-betting-on-it-anyway/ | 9 May 2026 | 2026-11-28 |
| S41 | Google "Call for Me" (Gemini, experimental, US-only Pixel 11 + paid tier, Sep 2026 preview): calls businesses, navigates menus, waits on hold, introduces itself as AI, refuses payments/passwords. Older: Hold for Me, Direct My Call. **Closest citizen-side competitor**; not available in India. | verified-secondary | https://support.google.com/phoneapp/answer/10071878 ; https://hothardware.com/news/google-gemini-call-businesses-wait-on-hold | Sep 2026 | 2026-11-28 |
| S42 | Institution-side Indian voice AI: Exotel (agentic outbound CX calls), Sarvam (voice agents), Bolna (YC voice AI for India), Karta AI ($3M seed, BFSI inbound), Arrowhead AI (BFSI), CoRover/IRCTC AskDisha. All serve the **institution** side. | verified-secondary | https://exotel.com/newsroom/exotel-powers-indias-first-fully-agentic-ai-voice-call/ ; https://www.sarvam.ai/products/conversational-agents ; https://www.ycombinator.com/launches/OVc-bolna-voice-ai-for-india ; https://inc42.com/buzz/karta-ai-raises-3-mn-to-automate-inbound-calls-for-bfsi-players/ | 2024–2026 | 2026-11-28 |

## E. Platform/vendor terms (affect product, not deck)

| ID | Fact | Status | Source | Checked |
|---|---|---|---|---|
| S50 | ElevenLabs Free plan: 10,000 credits/month; **non-commercial use with attribution** (no commercial licence). | verified-secondary (official billing doc snippet) | https://elevenlabs.io/docs/overview/administration/billing ; https://elevenlabs.io/pricing | 2026-11-28 |
| S51 | Hackathon rules ("India Runs on Voice", Scaler × Wispr Flow) | [Event page](https://hackos.scaler.com/wispr/) · [Round 2 dashboard FAQ](https://hackos.scaler.com/wispr/dashboard.html) · see `context/submission_rules.md` for conflicting cutoff dates | — | 2026-11-28 |
