"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import type { Language } from "./types";
import { isRegional, localeOf } from "./locales";
import { withOwner } from "./api";

export type RecState = "idle" | "recording" | "denied" | "unsupported";
const MAX_MS = 55_000; // backend limit is 60 s

// Order matters: Chrome/Firefox give webm/ogg, Safari/iOS only mp4 (AAC). The backend accepts all of these.
export const RECORDER_MIMES = ["audio/webm;codecs=opus", "audio/webm", "audio/ogg;codecs=opus", "audio/mp4;codecs=mp4a.40.2", "audio/mp4", "audio/aac"];
function pickMime(): string | undefined {
  if (typeof MediaRecorder === "undefined") return undefined;
  return RECORDER_MIMES.find((m) => { try { return MediaRecorder.isTypeSupported(m); } catch { return false; } });
}

/** File extension for an upload, from the recorder's real container type. */
export function audioExt(type: string): string {
  const t = type.toLowerCase();
  if (t.includes("ogg")) return "ogg";
  if (t.includes("wav")) return "wav";
  if (t.includes("mpeg") || t.includes("mp3")) return "mp3";
  if (t.includes("mp4") || t.includes("m4a")) return "m4a";
  if (t.includes("aac")) return "aac";
  return "webm";
}

// ---- capabilities -----------------------------------------------------------
// Recording, recognition and playback are independent. Browser TTS proves only playback.
export interface SpeechCaps { recognition: boolean; recording: boolean; playback: boolean }
type RecognitionCtor = new () => BrowserRecognition;
function recognitionCtor(): RecognitionCtor | undefined {
  if (typeof window === "undefined") return undefined;
  const w = window as unknown as { SpeechRecognition?: RecognitionCtor; webkitSpeechRecognition?: RecognitionCtor };
  return w.SpeechRecognition ?? w.webkitSpeechRecognition;
}
export function detectSpeechCaps(): SpeechCaps {
  if (typeof window === "undefined") return { recognition: false, recording: false, playback: false };
  return {
    recognition: !!recognitionCtor(),
    recording: !!navigator.mediaDevices?.getUserMedia && typeof MediaRecorder !== "undefined",
    playback: typeof speechSynthesis !== "undefined",
  };
}

/** Where the citizen's words will go, decided before they speak. */
export type InputRoute = "browser" | "server" | "type";
export function chooseRoute(caps: SpeechCaps, serverStt: boolean, browserBroken: boolean): InputRoute {
  if (caps.recognition && !browserBroken) return "browser";
  if (caps.recording && serverStt) return "server";
  return "type";
}

export const recognitionLang = (lang: Language) => localeOf(lang).bcp47;

// ---- browser speech recognition (no key) -------------------------------------
interface RecAlt { transcript: string }
interface RecResult { isFinal: boolean; length: number; [i: number]: RecAlt }
interface RecEvent { resultIndex: number; results: { length: number; [i: number]: RecResult } }
interface BrowserRecognition {
  lang: string; continuous: boolean; interimResults: boolean; maxAlternatives: number;
  onresult: ((e: RecEvent) => void) | null; onerror: ((e: { error: string }) => void) | null;
  onend: (() => void) | null; onstart: (() => void) | null; onspeechend: (() => void) | null;
  start(): void; stop(): void; abort(): void;
}

/** Why listening ended without a transcript. Each maps to an actionable fallback in the UI. */
export type ListenFailure = "denied" | "silence" | "network" | "unsupported" | "no-mic" | "aborted";
export type ListenState = "idle" | "listening";
const SILENCE_AFTER_SPEECH_MS = 1600; // end of turn after this much quiet following words
const NO_SPEECH_MS = 9000;            // give up if nothing is heard at all
const MAX_LISTEN_MS = 45_000;

function mapRecError(code: string): ListenFailure {
  if (code === "not-allowed" || code === "service-not-allowed") return "denied";
  if (code === "no-speech") return "silence";
  if (code === "network") return "network";
  if (code === "audio-capture") return "no-mic";
  if (code === "aborted") return "aborted";
  return "unsupported"; // language-not-supported, bad-grammar, anything new
}

/**
 * Browser speech recognition. Finishes on its own a moment after the citizen stops talking,
 * so a turn needs one tap. Calls onFinal with the transcript and the time speech ended.
 */
