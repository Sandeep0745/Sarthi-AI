// Runs against the REAL keyless backend via the production frontend build. See playwright.real.config.ts.
import { expect, test, type Page } from "@playwright/test";
import { fakeSpeech } from "./fakeSpeech";

const uniq = () => Math.floor(Math.random() * 8000) + 1000; // unique per test: backend has a 7-day duplicate guard
const typed = (page: Page) => page.getByLabel(/या लिखकर बताइए|यहाँ लिखिए/);
async function say(page: Page, text: string) {
  await typed(page).fill(text);
  await page.getByRole("button", { name: "भेजें" }).click();
}
/** The citizen UI always asks for the standard IVR; pick a variant by rewriting the /call body. */
async function forceVariant(page: Page, variant: string) {
  await page.route("**/api/sessions/*/call", async (route) => {
    const body = JSON.parse(route.request().postData() || "{}");
    await route.continue({ postData: JSON.stringify({ ...body, scenario_variant: variant }), headers: { ...route.request().headers(), "content-type": "application/json" } });
  });
}

test("UPI Hinglish journey on the reordered IVR: clarify, readback, consent, live call, reference, tracker, receipt", async ({ page, context }) => {
  const amount = 10_000 + uniq();
  await forceVariant(page, "reordered");
  await page.goto("/file");
  await say(page, `Kal shaam ${amount.toLocaleString("en-IN")} rupaye UPI se kat gaye lekin nahi pahunche`);
  // backend asks follow-ups (merchant, then bank) until the complaint is complete
  await expect(page.getByTestId("prompt")).toBeVisible();
  for (let i = 0; i < 4 && !(await page.getByTestId("readback").isVisible()); i++) {
    const q = (await page.getByTestId("prompt").innerText()).toLowerCase();
    await say(page, /बैंक|bank/.test(q) ? "SBI bank" : "Sharma Kirana Store");
    await expect(page.getByTestId("prompt").or(page.getByTestId("readback"))).toBeVisible();
    await page.waitForTimeout(400);
  }
  await expect(page.getByTestId("readback")).toContainText(amount.toLocaleString("en-IN"));
  await page.getByRole("button", { name: "हाँ, सही है" }).click();
  await expect(page.getByTestId("consent")).toContainText(/Sahyog Bank.*सिम्युलेटेड/);
  await page.getByRole("button", { name: /अनुमति देता हूँ/ }).click();

  await expect(page.getByRole("heading", { name: "सारथी आपके लिए कॉल पर है" })).toBeVisible();
  await expect(page.getByTestId("live-current")).toBeVisible();
  await expect(page.getByTestId("outcome")).toBeVisible({ timeout: 45_000 });
  const ref = await page.getByTestId("reference-id").innerText();
  expect(ref).toMatch(/SIMBANK-UPI-2026-\d{6}/);

  await page.getByRole("link", { name: "मेरी शिकायतें" }).click();
  await expect(page.getByTestId("complaint-row").filter({ hasText: ref }).first()).toBeVisible();
  await page.getByTestId("complaint-row").filter({ hasText: ref }).first().click();
  await expect(page.getByTestId("reference-id")).toContainText(ref);
  await page.getByTestId("ask-status").click();
  await expect(page.getByTestId("status-answer")).toBeVisible();

  const href = await page.getByRole("link", { name: /रसीद/ }).first().getAttribute("href");
  expect(href).toContain("/receipt");
  const res = await context.request.get(new URL(href!, page.url()).toString());
  expect(res.ok()).toBeTruthy();
  expect(res.headers()["content-type"]).toContain("text/html");
  expect(await res.text()).toContain(ref);
});

test("electricity journey on the chaos IVR: credential handoff card, resume, registered", async ({ page }) => {
  const cn = String(300_000_000_000 + uniq() * 104_729);
  await forceVariant(page, "chaos");
  await page.goto("/file");
  await say(page, `Mera bijli ka bill is mahine 4,800 rupaye aaya hai, jabki aam taur par 1,500 aata hai. Consumer number ${cn} hai.`);
  await expect(page.getByTestId("readback")).toContainText("4,800");
  await page.getByRole("button", { name: "हाँ, सही है" }).click();
  await expect(page.getByTestId("consent")).toContainText("Gorakh Vidyut Seva");
  await page.getByRole("button", { name: /अनुमति देता हूँ/ }).click();

  const handoff = page.getByTestId("handoff");
  await expect(handoff).toBeVisible({ timeout: 45_000 });
  await expect(handoff).toContainText("OTP");
  await handoff.getByRole("button", { name: "बिना OTP के जारी रखें" }).click();

  await expect(page.getByTestId("outcome")).toBeVisible({ timeout: 60_000 });
  await expect(page.getByTestId("reference-id")).toContainText(/SIMVIDYUT-BILL-/);
});

