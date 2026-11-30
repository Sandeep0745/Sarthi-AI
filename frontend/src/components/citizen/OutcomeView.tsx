"use client";
import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { FileDown, Plus, Volume2 } from "lucide-react";
import { api, errorMessage } from "@/lib/api";
import type { Complaint, Session } from "@/lib/types";
import type { useSpeaker } from "@/lib/voice";
import { useLang } from "../LangProvider";
import { Deadlines, Stamp } from "../tracker/Deadlines";
import { CallRecord } from "../call/CallLog";

export function OutcomeView({ session, onNew, speaker, onRetry }: { session: Session; onNew: () => void; speaker?: ReturnType<typeof useSpeaker>; onRetry?: () => Promise<void> }) {
  const [retrying, setRetrying] = useState(false);
  const [retryErr, setRetryErr] = useState<string | null>(null);
  const { L } = useLang();
  const [c, setC] = useState<Complaint | null>(null);
  useEffect(() => { if (session.complaint_id) api.getComplaint(session.complaint_id).then(setC).catch(() => {}); }, [session.complaint_id]);
  const ok = session.state === "registered";
  const p = session.last_prompt;
  const spoken = useRef(false);
  const sayRef = () => { if (p && speaker) speaker.speak(p.speak || p.text, p.language, p.speak ? null : p.audio_url); };
  // Speak the verified reference once, digit by digit (leading zeros kept), so it can be written down.
  useEffect(() => { if (ok && p?.kind === "outcome" && !spoken.current) { spoken.current = true; sayRef(); } });

  if (!ok) {
    return (
      <section className="flex max-w-2xl flex-col gap-6" aria-labelledby="oc" data-testid="outcome-failed">
        <h1 id="oc" className="display text-[2.1rem] sm:text-[2.6rem]">{session.state === "cancelled" ? L("कॉल रोक दी गई", "The call was stopped") : L("शिकायत दर्ज नहीं हो पाई", "The complaint was not registered")}</h1>
        <p className="text-xl text-ink-soft">{session.state === "cancelled"
          ? L("आपने अनुमति वापस ले ली, इसलिए सारथी ने कॉल काट दी। इसके बाद कोई जानकारी नहीं बताई गई।", "You took back permission, so Sarthi hung up. Nothing more was shared after that.")
          : L("हेल्पलाइन से शिकायत संख्या नहीं मिली। आपकी कोई और जानकारी साझा नहीं हुई। आप फिर से कोशिश कर सकते हैं।", "The helpline did not give a complaint number. Nothing else of yours was shared. You can try again.")}</p>
        {session.recovery && (
          <p className="sheet border-2 border-dashed text-lg" data-testid="recovery" data-status={session.recovery.status}>
            {session.recovery.status === "uncertain"
              ? L("कॉल टूट गई और हेल्पलाइन का रिकॉर्ड अभी जाँचा नहीं जा सका। शिकायत दर्ज हुई या नहीं, यह पक्का नहीं। दोहरी शिकायत से बचने के लिए सारथी बिना जाँचे दोबारा कॉल नहीं करेगा।",
                  "The call broke off and the helpline's record could not be checked yet. Whether the complaint was registered is uncertain. To avoid a duplicate, Sarthi will not call again until it can check.")
              : L("कॉल बीच में टूटी। सारथी ने हेल्पलाइन का रिकॉर्ड जाँचा: कोई शिकायत दर्ज नहीं हुई। फिर से कोशिश करना सुरक्षित है।",
                  "The call broke off. Sarthi checked the helpline's record: nothing was registered. Trying again is safe.")}
          </p>
        )}
        {retryErr && <p role="alert" className="font-semibold text-stop">{retryErr === "409" ? L("अभी भी जाँच नहीं हो पाई। थोड़ी देर बाद फिर दबाइए।", "Still could not check. Try again in a little while.") : retryErr}</p>}
        <div className="flex flex-col gap-3 sm:flex-row">
          {onRetry && session.state === "failed" && session.consent?.valid && (
            <button type="button" className="btn btn-primary" data-testid="retry-call" disabled={retrying}
              onClick={async () => { setRetrying(true); setRetryErr(null); try { await onRetry(); } catch (e) { setRetryErr(errorMessage(e)); } finally { setRetrying(false); } }}>
              {session.recovery?.status === "uncertain" ? L("फिर जाँचें", "Check again") : L("फिर से कोशिश करें", "Try again")}
            </button>
          )}
          <button type="button" className="btn btn-quiet self-start" onClick={onNew}><Plus aria-hidden="true" />{L("नई शिकायत", "New complaint")}</button>
        </div>
      </section>
    );
  }
  return (
    <section className="grid items-start gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] lg:gap-12" aria-labelledby="oc">
      <div className="flex flex-col gap-6" data-testid="outcome">
        <h1 id="oc" className="display text-[2.1rem] sm:text-[2.6rem]">{L("आपकी शिकायत दर्ज हो गई", "Your complaint is registered")}</h1>
        <div className="py-2">{c?.reference_id ? <Stamp refId={c.reference_id} date={c.created_at} land /> : <p className="text-lg text-ink-soft">{L("शिकायत संख्या ला रहा हूँ…", "Fetching the complaint number…")}</p>}</div>
        {speaker && p?.speak && <button type="button" className="btn btn-quiet self-start" data-testid="say-reference" data-speak={p.speak} onClick={sayRef}><Volume2 aria-hidden="true" />{L("संख्या फिर सुनें", "Hear the number again")}</button>}
        <p className="max-w-xl text-lg text-ink-soft">{L("यह संख्या हेल्पलाइन ने दी है और सारथी ने उसके रिकॉर्ड से मिलाकर जाँची है। पैसा अभी वापस नहीं आया है; आगे क्या होना चाहिए, वह यहाँ लिखा है।", "The helpline issued this number and Sarthi checked it against the helpline's own record. No money has come back yet; what should happen next is listed here.")}</p>
        <p className="text-base text-ink-soft"><span className="tag-sim">{L("सिम्युलेटेड संदर्भ संख्या", "Simulated reference")}</span> {L("डेमो की संख्या है, असली शिकायत नहीं।", "A demo number, not a real complaint.")}</p>
        <div className="flex flex-col gap-3 sm:flex-row sm:flex-wrap">
          {c && <a className="btn btn-primary" href={api.receiptUrl(c.id, true)} download><FileDown aria-hidden="true" />{L("रसीद डाउनलोड करें", "Download receipt")}</a>}
          {c && <Link className="btn btn-quiet" href={`/complaints/${c.id}`}>{L("शिकायत की स्थिति देखें", "Track this complaint")}</Link>}
          <button type="button" className="btn btn-quiet" onClick={onNew}><Plus aria-hidden="true" />{L("नई शिकायत", "New complaint")}</button>
        </div>
      </div>
      {c && (
        <div className="flex flex-col gap-6">
          <div className="sheet p-5 sm:p-6">
            <h2 className="display-md mb-4 text-2xl">{L("आगे क्या होना चाहिए", "What should happen next")}</h2>
            <Deadlines c={c} />
          </div>
          <CallRecord sessionId={session.id} institution={c.institution.name.replace(/\s*\(Simulated\)/i, "")} />
        </div>
      )}
    </section>
  );
}