export function useBrowserRecognizer(opts: {
  onFinal: (text: string, endedAt: number) => void;
  onFail: (why: ListenFailure, partial: string) => void;
}) {
  const [state, setState] = useState<ListenState>("idle");
  const [interim, setInterim] = useState("");
  const r = useRef<BrowserRecognition | null>(null);
  const finals = useRef<string[]>([]);
  const partial = useRef("");
  const lastHeard = useRef(0);
  const failure = useRef<ListenFailure | null>(null);
  const timers = useRef<ReturnType<typeof setTimeout>[]>([]);
  const cbs = useRef(opts);
  useEffect(() => { cbs.current = opts; }, [opts]);

  const clear = () => { timers.current.forEach(clearTimeout); timers.current = []; };
  const after = (ms: number, f: () => void) => { timers.current.push(setTimeout(f, ms)); };

  const stop = useCallback(() => { try { r.current?.stop(); } catch { /* already stopped */ } }, []);
  const cancel = useCallback(() => {
    const x = r.current; if (!x) return;
    failure.current = "aborted"; x.onresult = null;
    try { x.abort(); } catch { /* noop */ }
  }, []);
  useEffect(() => () => { clear(); try { r.current?.abort(); } catch { /* noop */ } }, []);

  const start = useCallback((lang: Language): boolean => {
    const Ctor = recognitionCtor();
    if (!Ctor) { cbs.current.onFail("unsupported", ""); return false; }
    try { r.current?.abort(); } catch { /* noop */ }
    const x = new Ctor();
    // Android Chrome repeats results in continuous mode; one utterance per session is reliable everywhere.
    const android = /Android/i.test(navigator.userAgent);
    x.lang = recognitionLang(lang); x.interimResults = true; x.maxAlternatives = 1; x.continuous = !android;
    finals.current = []; partial.current = ""; failure.current = null; lastHeard.current = 0; setInterim("");
    x.onresult = (e) => {
      const fin: string[] = []; let inter = "";
      for (let i = 0; i < e.results.length; i++) {
        const res = e.results[i]; const t = res[0]?.transcript ?? "";
        if (res.isFinal) fin.push(t.trim()); else inter += t;
      }
      finals.current = fin.filter(Boolean); partial.current = inter.trim();
      lastHeard.current = performance.now();
      setInterim([...finals.current, partial.current].filter(Boolean).join(" "));
      clear();
      after(SILENCE_AFTER_SPEECH_MS, () => stop());
      after(MAX_LISTEN_MS, () => stop());
    };
    x.onerror = (e) => { failure.current = mapRecError(e.error); };
    x.onend = () => {
      clear(); r.current = null; setState("idle");
      const text = [...finals.current, partial.current].filter(Boolean).join(" ").trim();
      const why = failure.current;
      setInterim("");
      if (why === "aborted") return;
      if (text && (why === null || why === "silence")) { cbs.current.onFinal(text, lastHeard.current || performance.now()); return; }
      cbs.current.onFail(why ?? "silence", text);
    };
    r.current = x;
    try { x.start(); } catch { r.current = null; cbs.current.onFail("unsupported", ""); return false; }
    setState("listening");
    after(NO_SPEECH_MS, () => { if (!lastHeard.current) { failure.current = "silence"; stop(); } });
    return true;
  }, [stop]);

  return { state, interim, start, stop, cancel };
}