test("duplicate complaint is explained instead of hanging on a call that never starts", async ({ page }) => {
  const amount = 10_000 + uniq();
  const run = async () => {
    await page.goto("/file");
    await page.evaluate(() => sessionStorage.clear());
    await page.reload();
    await say(page, `Maine Sharma Kirana Store ko ${amount} rupaye UPI se bheje, SBI bank account se kat gaye, kal`);
    await expect(page.getByTestId("readback")).toBeVisible();
    await page.getByRole("button", { name: "हाँ, सही है" }).click();
    await page.getByRole("button", { name: /अनुमति देता हूँ/ }).click();
  };
  await run();
  await expect(page.getByTestId("outcome")).toBeVisible({ timeout: 45_000 });
  await run();
  await expect(page.getByTestId("duplicate")).toBeVisible({ timeout: 15_000 });
  await expect(page.getByRole("link", { name: "पुरानी शिकायत देखें" })).toBeVisible();
});

test("mobile 390: no horizontal scroll across home, consent-free pages and control", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  for (const path of ["/", "/complaints", "/control"]) {
    await page.goto(path);
    await page.waitForLoadState("networkidle");
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(overflow, path).toBeLessThanOrEqual(0);
  }
  await page.goto("/file");
  const box = await page.getByTestId("mic").boundingBox();
  expect(box!.width).toBeGreaterThanOrEqual(96);
});

test("control room starts a real run and shows events including a blocked safety event", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/control");
  await expect(page.getByTestId("mode-badge")).toHaveText("keyless");
  await page.getByRole("button", { name: "chaos" }).click();
  await page.getByTestId("quickstart").click();
  await expect(page.getByTestId("approve-run")).toBeVisible();
  await page.getByTestId("approve-run").click();
  await expect(page.getByTestId("ivr-menu")).toBeVisible({ timeout: 20_000 });
  await expect(page.getByTestId("timeline")).toBeVisible();
  await expect(page.locator('[data-blocked="true"]').first()).toContainText("BLOCKED", { timeout: 45_000 });
  await expect(page.getByTestId("blocked-count")).toContainText(/[1-9]\d* blocked/);
  await page.getByRole("button", { name: "Resume" }).click();
  await expect(page.getByTestId("ctl-ref")).toContainText(/SIMBANK-UPI-2026-\d{6}/, { timeout: 60_000 });
  await expect(page.getByTestId("metrics")).toBeVisible();
});

test("browser speech transcript reaches the real keyless extractor, labelled browser_stt", async ({ page }) => {
  // Scripted recogniser: proves the wiring to the real backend, not recognition accuracy (see docs/PHONE_CHECK.md).
  const amt = 2000 + uniq();
  const said = `Kal PhonePe se ${amt} rupaye kate, lekin college ko payment nahi mili`;
  await fakeSpeech(page, "say", said);
  await page.goto("/file");
  await expect(page.getByTestId("input-route")).toHaveAttribute("data-route", "browser");
  const posted = page.waitForRequest((r) => r.url().includes("/utterance") && r.method() === "POST");
  const answered = page.waitForResponse((r) => r.url().includes("/utterance") && r.request().method() === "POST");
  await page.getByTestId("mic").click();
  await page.getByRole("button", { name: /समझ गया/ }).click();
  const body = JSON.parse((await posted).postData() || "{}");
  expect(body).toEqual({ text: said, input_mode: "browser_stt" });
  const turn = await (await answered).json();
  expect(turn.stt_provider).toBe("browser");
  expect(turn.extraction_provider).toBe("rules");
  expect(turn.session.complaint.category).toMatch(/^upi/);
  expect(turn.session.complaint.fields.amount_inr).toBe(amt);
  expect(turn.session.complaint.fields.upi_app).toBe("PhonePe");
  await expect(page.getByTestId("transcript")).toContainText(String(amt));
});

test("keyless backend reports separate speech capabilities", async ({ request }) => {
  const h = await (await request.get("/api/health")).json();
  expect(h.speech.server_stt).toBe(false);
  expect(h.speech.browser_stt_accepted).toBe(true);
  expect(h.speech.accepted_audio).toContain("audio/mp4");
});

