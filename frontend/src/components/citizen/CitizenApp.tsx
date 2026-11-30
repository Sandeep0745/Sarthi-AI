"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { AlertTriangle, Loader2, Volume2 } from "lucide-react";
import { api, errorMessage, turnErrorKind, type TurnErrorKind } from "@/lib/api";
import type { ConsentPreview, Language, Prompt, Session, TurnResult } from "@/lib/types";
import { useSpeaker } from "@/lib/voice";
import { useLang } from "../LangProvider";
import { CitizenHeader, MockBanner, SimFooter, Wordmark } from "../ui";
import { Composer } from "./Composer";
import { ReadbackView } from "./ReadbackView";
import { ConsentView } from "./ConsentView";
import { LiveView } from "./LiveView";
import { OutcomeView } from "./OutcomeView";

const SKEY = "sarthi_session";
const TERMINAL = ["registered", "failed", "cancelled"];

export function CitizenApp() {
  const { L, locale } = useLang();
  const [session, setSession] = useState<Session | null>(null);
  const [transcript, setTranscript] = useState<string | null>(null);
  const [redacted, setRedacted] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<{ msg: string; kind: TurnErrorKind } | null>(null);
  // end of speech -> reply on screen, for the latency budget (Phase 2 measures this on a real phone)
  const [timing, setTiming] = useState<{ feedbackMs: number; replyMs: number; spokenMs?: number; endedAt: number } | null>(null);
  const [showTiming, setShowTiming] = useState(false);
  useEffect(() => { setShowTiming(new URLSearchParams(window.location.search).has("timing")); }, []);
  const [consentStep, setConsentStep] = useState(false);
  const [correcting, setCorrecting] = useState(false);
  const [preview, setPreview] = useState<ConsentPreview | null>(null);
  const [voiceApproval, setVoiceApproval] = useState<{ text: string; n: number; reject: (t: string) => void } | null>(null);
  const speaker = useSpeaker();
  const sid = useRef<string | null>(null);

  // resume an in-progress session after refresh
  useEffect(() => {
    const id = sessionStorage.getItem(SKEY);
    if (!id) return;
    api.getSession(id).then((s) => { if (s) { sid.current = s.id; setSession(s); } }).catch(() => sessionStorage.removeItem(SKEY));
  }, []);

  const ensure = useCallback(async () => {
    if (sid.current) return sid.current;
    const s = await api.createSession(locale);
    sid.current = s.id; sessionStorage.setItem(SKEY, s.id); setSession(s);
    return s.id;
  }, [locale]);

  // Switching language mid-case keeps the complaint; Sarthi re-says the current step in the new language.
  useEffect(() => {
    const cur = session;
    if (!cur || cur.language === locale || ["calling", "suspended_handoff", "cancelled"].includes(cur.state)) return;
    api.setLanguage(cur.id, locale).then((r) => { setSession(r.session); setPreview(null); if (r.prompt) speaker.speak(r.prompt.speak || r.prompt.text, r.prompt.language, null); }).catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [locale]);

  const say = useCallback((p: Prompt) => speaker.speak(p.speak || p.text, p.language, p.speak ? null : p.audio_url), [speaker]);
  const applyTurn = useCallback((r: TurnResult) => {
    setSession(r.session); setTranscript(r.transcript || null); setRedacted(r.transcript_redacted);
    if (r.voice_intent === "stop") { speaker.stop(); return; }            // "ruko": silence, change nothing
    if (r.voice_intent === "repeat") { say(r.prompt); return; }           // "dobara": same words again, same screen
    if (r.voice_intent === "approve" && r.consent_preview) {              // "haan, sahi hai": open the exact preview, never grant
      setPreview(r.consent_preview); setCorrecting(false); setConsentStep(true); say(r.prompt); return;
    }
    setCorrecting(false); setConsentStep(false);
    say(r.prompt);
  }, [speaker, say]);

  const run = useCallback(async (fn: (id: string) => Promise<TurnResult>, endedAt?: number) => {
    setBusy(true); setError(null); speaker.stop();
    const feedbackMs = endedAt ? Math.round(performance.now() - endedAt) : 0; // "Sarthi is working it out" is on screen now
    try {
      applyTurn(await fn(await ensure()));
      if (endedAt) setTiming({ feedbackMs, replyMs: Math.round(performance.now() - endedAt), endedAt });
    }
    catch (e) { setError({ msg: errorMessage(e), kind: turnErrorKind(e) }); }
    finally { setBusy(false); }
  }, [ensure, applyTurn, speaker]);

  const onText = (t: string) => run((id) => api.sendText(id, t));
  const onSpeech = (t: string, endedAt: number) => run((id) => api.sendText(id, t, "browser_stt"), endedAt);
  // On the consent screen a spoken turn is first offered as an approval bound to the preview digest.
  // If the server says it is not a deliberate approval, it goes through the normal turn (correction, repeat, stop).
  const onConsentSpeech = (t: string, endedAt: number) =>
    setVoiceApproval((v) => ({ text: t, n: (v?.n ?? 0) + 1, reject: (u: string) => void onSpeech(u, endedAt) }));
  const onAudio = (b: Blob) => run((id) => api.sendAudio(id, b), performance.now());
  const onListenStart = () => speaker.stop();

  const reset = () => { sessionStorage.removeItem(SKEY); sid.current = null; setSession(null); setTranscript(null); setConsentStep(false); setCorrecting(false); setError(null); setPreview(null); setVoiceApproval(null); speaker.stop(); };
  const refresh = useCallback(async () => { if (sid.current) setSession(await api.getSession(sid.current)); }, []);

  // end of citizen speech -> Sarthi's voice actually starts
  useEffect(() => {
    if (speaker.startedAt && timing && timing.spokenMs === undefined && speaker.startedAt > timing.endedAt)
      setTiming({ ...timing, spokenMs: Math.round(speaker.startedAt - timing.endedAt) });
  }, [speaker.startedAt, timing]);

  const state = session?.state ?? "intake";
  const prompt = session?.last_prompt;

  let body: React.ReactNode;
  if (TERMINAL.includes(state)) body = <OutcomeView session={session!} onNew={reset} speaker={speaker}
    onRetry={async () => { await api.startCall(session!.id); await refresh(); }} />;
  else if (["consented", "calling", "suspended_handoff"].includes(state)) body = <LiveView session={session!} onChange={refresh} />;
  else if (state === "confirming" && consentStep) body = (
    <ConsentView session={session!} initial={preview} speaker={speaker} voiceApproval={voiceApproval}
      onBack={() => setConsentStep(false)} onStarted={refresh} onCancel={reset}
      composer={<Composer busy={busy} onText={onText} onSpeech={onConsentSpeech} onAudio={onAudio} onListenStart={onListenStart} compact placeholder={L("जैसे: हाँ, मैं अनुमति देता हूँ", "e.g. Yes, I allow this call")} />} />
  );
  else if (state === "confirming") {
    body = (
      <ReadbackView session={session!} speaker={speaker} busy={busy} correcting={correcting}
        onApprove={() => setConsentStep(true)} onChange={() => setCorrecting(true)} onCancel={async () => { await api.consent(session!.id, "cancel", session!.complaint_version).catch(() => {}); reset(); }}
        composer={<Composer busy={busy} onText={onText} onSpeech={onSpeech} onAudio={onAudio} onListenStart={onListenStart} compact placeholder={L("जैसे: नहीं, रकम 2,000 थी", "e.g. No, the amount was 2,000")} />} />
    );
  } else {
    body = (
      <section aria-label={L("बातचीत", "Conversation")} className="grid items-start gap-8 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)] lg:gap-12">
        <div className="flex flex-col gap-6">
          {!session ? <Intro /> : (
            <>
              {prompt && <SarthiSays text={prompt.text} speaker={speaker} lang={prompt.language} audio={prompt.audio_url} spoken={prompt.speak} />}
              {transcript && (
                <div className="log-in border-l-4 border-rule pl-4" data-testid="transcript">
                  <p className="text-base font-semibold text-ink-soft">{L("आपने कहा", "You said")}</p>
                  <p className="text-lg">{redacted ? L("(संवेदनशील जानकारी छिपा दी गई)", "(sensitive details hidden)") : `“${transcript}”`}</p>
                </div>
              )}
              <button type="button" className="self-start text-base font-semibold text-ink-soft underline underline-offset-4 hover:text-ink" onClick={reset}>{L("शुरू से बताइए", "Start over")}</button>
            </>
          )}
        </div>
        <div className="sheet p-5 sm:p-6">
          <Composer busy={busy} onText={onText} onSpeech={onSpeech} onAudio={onAudio} onListenStart={onListenStart} examples={session ? undefined : [
            { label: L("UPI पैसा कटा, दुकान को नहीं मिला", "UPI money left, shop never got it"), text: "Kal maine Sharma Kirana Store ko PhonePe se 2,340 rupaye bheje, Sahyog bank se paise kat gaye par dukaan ko nahi mile" },
            { label: L("बिजली का बिल बहुत ज़्यादा आया", "Electricity bill far too high"), text: "Mera bijli ka bill is mahine 9,800 rupaye aaya hai, aam taur par 1,200 aata hai. Consumer number 4471203398 hai" },
          ]} />
          <PrivacyNote />
        </div>
      </section>
    );
  }

  return (
    <>
      <MockBanner />
      <CitizenHeader />
      <main id="main" className="mx-auto w-full max-w-5xl px-4 pb-4 pt-6 sm:px-6 sm:pt-10">
        <div className="sr-only-live" aria-live="polite" role="status">{busy ? L("सारथी समझ रहा है", "Sarthi is thinking") : speaker.speaking ? L("सारथी बोल रहा है", "Sarthi is speaking") : ""}</div>
        {error && (
          <div role="alert" className="sheet mb-5 flex items-start gap-3 border-2 border-stop">
            <AlertTriangle className="mt-1 shrink-0 text-stop" aria-hidden="true" />
            <div data-testid="turn-error" data-kind={error.kind}><p className="font-bold text-stop">{L("सारथी तक बात नहीं पहुँची", "Sarthi did not receive that")}</p>
              <p>{errorHelp(error.kind, L)} <span className="text-ink-soft">({error.msg})</span></p></div>
          </div>
        )}
        {body}
        {timing && <p className={showTiming ? "mt-4 text-sm text-ink-soft" : "sr-only"} data-testid="turn-timing" data-feedback-ms={timing.feedbackMs} data-reply-ms={timing.replyMs} data-spoken-ms={timing.spokenMs ?? ""}>
          {L("बोलना रुकने से", "From end of speech")}: {L("जवाब दिखा", "reply shown")} {timing.replyMs} ms · {L("आवाज़ शुरू", "voice started")} {timing.spokenMs ?? "–"} ms ({L("सुनने का अंत-विराम", "includes end-of-speech wait")} {timing.feedbackMs} ms)</p>}
      </main>
      <SimFooter />
    </>
  );
}

function errorHelp(kind: TurnErrorKind, L: (hi: string, en: string) => string): string {
  const kept = L("आपकी शिकायत वैसी ही है।", "Your complaint is unchanged.");
  switch (kind) {
    case "server_stt_unavailable": return L("यहाँ रिकॉर्डिंग को लिखित में नहीं बदला जा सकता। फ़ोन के कीबोर्ड का माइक बटन दबाकर बोलिए, या लिखिए।", "Recordings cannot be transcribed here. Use the mic key on your keyboard, or type.") + " " + kept;
    case "empty_transcript": return L("रिकॉर्डिंग में कुछ सुनाई नहीं दिया। फिर से बोलिए या लिखिए।", "Nothing could be heard in the recording. Speak again or type.") + " " + kept;
    case "unsupported_audio": return L("यह रिकॉर्डिंग स्वीकार नहीं हुई (बहुत लंबी या अलग फ़ॉर्मैट)। छोटा बोलिए या लिखिए।", "That recording was not accepted (too long or an unusual format). Speak for less time, or type.") + " " + kept;
    case "quota": return L("आवाज़ सेवा की सीमा पूरी हो गई। लिखकर बताइए।", "The voice service limit is used up. Please type.") + " " + kept;
    case "provider": return L("आवाज़ सेवा ने जवाब नहीं दिया। लिखकर बताइए या फिर कोशिश कीजिए।", "The voice service did not respond. Type, or try again.") + " " + kept;
    default: return L("इंटरनेट जाँचकर फिर भेजिए। आपकी कोई जानकारी साझा नहीं हुई।", "Check the connection and send it again. Nothing of yours was shared.");
  }
}

function Intro() {
  const { L } = useLang();
  const steps = [
    [L("आप बताइए", "You tell"), L("अपनी भाषा में, एक बार। बोलकर या लिखकर।", "Once, in your own words. Spoken or typed.")],
    [L("आप मंज़ूरी दीजिए", "You approve"), L("सारथी पढ़कर सुनाएगा कि कौन-सी जानकारी बताई जाएगी।", "Sarthi reads back exactly which details it may share.")],
    [L("सारथी कॉल करेगा", "Sarthi calls"), L("मेन्यू, होल्ड और सवाल वह सँभालेगा, और शिकायत संख्या लेकर आएगा।", "It handles the menus, the hold and the questions, and brings back a complaint number.")],
  ];
  return (
    <div>
      <h1 className="display text-[2.6rem] text-ink sm:text-[3.4rem]">{L("आप एक बार बोलिए।", "You speak once.")}<br />{L("कॉल सारथी करेगा।", "Sarthi makes the call.")}</h1>
      <p className="mt-4 max-w-xl text-xl text-ink-soft">{L("UPI से पैसा कटा पर पहुँचा नहीं, या बिजली का बिल गलत आया? सारथी हेल्पलाइन पर आपकी ओर से शिकायत दर्ज करवाता है।", "Money left by UPI but never arrived, or a wrong electricity bill? Sarthi registers the complaint on the helpline for you.")}</p>
      <ol className="mt-8 max-w-xl border-t border-rule">
        {steps.map(([t, d], i) => (
          <li key={i} className="flex gap-4 border-b border-rule py-4">
            <span className="display w-6 shrink-0 text-2xl text-pen" aria-hidden="true">{i + 1}</span>
            <span><strong className="block text-lg">{t}</strong><span className="text-ink-soft">{d}</span></span>
          </li>
        ))}
      </ol>
    </div>
  );
}

function PrivacyNote() {
  const { L } = useLang();
  return (
    <p className="mt-5 border-t border-rule pt-4 text-base text-ink-soft">
      <strong className="text-ink">{L("PIN, OTP या पासवर्ड कभी न बोलें।", "Never say your PIN, OTP or password.")}</strong> {L("आपकी आवाज़ की रिकॉर्डिंग रखी नहीं जाती।", "Your voice recording is not kept.")}
    </p>
  );
}

export function SarthiSays({ text, speaker, lang, audio, spoken }: { text: string; speaker: ReturnType<typeof useSpeaker>; lang: Language; audio: string | null; spoken?: string | null }) {
  const { L } = useLang();
  return (
    <div className="log-in" data-testid="prompt">
      <div className="mb-2 flex items-center justify-between gap-3">
        <span className="inline-flex items-center gap-2 text-base font-semibold text-pen">
          <Wordmark size="md" />
          <span className="sr-only">{L("सारथी", "Sarthi")}</span>
        </span>
        <button type="button" className="btn btn-quiet btn-sm" onClick={() => speaker.speak(spoken || text, lang, spoken ? null : audio)} aria-label={L("दोबारा सुनें", "Replay")}>
          {speaker.speaking ? <Loader2 className="animate-spin" size={18} aria-hidden="true" /> : <Volume2 size={18} aria-hidden="true" />}{L("दोबारा सुनें", "Replay")}
        </button>
      </div>
      <p className="display-md text-[1.9rem] text-ink sm:text-[2.2rem]">{text}</p>
      {speaker.via === "browser" && <p className="mt-2 text-sm text-ink-soft" data-testid="browser-voice">{L("आवाज़: ब्राउज़र वॉइस", "Voice: browser voice")}</p>}
      {speaker.via === "no-voice" && <p className="mt-2 text-sm text-ink-soft" data-testid="no-voice">{L("इस फ़ोन में इस भाषा की आवाज़ नहीं है, इसलिए सारथी बोलकर नहीं सुना रहा। कृपया ऊपर लिखा पढ़िए।", "This phone has no voice for this language, so Sarthi is not reading aloud. Please read the text above.")}</p>}
    </div>
  );
}
