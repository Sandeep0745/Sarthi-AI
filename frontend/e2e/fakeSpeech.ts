import type { Page } from "@playwright/test";

/**
 * Replaces the browser's SpeechRecognition with a scripted fake. This proves the wiring
 * (route shown first, transcript -> text endpoint, fallbacks) and NOTHING about recognition
 * accuracy: that is the human phone check in docs/PHONE_CHECK.md.
 *
 * behaviour: "say" emits interim then final `text`; otherwise fires that error code
 * ("not-allowed" | "no-speech" | "network" | ...). "none" removes recognition entirely.
 */
export async function fakeSpeech(page: Page, behaviour: string, text: string | string[] = "") {
  await page.addInitScript(([b, said]) => {
    const w = window as unknown as Record<string, unknown>;
    w.__speechLog = [] as string[];
    // a queue: each tap of the mic hears the next utterance
    const queue: string[] = Array.isArray(said) ? [...said] : [said as string];
    // record everything Sarthi says aloud (browser TTS), so tests can assert the spoken words
    w.__spoken = [] as string[];
    if (typeof speechSynthesis !== "undefined") {
      const orig = speechSynthesis.speak.bind(speechSynthesis);
      speechSynthesis.speak = (u: SpeechSynthesisUtterance) => { (w.__spoken as string[]).push(u.text); try { orig(u); } catch { /* headless */ } };
    }
    if (b === "none") { delete w.SpeechRecognition; delete w.webkitSpeechRecognition; return; }
    class Fake {
      lang = ""; continuous = false; interimResults = false; maxAlternatives = 1;
      onresult: ((e: unknown) => void) | null = null; onerror: ((e: unknown) => void) | null = null;
      onend: (() => void) | null = null; onstart: (() => void) | null = null; onspeechend: (() => void) | null = null;
      private ended = false;
      start() {
        (w.__speechLog as string[]).push(`start:${this.lang}`);
        const t = queue.length > 1 ? queue.shift()! : queue[0];
        const res = (final: boolean, s: string) => { const r = [{ transcript: s }] as unknown as { isFinal: boolean }; r.isFinal = final; return r; };
        setTimeout(() => {
          if (b === "say" && !t) { this.onerror?.({ error: "no-speech" }); this.end(); }
          else if (b === "say") {
            const words = t.split(" "); const half = words.slice(0, Math.ceil(words.length / 2)).join(" ");
            this.onresult?.({ resultIndex: 0, results: [res(false, half)] });
            setTimeout(() => this.onresult?.({ resultIndex: 0, results: [res(true, t)] }), 150);
          } else if (b === "partial-network") {
            this.onresult?.({ resultIndex: 0, results: [res(false, t)] });
            setTimeout(() => { this.onerror?.({ error: "network" }); this.end(); }, 100);
          } else { this.onerror?.({ error: b }); this.end(); }
        }, 120);
      }
      private end() { if (!this.ended) { this.ended = true; this.onend?.(); } }
      stop() { (w.__speechLog as string[]).push("stop"); setTimeout(() => this.end(), 30); }
      abort() { this.end(); }
    }
    w.webkitSpeechRecognition = Fake; w.SpeechRecognition = Fake;
  }, [behaviour, text] as const);
}