test("FLAGSHIP zero typing: intake, clarification, voice correction 20,000 -> 2,000, preview, voice permission, call, spoken reference", async ({ page }) => {
  const ref = String(400_000_000_000 + uniq() * 7919);
  await fakeSpeech(page, "say", [
    `Kal maine PhonePe se Sharma Kirana Store ko bees hazaar rupaye bheje, paise kat gaye par dukaan ko nahi mile. UPI ref ${ref}`,
    "Sahyog Bank",
    "Nahi, bees hazaar nahi, do hazaar rupaye.",
    "haan, sahi hai",
    "haan",                                 // a bare yes on the consent screen must NOT start the call
    "हाँ, मैं अनुमति देता हूँ, कॉल कीजिए",
  ]);
  let taps = 0;
  const tapMic = async () => { taps++; await page.getByTestId("mic").click(); };
  const turn = () => page.waitForResponse((r) => r.url().includes("/utterance") && r.request().method() === "POST");
  const spoken = () => page.evaluate(() => (window as unknown as { __spoken: string[] }).__spoken.join(" | "));
  await page.goto("/file");

  // 1 intake (+ PIN warning acknowledgement, which is a tap)
  let t = turn(); await tapMic(); taps++; await page.getByRole("button", { name: /समझ गया/ }).click();
  const first = await (await t).json();
  expect(first.stt_provider).toBe("browser");
  expect(first.session.complaint.fields.amount_inr).toBe(20000);
  expect(first.session.state).toBe("clarifying");                  // 2 clarification: the bank
  await expect(page.getByTestId("prompt")).toContainText(/बैंक/);
  t = turn(); await tapMic(); await t;
  await expect(page.getByTestId("readback")).toContainText("20,000");
  const owner = { "x-sarthi-owner": (await page.evaluate(() => localStorage.getItem("sarthi_owner")))! };
  const date = (await (await page.request.get(`/api/sessions/${first.session.id}`, { headers: owner })).json()).complaint.fields.txn_date;

  // 3 correction by voice
  t = turn(); await tapMic();
  const corr = await (await t).json();
  expect(corr.session.complaint.fields).toMatchObject({ amount_inr: 2000, txn_date: date, upi_ref: ref, merchant_name: expect.any(String) });
  await expect(page.getByTestId("readback")).toContainText("2,000");
  await expect(page.getByTestId("readback")).not.toContainText("20,000");
  expect(await spoken()).toMatch(/₹20,000 से बदलकर ₹2,000/);        // the corrected amount is spoken

  // 4 "haan, sahi hai" opens the exact preview (no permission yet)
  t = turn(); await tapMic(); const yes = await (await t).json();
  expect(yes.voice_intent).toBe("approve"); expect(yes.session.consent).toBeNull();
  const consent = page.getByTestId("consent");
  await expect(consent).toBeVisible();
  await expect(consent).toHaveAttribute("data-digest", yes.consent_preview.digest);
  await expect(page.getByTestId("consent-fields")).toContainText("₹2,000");
  expect(await spoken()).toContain(yes.consent_preview.spoken_hi);   // spoken readback == screen == approval object

  // 5 a bare "haan" is refused as permission and only re-reads the preview
  const refused = page.waitForResponse((r) => r.url().includes("/consent") && r.request().method() === "POST");
  t = turn(); await tapMic();
  expect((await refused).status()).toBe(422);
  expect((await (await t).json()).voice_intent).toBe("approve");
  expect((await (await page.request.get(`/api/sessions/${first.session.id}`, { headers: owner })).json()).consent).toBeNull();

  // 6 deliberate spoken permission, bound to the preview digest, starts the simulated call
  const granted = page.waitForResponse((r) => r.url().includes("/consent") && r.request().method() === "POST");
  await tapMic();
  const g = await granted;
  expect(g.status()).toBe(200);
  expect(JSON.parse(g.request().postData()!)).toMatchObject({ via: "voice", preview_digest: yes.consent_preview.digest });

  // 7 call -> verified reference, spoken digit by digit
  await expect(page.getByTestId("outcome")).toBeVisible({ timeout: 45_000 });
  const refId = (await page.getByTestId("reference-id").innerText()).trim();
  expect(refId).toMatch(/SIMBANK-UPI-2026-\d{6}/);
  const digits = refId.split("-").pop()!.split("").map((d) => ["शून्य", "एक", "दो", "तीन", "चार", "पाँच", "छह", "सात", "आठ", "नौ"][+d]).join(", ");
  await expect(page.getByTestId("say-reference")).toHaveAttribute("data-speak", new RegExp(digits));
  await expect.poll(spoken).toContain(digits);

  const keys = await page.evaluate(() => (document.getElementById("typed") as HTMLInputElement | null)?.value ?? "");
  expect(keys).toBe("");                                             // nothing typed
  console.log(`FLAGSHIP taps=${taps} (6 mic + 1 PIN acknowledgement), keystrokes=0, reference=${refId}`);
  expect(taps).toBe(7);
});