export function useRecorder(onComplete: (blob: Blob) => void) {
  const [state, setState] = useState<RecState>("idle");
  const rec = useRef<MediaRecorder | null>(null);
  const chunks = useRef<Blob[]>([]);
  const stream = useRef<MediaStream | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  const cb = useRef(onComplete);
  const [level, setLevel] = useState(0);
  const meter = useRef<{ ctx: AudioContext; raf: number } | null>(null);
  useEffect(() => { cb.current = onComplete; }, [onComplete]);

  const stopMeter = useCallback(() => { if (meter.current) { cancelAnimationFrame(meter.current.raf); void meter.current.ctx.close().catch(() => {}); meter.current = null; } setLevel(0); }, []);
  // Real input level (RMS) so the mic ring answers the citizen's voice, not a canned animation.
  const startMeter = useCallback((s: MediaStream) => {
    try {
      const Ctx = window.AudioContext ?? (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
      if (!Ctx) return;
      const ctx = new Ctx(); const an = ctx.createAnalyser(); an.fftSize = 512;
      ctx.createMediaStreamSource(s).connect(an);
      const buf = new Uint8Array(an.fftSize); let last = 0;
      const tick = (t: number) => {
        if (!meter.current) return;
        if (t - last > 60) {
          an.getByteTimeDomainData(buf); let sum = 0;
          for (const v of buf) { const x = (v - 128) / 128; sum += x * x; }
          setLevel(Math.min(1, Math.sqrt(sum / buf.length) * 4)); last = t;
        }
        meter.current.raf = requestAnimationFrame(tick);
      };
      meter.current = { ctx, raf: requestAnimationFrame(tick) };
    } catch { /* metering is decorative; recording still works */ }
  }, []);

  const cleanup = useCallback(() => { clearTimeout(timer.current); stopMeter(); stream.current?.getTracks().forEach((t) => t.stop()); stream.current = null; }, [stopMeter]);
  useEffect(() => () => { try { rec.current?.stop(); } catch { /* noop */ } cleanup(); }, [cleanup]);

  const start = useCallback(async (): Promise<boolean> => {
    if (typeof navigator === "undefined" || !navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") { setState("unsupported"); return false; }
    try {
      const s = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
      stream.current = s;
      const mimeType = pickMime();
      const r = new MediaRecorder(s, mimeType ? { mimeType } : undefined);
      chunks.current = [];
      r.ondataavailable = (e) => { if (e.data.size) chunks.current.push(e.data); };
      r.onstop = () => {
        const blob = new Blob(chunks.current, { type: r.mimeType || mimeType || "audio/webm" });
        cleanup(); setState("idle");
        if (blob.size > 800) cb.current(blob);
      };
      rec.current = r; r.start(); startMeter(s);
      timer.current = setTimeout(() => { if (r.state === "recording") r.stop(); }, MAX_MS);
      setState("recording");
      return true;
    } catch {
      cleanup(); setState("denied"); return false;
    }
  }, [cleanup, startMeter]);
  const stop = useCallback(() => { const r = rec.current; if (r && r.state === "recording") r.stop(); }, []);
  const cancel = useCallback(() => { const r = rec.current; if (r) { r.onstop = () => { cleanup(); setState("idle"); }; if (r.state === "recording") r.stop(); } }, [cleanup]);
  return { state, start, stop, cancel, level };
}

/** "no-voice": this device has no voice for the locale, so nothing is read aloud (never a wrong-language voice). */
export type SpeakVia = "audio" | "browser" | "no-voice" | null;
export function useSpeaker() {
  const [speaking, setSpeaking] = useState(false);
  const [via, setVia] = useState<SpeakVia>(null);
  // performance.now() when sound actually began (for the end-of-speech -> spoken-reply latency)
  const [startedAt, setStartedAt] = useState<number | null>(null);
  const audio = useRef<HTMLAudioElement | null>(null);

  const stop = useCallback(() => {
    audio.current?.pause(); audio.current = null;
    if (typeof speechSynthesis !== "undefined") speechSynthesis.cancel();
    setSpeaking(false);
  }, []);
  useEffect(() => stop, [stop]);

  const speak = useCallback((text: string, lang: Language, audioUrl?: string | null) => {
    stop();
    if (audioUrl) {
      const a = new Audio(withOwner(audioUrl));
      audio.current = a; setVia("audio"); setSpeaking(true);
      a.onended = () => setSpeaking(false);
      a.onplaying = () => setStartedAt(performance.now());
      a.onerror = () => { setSpeaking(false); };
      a.play().catch(() => setSpeaking(false));
      return;
    }
    if (typeof speechSynthesis === "undefined") { setVia(null); return; }
    const u = new SpeechSynthesisUtterance(text);
    u.lang = localeOf(lang).bcp47;
    const voices = speechSynthesis.getVoices();
    const v = voices.find((x) => x.lang.replace("_", "-").toLowerCase() === u.lang.toLowerCase())
      ?? voices.find((x) => x.lang.toLowerCase().split(/[-_]/)[0] === lang);
    // Regional text read by a Hindi or English voice is gibberish: say nothing and tell the citizen instead.
    if (!v && isRegional(lang) && voices.length > 0) { setVia("no-voice"); setSpeaking(false); return; }
    if (v) u.voice = v;
    u.rate = 0.92;
    u.onend = () => setSpeaking(false);
    u.onstart = () => setStartedAt(performance.now());
    u.onerror = () => setSpeaking(false);
    setVia("browser"); setSpeaking(true);
    speechSynthesis.speak(u);
  }, [stop]);
  return { speak, stop, speaking, via, startedAt };
}
