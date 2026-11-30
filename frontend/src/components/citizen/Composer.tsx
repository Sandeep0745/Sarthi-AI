"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { Keyboard, Loader2, Mic, MicOff, Send, Square, ShieldAlert } from "lucide-react";
import { useLang } from "../LangProvider";
import { api } from "@/lib/api";
import { localeOf } from "@/lib/locales";
import { chooseRoute, detectSpeechCaps, recognitionLang, useBrowserRecognizer, useRecorder, type InputRoute, type ListenFailure, type SpeechCaps } from "@/lib/voice";

const ACK_KEY = "sarthi_pin_ack";

// One health read per page load: does the server have a speech-to-text provider?
let serverSttPromise: Promise<boolean> | null = null;
function serverStt(): Promise<boolean> {
  serverSttPromise ??= api.health().then((h) => !!(h.speech?.server_stt ?? h.providers?.elevenlabs?.live)).catch(() => false);
  return serverSttPromise;
}

type Notice = ListenFailure | "rec-denied" | "rec-unsupported";

export function Composer({ busy, onText, onSpeech, onAudio, onListenStart, placeholder, compact = false, examples }: {
  busy: boolean; onText: (t: string) => void; onAudio: (b: Blob) => void; placeholder?: string; compact?: boolean;
  /** A transcript from the browser's own recogniser; endedAt is performance.now() when speech stopped. */
  onSpeech?: (t: string, endedAt: number) => void;
  /** Called just before listening, so Sarthi stops talking and its own voice is not transcribed. */
  onListenStart?: () => void;
  examples?: { label: string; text: string }[];
}) {
  const { L, locale } = useLang();
  const [caps, setCaps] = useState<SpeechCaps | null>(null);
  const [server, setServer] = useState(false);
  const [browserBroken, setBrowserBroken] = useState(false);
  const [notice, setNotice] = useState<Notice | null>(null);
  const [text, setText] = useState("");
  const [warn, setWarn] = useState(false);
  const downAt = useRef(0);
  const input = useRef<HTMLInputElement>(null);

  useEffect(() => { setCaps(detectSpeechCaps()); let live = true; void serverStt().then((v) => { if (live) setServer(v); }); return () => { live = false; }; }, []);

  const route: InputRoute | null = caps ? chooseRoute(caps, server, browserBroken) : null;

  const rec = useRecorder(onAudio);
  const keepPartial = useCallback((partial: string) => { if (partial) { setText(partial); input.current?.focus(); } }, []);
  const recog = useBrowserRecognizer({
    onFinal: (t, endedAt) => { setNotice(null); if (onSpeech) onSpeech(t, endedAt); else onText(t); },
    onFail: (why, partial) => {
      setNotice(why);
      keepPartial(partial);
      // The browser's recogniser cannot work here: move to the next route before the citizen tries again.
      if (why === "network" || why === "unsupported") setBrowserBroken(true);
    },
  });
  useEffect(() => { if (rec.state === "denied") setNotice("rec-denied"); else if (rec.state === "unsupported") setNotice("rec-unsupported"); }, [rec.state]);

  const listening = route === "browser" ? recog.state === "listening" : rec.state === "recording";
  const micOff = route === "type" || notice === "denied" || notice === "rec-denied" || (route === "server" && (rec.state === "denied" || rec.state === "unsupported"));
  const uiState = busy ? "processing" : listening ? "listening" : "idle";

  const go = async () => {
    setNotice(null); onListenStart?.(); downAt.current = Date.now();
    if (route === "browser") recog.start(locale); else await rec.start();
  };
  const begin = async () => {
    if (busy || !route || route === "type") return;
    if (!localStorage.getItem(ACK_KEY)) { setWarn(true); return; }
    await go();
  };
  const ack = async () => { localStorage.setItem(ACK_KEY, "1"); setWarn(false); await go(); };
  const end = () => { if (route === "browser") recog.stop(); else rec.stop(); };

  const Icon = busy ? Loader2 : listening ? Square : micOff ? MicOff : Mic;
  const size = compact ? 96 : 132;
  const langName = locale === "hi" ? L("हिंदी", "Hindi") : locale === "en" ? L("अंग्रेज़ी", "English") : `${localeOf(locale).native} / ${localeOf(locale).name}`;

  return (
    <div className="flex flex-col gap-5">
      {warn && (
        <div role="alertdialog" aria-labelledby="pinwarn" aria-describedby="pinwarn-d" className="sheet log-in border-2 border-stop">
          <p id="pinwarn" className="flex items-center gap-2 text-xl font-bold text-stop"><ShieldAlert size={26} aria-hidden="true" />{L("PIN, OTP या पासवर्ड कभी न बोलें", "Never say your PIN, OTP or password")}</p>
          <p id="pinwarn-d" className="mt-1 text-ink-soft">{L("सारथी ये कभी नहीं माँगेगा। कोई और माँगे, तो भी मत बताइए।", "Sarthi will never ask for these. If anyone else asks, do not tell them either.")}</p>
          <button type="button" className="btn btn-primary mt-4 w-full" onClick={ack} autoFocus>{L("समझ गया, बोलना शुरू करें", "Understood, start speaking")}</button>
        </div>
      )}

      {!micOff && (
        <div className="flex flex-col items-center gap-3">
          <div className="mic" data-state={uiState} style={{ width: size * 1.55, height: size * 1.55, ["--lvl" as string]: rec.state === "recording" ? rec.level : listening ? 0.35 : 0 }}>
            <span className="mic-ring" aria-hidden="true" />
            <button type="button" data-testid="mic"
              aria-label={listening ? L("बोलना पूरा हुआ", "Done speaking") : L("बोलने के लिए दबाएँ", "Press to speak")}
              aria-pressed={listening}
              disabled={busy}
              onPointerDown={(e) => { if (e.pointerType === "mouse" && e.button !== 0) return; e.currentTarget.setPointerCapture?.(e.pointerId); if (listening) end(); else void begin(); }}
              onPointerUp={() => { if (listening && Date.now() - downAt.current > 700) end(); }}
              onKeyDown={(e) => { if (e.key === " " || e.key === "Enter") { e.preventDefault(); if (!e.repeat) { if (listening) end(); else void begin(); } } }}
              className={`relative z-10 grid place-items-center rounded-full text-white shadow-[0_12px_28px_-10px_rgba(20,27,61,.55)] transition-colors select-none touch-none ${listening ? "bg-stop" : "bg-pen hover:bg-pen-deep"} disabled:opacity-90`}
              style={{ width: size, height: size }}>
              <Icon size={compact ? 38 : 52} className={busy ? "animate-spin" : ""} aria-hidden="true" />
            </button>
          </div>
          <p className="text-center text-xl font-semibold" aria-live="polite" data-testid="mic-status">
            {busy ? L("सारथी समझ रहा है…", "Sarthi is working it out…")
              : listening ? (route === "browser" ? L("सुन रहा हूँ। बोलना रुकते ही सारथी समझ लेगा।", "Listening. Sarthi will pick it up when you stop.") : L("सुन रहा हूँ। बात पूरी हो तो फिर दबाइए।", "Listening. Tap again when you are done."))
              : L("दबाइए और बोलिए", "Tap and speak")}
          </p>
          {route === "browser" && recog.interim && <p className="max-w-md text-center text-lg text-ink-soft" data-testid="interim" aria-live="off">“{recog.interim}”</p>}
        </div>
      )}

      {micOff && (
        <div role="status" className="sheet border-2 border-dashed" data-testid="mic-denied">
          <p className="flex items-center gap-2 text-lg font-bold">{route === "type" ? <Keyboard size={22} aria-hidden="true" /> : <MicOff size={22} aria-hidden="true" />}
            {notice === "denied" || notice === "rec-denied" ? L("माइक्रोफ़ोन की अनुमति नहीं मिली", "Microphone permission was not given") : L("इस ब्राउज़र में बोलकर लिखना उपलब्ध नहीं", "Voice input is not available in this browser")}</p>
          <p className="mt-1 text-ink-soft">{notice === "denied" || notice === "rec-denied"
            ? L("कोई बात नहीं। नीचे लिखकर बताइए, सारथी उसी तरह मदद करेगा। माइक चालू करने के लिए पता-पट्टी के ताले पर दबाइए।", "No problem. Type below and Sarthi will help in the same way. To allow the mic, tap the lock in the address bar.")
            : L("फ़ोन के कीबोर्ड का माइक बटन दबाकर बोलिए, या नीचे लिखिए। Chrome या Safari में आवाज़ से सीधे बोल सकते हैं।", "Tap the mic key on your phone keyboard and speak, or type below. In Chrome or Safari you can speak directly.")}</p>
        </div>
      )}

      {!micOff && route && <InputRouteNote route={route} langName={langName} code={recognitionLang(locale)} />}

      {notice && !micOff && (
        <div role="alert" className="sheet border-2 border-amber-600" data-testid="mic-notice" data-kind={notice}>
          <p className="font-bold">{noticeText(notice, L)}</p>
        </div>
      )}

      <form onSubmit={(e) => { e.preventDefault(); const t = text.trim(); if (t && !busy) { onText(t); setText(""); } }}>
        <label htmlFor="typed" className="mb-1.5 block text-base font-semibold text-ink-soft">{micOff ? L("यहाँ लिखिए", "Type here") : L("या लिखकर बताइए", "Or type instead")}</label>
        <div className="flex gap-2">
          <input id="typed" ref={input} className="field" value={text} onChange={(e) => setText(e.target.value)} disabled={busy} autoComplete="off"
            placeholder={placeholder ?? L("जैसे: कल 2,000 रुपये UPI से कटे", "e.g. ₹2,000 left my account by UPI yesterday")} />
          <button type="submit" className="btn btn-primary shrink-0 px-4" disabled={busy || !text.trim()} aria-label={L("भेजें", "Send")}>
            {busy ? <Loader2 className="animate-spin" size={22} aria-hidden="true" /> : <Send size={22} aria-hidden="true" />}
          </button>
        </div>
      </form>

      {examples && examples.length > 0 && !busy && (
        <div>
          <p className="mb-2 text-base text-ink-soft">{L("ऐसी बातें बता सकते हैं:", "You could say something like:")}</p>
          <ul className="flex flex-col gap-2">
            {examples.map((x) => (
              <li key={x.label}>
                <button type="button" onClick={() => { setText(x.text); input.current?.focus(); }}
                  className="w-full rounded-[12px] border border-rule bg-sheet px-4 py-3 text-left text-base hover:border-pen">
                  <span className="block font-semibold text-ink">{x.label}</span>
                  <span className="block text-ink-soft">“{x.text}”</span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function noticeText(n: Notice, L: (hi: string, en: string) => string): string {
  switch (n) {
    case "silence": return L("कुछ सुनाई नहीं दिया। माइक दबाकर फिर बोलिए, या नीचे लिखिए। आपकी शिकायत वैसी ही है।", "I did not hear anything. Tap the mic and speak again, or type below. Your complaint is unchanged.");
    case "network": return L("ब्राउज़र की आवाज़-पहचान सेवा तक नहीं पहुँच पाए। लिखकर बताइए, या फ़ोन के कीबोर्ड का माइक बटन दबाइए। आपकी शिकायत वैसी ही है।", "The browser's speech service could not be reached. Type below, or use the mic key on your keyboard. Your complaint is unchanged.");
    case "no-mic": return L("कोई माइक्रोफ़ोन नहीं मिला। लिखकर बताइए।", "No microphone was found. Please type below.");
    case "unsupported": return L("यह ब्राउज़र इस भाषा में आवाज़ नहीं पहचानता। लिखकर बताइए।", "This browser cannot recognise speech in this language. Please type below.");
    default: return L("फिर कोशिश कीजिए या लिखकर बताइए।", "Try again, or type below.");
  }
}

/** Before the citizen speaks: say exactly where their voice goes. */
function InputRouteNote({ route, langName, code }: { route: InputRoute; langName: string; code: string }) {
  const { L } = useLang();
  const text = route === "browser"
    ? L(`आवाज़ पहचान: आपका ब्राउज़र (${langName}, ${code})। ब्राउज़र आवाज़ को अपनी सेवा (Chrome में Google, Safari में Apple) को भेज सकता है। सारथी रिकॉर्डिंग नहीं रखता।`,
        `Speech recognition: your browser (${langName}, ${code}). The browser may send the audio to its own speech service (Google in Chrome, Apple in Safari). Sarthi keeps no recording.`)
    : L("आवाज़ पहचान: रिकॉर्डिंग ElevenLabs speech-to-text को भेजी जाएगी, फिर हटा दी जाएगी।", "Speech recognition: the recording is sent to ElevenLabs speech-to-text and not kept.");
  return <p className="text-center text-sm text-ink-soft" data-testid="input-route" data-route={route}>{text}</p>;
}