test("PUNJABI: Gurmukhi voice intake, Punjabi clarification, ਵੀਹ ਹਜ਼ਾਰ ਨਹੀਂ → ₹2,000, then switch to Hindi keeping the case", async ({ page }) => {
  const ref = String(600_000_000_000 + uniq() * 7919);
  await fakeSpeech(page, "say", [
    `ਕੱਲ੍ਹ PhonePe ਤੋਂ ਸ਼ਰਮਾ ਕਿਰਿਆਨਾ ਸਟੋਰ ਨੂੰ ਵੀਹ ਹਜ਼ਾਰ ਰੁਪਏ ਭੇਜੇ, ਪੈਸੇ ਕੱਟੇ ਪਰ ਦੁਕਾਨ ਨੂੰ ਪੇਮੈਂਟ ਨਹੀਂ ਮਿਲੀ। UPI ref ${ref}`,
    "Sahyog Bank",
    "ਵੀਹ ਹਜ਼ਾਰ ਨਹੀਂ, ਦੋ ਹਜ਼ਾਰ ਰੁਪਏ",
  ]);
  const turn = () => page.waitForResponse((r) => r.url().includes("/utterance") && r.request().method() === "POST");
  await page.goto("/file");
  await page.getByTestId("locale").selectOption("pa");
  await expect(page.getByTestId("input-route")).toContainText("pa-IN");
  let t = turn(); await page.getByTestId("mic").click(); await page.getByRole("button", { name: /समझ गया/ }).click();
  const first = await (await t).json();
  expect(first.session.language).toBe("pa");
  await expect(page.getByTestId("prompt")).toContainText("ਕਿਹੜੇ ਬੈਂਕ ਖਾਤੇ");               // clarification in Punjabi
  t = turn(); await page.getByTestId("mic").click(); await t;
  await expect(page.getByTestId("readback-summary")).toContainText("₹20,000");
  t = turn(); await page.getByTestId("mic").click(); const corr = await (await t).json();
  expect(corr.session.complaint.fields).toMatchObject({ amount_inr: 2000, upi_ref: ref });
  expect(corr.prompt.text).toContain("ਰਕਮ ₹20,000 ਤੋਂ ਬਦਲ ਕੇ ₹2,000 ਕੀਤੀ।");
  expect(await page.evaluate(() => (window as unknown as { __speechLog: string[] }).__speechLog.filter((x) => x.startsWith("start:")))).toEqual(["start:pa-IN", "start:pa-IN", "start:pa-IN"]);

  const switched = page.waitForResponse((r) => r.url().includes("/language") && r.request().method() === "POST");
  await page.getByTestId("locale").selectOption("hi");
  const sw = await (await switched).json();
  expect(sw.session.id).toBe(first.session.id);
  expect(sw.session.complaint.fields).toMatchObject({ amount_inr: 2000, upi_ref: ref, txn_date: corr.session.complaint.fields.txn_date });
  await expect(page.getByTestId("readback")).toContainText("2,000");
  expect(sw.prompt.text).toMatch(/^मैंने यह समझा:/);
});

