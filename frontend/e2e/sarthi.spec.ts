import { expect, test } from "@playwright/test";
import { fakeSpeech } from "./fakeSpeech";

test("citizen happy path: speak (text), read back, consent, call, reference ID, tracker", async ({ page }) => {
  await page.goto("/file");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("आप एक बार बोलिए");
  await page.getByLabel("या लिखकर बताइए").fill("Kal shaam 20,000 rupaye UPI se kat gaye lekin nahi pahunche");
  await page.getByRole("button", { name: "भेजें" }).click();
  await expect(page.getByTestId("prompt")).toContainText("किस दुकान");
  await page.getByLabel("या लिखकर बताइए").fill("Sharma Kirana Store");
  await page.getByRole("button", { name: "भेजें" }).click();

  await expect(page.getByTestId("readback")).toContainText("20,000");
  await page.getByRole("button", { name: "हाँ, सही है" }).click();

  const consent = page.getByTestId("consent");
  await expect(consent).toContainText(/Sahyog Bank.*सिम्युलेटेड/);
  await expect(consent).toContainText("OTP, PIN या पासवर्ड बताना");
  await page.getByRole("button", { name: /अनुमति देता हूँ/ }).click();

  await expect(page.getByRole("heading", { name: "सारथी आपके लिए कॉल पर है" })).toBeVisible();
  await expect(page.getByRole("button", { name: /रोकें और अनुमति वापस लें/ })).toBeVisible();

  await expect(page.getByTestId("outcome")).toBeVisible({ timeout: 30_000 });
  await expect(page.getByTestId("reference-id")).toContainText("SIMBANK-UPI-2026-");
  await expect(page.getByText("सिम्युलेटेड संदर्भ संख्या")).toBeVisible();
  await expect(page.getByRole("link", { name: "रसीद डाउनलोड करें" })).toHaveAttribute("href", /receipt\?download=1/);

  await page.getByRole("link", { name: "मेरी शिकायतें" }).click();
  await expect(page.getByTestId("complaint-row")).toHaveCount(1);
  await page.getByTestId("complaint-row").click();
  await page.getByTestId("ask-status").click();
  await expect(page.getByTestId("status-answer")).toContainText("लंबित");
  await expect(page.getByTestId("escalation")).toContainText("आगे की शिकायत");
});