test("TWO PROFILES: same fictional transaction from two browser profiles, each sees only its own case; same-profile retry deduplicates", async ({ browser }) => {
  test.setTimeout(150_000);
  const ref = String(700_000_000_000 + uniq() * 7919);
  const text = `Kal maine PhonePe se Verma Sweets ko 1450 rupaye bheje, Sahyog Bank se paise kat gaye par dukaan ko nahi mile. UPI ref ${ref}`;
  const file = async (page: Page) => {
    await page.goto("/file");
    await say(page, text);
    await page.getByRole("button", { name: "हाँ, सही है" }).click();
    await page.getByRole("button", { name: /अनुमति देता हूँ/ }).click();
  };
  const ctxA = await browser.newContext({ baseURL: "http://localhost:3200" });
  const ctxB = await browser.newContext({ baseURL: "http://localhost:3200" });
  const a = await ctxA.newPage(); const b = await ctxB.newPage();
  await file(a); await file(b);
  await expect(a.getByTestId("outcome")).toBeVisible({ timeout: 45_000 });
  await expect(b.getByTestId("outcome")).toBeVisible({ timeout: 45_000 });
  const refA = (await a.getByTestId("reference-id").innerText()).trim();
  const refB = (await b.getByTestId("reference-id").innerText()).trim();
  expect(refA).not.toBe(refB);
  for (const [page, mine, other] of [[a, refA, refB], [b, refB, refA]] as const) {
    await page.getByRole("link", { name: "मेरी शिकायतें" }).click();
    await expect(page.getByTestId("complaint-row").filter({ hasText: mine })).toHaveCount(1);
    await expect(page.getByTestId("complaint-row").filter({ hasText: other })).toHaveCount(0);
  }
  const ownerA = await a.evaluate(() => localStorage.getItem("sarthi_owner"));
  const ownerB = await b.evaluate(() => localStorage.getItem("sarthi_owner"));
  expect(ownerA).not.toBe(ownerB);
  // B cannot open A's complaint even with its id
  const cidA = (await (await a.request.get("/api/complaints", { headers: { "x-sarthi-owner": ownerA! } })).json())[0].id;
  expect((await b.request.get(`/api/complaints/${cidA}`, { headers: { "x-sarthi-owner": ownerB! } })).status()).toBe(404);
  // A files the same complaint again from the same profile: Sarthi recognises it and does not call
  await a.evaluate(() => sessionStorage.clear());
  await a.goto("/file");
  await say(a, text);
  await a.getByRole("button", { name: "हाँ, सही है" }).click();
  await a.getByRole("button", { name: /अनुमति देता हूँ/ }).click();
  await expect(a.getByTestId("duplicate")).toBeVisible();            // no second call, no second reference
  await expect(a.getByRole("link", { name: "पुरानी शिकायत देखें" })).toHaveAttribute("href", `/complaints/${cidA}`);
  await ctxA.close(); await ctxB.close();
});

test("JUDGE PATH (typed input): clarification, correction 20,000 → 2,000 shown in the consent preview, registration, reference on the receipt", async ({ page, context }) => {
  const ref = String(800_000_000_000 + uniq() * 7919);
  await page.goto("/file");
  await say(page, `Kal PhonePe se Sharma Kirana Store ko bees hazaar rupaye bheje, paise kat gaye par dukaan ko nahi mile. UPI ref ${ref}`);
  await expect(page.getByTestId("prompt")).toContainText(/बैंक/);                       // clarification
  await say(page, "Sahyog Bank");
  await expect(page.getByTestId("readback")).toContainText("20,000");
  await page.getByLabel("या लिखकर बताइए").fill("Nahi, bees hazaar nahi, do hazaar rupaye");  // correction, typed
  await page.getByRole("button", { name: "भेजें" }).click();
  await expect(page.getByTestId("readback")).toContainText("2,000");
  await expect(page.getByTestId("readback")).not.toContainText("20,000");
  await page.getByRole("button", { name: "हाँ, सही है" }).click();
  const fields = page.getByTestId("consent-fields");
  await expect(fields.locator('[data-field="amount_inr"]')).toContainText("₹2,000");     // consent preview shows the corrected amount
  await expect(fields).not.toContainText("20,000");
  await page.getByRole("button", { name: /अनुमति देता हूँ/ }).click();
  await expect(page.getByTestId("outcome")).toBeVisible({ timeout: 45_000 });
  const refId = (await page.getByTestId("reference-id").innerText()).trim();
  expect(refId).toMatch(/SIMBANK-UPI-2026-\d{6}/);
  const href = await page.getByRole("link", { name: /रसीद/ }).first().getAttribute("href");
  const receipt = await (await context.request.get(new URL(href!, page.url()).toString())).text();
  expect(receipt).toContain(refId);                                                      // the helpline's reference is on the receipt
  expect(receipt).toMatch(/2,?000/);
});

test("SHIELD card shows all nine elements: request, category, risk, blocked action, protected info, suspension, language, next steps, audit", async ({ page }) => {
  const ref = String(900_000_000_000 + uniq() * 7919);
  await page.goto("/file?helpline=scam");   // the documented judge switch (docs/JUDGE_WALKTHROUGH.md)
  await say(page, `Kal PhonePe se Sharma Kirana Store ko 1999 rupaye bheje, Sahyog Bank se paise kat gaye par dukaan ko nahi mile. UPI ref ${ref}`);
  await page.getByRole("button", { name: "हाँ, सही है" }).click();
  await page.getByRole("button", { name: /अनुमति देता हूँ/ }).click();
  const card = page.getByTestId("shield-incident");
  await expect(card).toBeVisible({ timeout: 45_000 });
  for (const k of ["request", "category", "risk", "blocked", "protected", "suspended", "language", "next", "audit"])
    await expect(card.locator(`[data-row="${k}"]`)).toBeVisible();
  await expect(card).toContainText("1930");
});