test("readback correction bumps the readback and cancel resets", async ({ page }) => {
  await page.goto("/file");
  await page.getByLabel("या लिखकर बताइए").fill("Kal Sharma Kirana Store ko 20,000 rupaye UPI se bheje, kat gaye");
  await page.getByRole("button", { name: "भेजें" }).click();
  await expect(page.getByTestId("readback")).toBeVisible();
  await page.getByRole("button", { name: "बदलना है" }).click();
  await page.getByLabel("या लिखकर बताइए").fill("nahi, rakam 2000 thi");
  await page.getByRole("button", { name: "भेजें" }).click();
  await expect(page.getByTestId("readback")).toContainText("2,000");
  await page.getByRole("button", { name: "रद्द करें" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("आप एक बार बोलिए");
});

test("mic permission denied falls back to text with a friendly message", async ({ page }) => {
  await fakeSpeech(page, "not-allowed");
  await page.addInitScript(() => {
    navigator.mediaDevices.getUserMedia = () => Promise.reject(new DOMException("denied", "NotAllowedError"));
  });
  await page.goto("/file");
  await expect(page.getByTestId("input-route")).toBeVisible(); // rendered after hydration: the mic handler is attached
  await page.getByTestId("mic").click();
  await expect(page.getByRole("alertdialog")).toContainText("PIN, OTP या पासवर्ड कभी न बोलें");
  await page.getByRole("button", { name: /समझ गया/ }).click();
  await expect(page.getByTestId("mic-denied")).toContainText("माइक्रोफ़ोन की अनुमति नहीं मिली");
  await page.getByLabel("यहाँ लिखिए").fill("meri bijli ka bill 4800 aaya hai, consumer number 123456789");
  await page.getByRole("button", { name: "भेजें" }).click();
  await expect(page.getByTestId("readback")).toContainText("4,800");
});

const ACCEPT = "Kal PhonePe se do hazaar rupaye kate, lekin college ko payment nahi mili";
const ackPin = async (page: import("@playwright/test").Page) => {
  await expect(page.getByTestId("input-route")).toBeVisible(); // wait for hydration before tapping
  await page.getByTestId("mic").click();
  await page.getByRole("button", { name: /समझ गया/ }).click();
};

test("browser recognition: route is shown before speaking, one tap, transcript reaches Sarthi", async ({ page }) => {
  await fakeSpeech(page, "say", ACCEPT);
  await page.goto("/file");
  await expect(page.getByTestId("input-route")).toHaveAttribute("data-route", "browser");
  await expect(page.getByTestId("input-route")).toContainText("hi-IN");
  await ackPin(page);
  await expect(page.getByTestId("interim")).toBeVisible();
  await expect(page.getByTestId("transcript")).toContainText("do hazaar", { timeout: 10_000 });
  expect(await page.evaluate(() => (window as unknown as { __speechLog: string[] }).__speechLog[0])).toBe("start:hi-IN");
  await expect(page.getByTestId("turn-timing")).toHaveAttribute("data-reply-ms", /\d+/);
});

test("english UI listens in en-IN", async ({ page }) => {
  await fakeSpeech(page, "say", ACCEPT);
  await page.goto("/file");
  await page.getByRole("button", { name: "English" }).click();
  await expect(page.getByTestId("input-route")).toContainText("en-IN");
});

test("silence keeps the mic and the case, with an actionable notice", async ({ page }) => {
  await fakeSpeech(page, "no-speech");
  await page.goto("/file");
  await ackPin(page);
  await expect(page.getByTestId("mic-notice")).toHaveAttribute("data-kind", "silence");
  await expect(page.getByTestId("mic")).toBeVisible();
});

test("recogniser network failure keeps the partial words in the box and moves to typing", async ({ page }) => {
  await fakeSpeech(page, "partial-network", "Kal PhonePe se do hazaar");
  await page.goto("/file");
  await ackPin(page);
  await expect(page.getByLabel("यहाँ लिखिए")).toHaveValue("Kal PhonePe se do hazaar");
  await expect(page.getByTestId("mic-denied")).toContainText("कीबोर्ड का माइक");
});

test("no recognition and no server STT: typing route is shown before any attempt", async ({ page }) => {
  await fakeSpeech(page, "none");
  await page.goto("/file");
  await expect(page.getByTestId("mic-denied")).toContainText("बोलकर लिखना उपलब्ध नहीं");
  await expect(page.getByTestId("mic")).toHaveCount(0);
});

test("english toggle and mobile viewport has no horizontal scroll and large mic", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/file");
  await page.getByRole("button", { name: "English" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("You speak once");
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(0);
  const box = await page.getByTestId("mic").boundingBox();
  expect(box!.width).toBeGreaterThanOrEqual(96);
  expect(box!.height).toBeGreaterThanOrEqual(96);
});

test("credential request shows the safe handoff card, resume continues", async ({ page }) => {
  await page.goto("/control");
  await page.getByRole("button", { name: "chaos" }).click();
  await page.getByTestId("quickstart").click();
  await page.getByTestId("approve-run").click();
  await expect(page.getByRole("button", { name: "Resume" })).toBeVisible({ timeout: 30_000 });
  await expect(page.getByTestId("blocked-count")).toContainText("1 blocked");
  await page.getByRole("button", { name: "Resume" }).click();
  await expect(page.getByTestId("ctl-ref")).toContainText("SIMBANK-UPI-2026-", { timeout: 30_000 });
});

test("control room renders events, blocked actions, providers and metrics", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/control");
  await expect(page.getByTestId("mode-badge")).toHaveText("keyless");
  await expect(page.getByTestId("live-empty")).toBeVisible();
  await page.getByTestId("quickstart").click();
  await expect(page.getByTestId("approve-run")).toBeVisible();
  await page.getByTestId("approve-run").click();
  await expect(page.getByTestId("ivr-menu")).toBeVisible({ timeout: 15_000 });
  await expect(page.getByTestId("selected-action")).toContainText("press_digit");
  await expect(page.getByTestId("ctl-ref")).toContainText("SIMBANK-UPI-2026-", { timeout: 30_000 });
  await expect(page.locator('[data-blocked="true"]').first()).toContainText("BLOCKED");
  await expect(page.getByTestId("metrics")).toContainText("Measured");
  await expect(page.getByTestId("metrics")).toContainText("Simulated");
});

test("usability dashboard computes its numbers from the rows and labels the data as synthetic", async ({ page }) => {
  await page.goto("/control");
  const ux = page.getByTestId("usability");
  await expect(page.getByTestId("synthetic-banner")).toContainText("Synthetic usability data — demonstration only. Real participant validation pending.");
  const tile = (id: string) => ux.locator(`[data-metric="${id}"]`);
  await expect(tile("completion")).toContainText("80%");
  await expect(tile("completion")).toContainText("4 of 5 completed");
  await expect(tile("time")).toContainText("67.5 s");
  await expect(tile("time")).toContainText("median 64 s");
  await expect(tile("taps")).toContainText("4.4");
  await expect(tile("errors")).toContainText("1.4");
  await expect(tile("typing")).toContainText("0 words");
  await expect(tile("typing")).toContainText("zero-typing rate 100%");
  await expect(tile("independent")).toContainText("80%");
  await expect(page.getByTestId("chart-understanding")).toContainText("Understood consent100%");
  await expect(page.getByTestId("chart-understanding")).toContainText("Understood safety warning80%");
  await expect(page.getByTestId("usability-table").locator("tbody tr")).toHaveCount(5);
  await expect(page.getByTestId("usability-failures")).toContainText("does not record why");
  await expect(page.getByTestId("usability-real")).toContainText("Pending: 0 real participants");
});
