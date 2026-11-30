"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { Ban, Check, Loader2, ShieldCheck, Volume2 } from "lucide-react";
import { api, ApiError, errorMessage } from "@/lib/api";
import type { ConsentPreview, IvrVariant, Session } from "@/lib/types";
import type { useSpeaker } from "@/lib/voice";
import { useLang } from "../LangProvider";
import { SimBadge } from "../ui";

/**
 * Renders ONLY the server's consent preview: the same object is spoken, approved (by digest) and enforced by the
 * gateway. Approval is the button, or a deliberate spoken phrase bound to this preview's digest.
 */
export function ConsentView({ session, initial, speaker, composer, onBack, onStarted, onCancel, voiceApproval }: {
  session: Session; initial?: ConsentPreview | null; speaker: ReturnType<typeof useSpeaker>;
  /** mic for spoken approval or corrections; rendered under the button */
  composer?: React.ReactNode;
  onBack: () => void; onStarted: () => Promise<void>; onCancel: () => void;
  /** set by the parent when a spoken approval arrives; handled here so it is bound to the preview digest */
  voiceApproval?: { text: string; n: number; reject: (t: string) => void } | null;
}) {
  const { L, lang } = useLang();
  const hi = lang === "hi";
  // the preview carries its own language; label/display/spoken are in that language
  const pick = (o: { label?: string; label_hi: string; label_en: string }) => o.label ?? (hi ? o.label_hi : o.label_en);
  const [pv, setPv] = useState<ConsentPreview | null>(initial && initial.complaint_version === session.complaint_version ? initial : null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [dupId, setDupId] = useState<string | null>(null);
  const spokeFor = useRef<string | null>(initial?.digest ?? null); // the parent already spoke a preview that came with a turn

  useEffect(() => {
    if (pv && pv.complaint_version === session.complaint_version) return;
    api.consentPreview(session.id).then(setPv).catch((e) => setErr(errorMessage(e)));
  }, [session.id, session.complaint_version, pv]);

  // Speak the exact preview once per digest (not again on re-render).
  useEffect(() => {
    if (!pv || spokeFor.current === pv.digest) return;
    spokeFor.current = pv.digest;
    speaker.speak(pv.spoken, pv.language ?? session.language, null);
  }, [pv, session.language, speaker]);

  const go = useCallback(async (via: "button" | "voice", utterance?: string) => {
    if (!pv) return;
    setBusy(true); setErr(null); speaker.stop();
    try {
      await api.consent(session.id, "approve", pv.complaint_version, { preview_digest: pv.digest, via, utterance });
      // Demo switch for judges: /file?helpline=scam|reordered|chaos picks the SIMULATED helpline variant (default: standard).
      const hv = typeof window !== "undefined" ? new URLSearchParams(window.location.search).get("helpline") : null;
      const r = await api.startCall(session.id, hv && ["standard", "reordered", "nested", "chaos", "scam"].includes(hv) ? hv as IvrVariant : undefined);
      if (r.duplicate) { setDupId(r.complaint_id ?? ""); setBusy(false); return; }
      await onStarted();
    } catch (e) {
      setBusy(false);
      if (e instanceof ApiError && e.code === "not_deliberate" && utterance) { voiceApproval?.reject(utterance); return; }
      if (e instanceof ApiError && e.code === "stale_preview") { setPv(null); spokeFor.current = null; setErr("stale_preview"); return; }
      setErr(errorMessage(e));
    }
  }, [pv, session.id, speaker, onStarted, voiceApproval]);

  const lastVoice = useRef(0);
  useEffect(() => {
    if (voiceApproval && voiceApproval.n !== lastVoice.current && pv && !busy) { lastVoice.current = voiceApproval.n; void go("voice", voiceApproval.text); }
  }, [voiceApproval, pv, busy, go]);

  if (dupId !== null) {
    return (
      <section aria-labelledby="cn" className="flex max-w-2xl flex-col gap-5" data-testid="duplicate">
        <h1 id="cn" className="display text-[2.1rem] sm:text-[2.6rem]">{L("यह शिकायत पहले से दर्ज है", "This complaint is already registered")}</h1>
        <p className="text-xl text-ink-soft">{L("पिछले 7 दिनों में यही शिकायत दर्ज हो चुकी है। दोबारा कॉल करने से नई संख्या मिलेगी और मामला उलझेगा, इसलिए सारथी कॉल नहीं करेगा।", "The same complaint was registered in the last 7 days. Calling again would create a second number and muddle the case, so Sarthi will not call.")}</p>
        <div className="flex flex-col gap-3 sm:flex-row">
          {dupId && <Link href={`/complaints/${dupId}`} className="btn btn-primary">{L("पुरानी शिकायत देखें", "View the existing complaint")}</Link>}
          <button type="button" className="btn btn-quiet" onClick={onCancel}>{L("नई शुरुआत करें", "Start over")}</button>
        </div>
      </section>
    );
  }

  return (
    <section aria-labelledby="cn" className="grid items-start gap-8 lg:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)] lg:gap-12">
      <div className="flex flex-col gap-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h1 id="cn" className="display text-[2.1rem] sm:text-[2.6rem]">{L("आपकी अनुमति", "Your permission")}</h1>
          {pv && <button type="button" className="btn btn-quiet btn-sm" data-testid="consent-replay" onClick={() => speaker.speak(pv.spoken, pv.language ?? session.language, null)}>
            <Volume2 size={18} aria-hidden="true" />{L("फिर सुनें", "Hear again")}</button>}
        </div>
        {!pv ? <p className="text-lg text-ink-soft"><Loader2 className="mr-2 inline animate-spin" aria-hidden="true" />{L("अनुमति का ब्योरा ला रहा हूँ…", "Loading exactly what you are allowing…")}</p> : (
          <article className="sheet p-0" data-testid="consent" data-digest={pv.digest} data-version={pv.complaint_version}>
            <div className="border-b border-rule px-5 py-4">
              <p className="text-base text-ink-soft">{L("सारथी इस हेल्पलाइन पर कॉल करेगा", "Sarthi will call this helpline")}</p>
              <p className="display-md mt-1 flex flex-wrap items-center gap-2 text-2xl">{pv.institution.name_en} <SimBadge /></p>
            </div>
            <div className="border-b border-rule px-5 py-4">
              <p className="mb-2 text-lg font-semibold">{L("सिर्फ़ ये बातें बताई जाएँगी", "Only these details may be shared")}</p>
              <ul data-testid="consent-fields">
                {pv.fields.map((f) => (
                  <li key={f.key} data-field={f.key} className="flex items-center gap-3 border-b border-rule-soft py-2 last:border-b-0">
                    <Check size={18} className="shrink-0 text-stamp" aria-hidden="true" />
                    <span className="flex-1 text-ink-soft">{pick(f)}</span><strong>{f.display ?? (hi ? f.display_hi : f.display_en)}</strong>
                  </li>
                ))}
              </ul>
              {pv.withheld.length > 0 && <p className="mt-2 text-sm text-ink-soft" data-testid="consent-withheld">{L("बाकी बातें (जैसे आपका पूरा विवरण) नहीं बताई जाएँगी।", "Anything else (such as your full description) will not be shared.")}</p>}
            </div>
            <div className="border-b border-rule px-5 py-4">
              <p className="mb-1 flex items-center gap-2 text-lg font-semibold"><ShieldCheck size={20} className="text-pen" aria-hidden="true" />{L("सारथी यह कर सकता है", "Sarthi may")}</p>
              <ul className="list-inside list-disc space-y-0.5 text-lg marker:text-pen">{pv.permitted_actions.map((a) => <li key={a.key}>{pick(a)}</li>)}</ul>
            </div>
            <div className="m-4 rounded-[10px] border-[3px] border-double border-stop px-4 py-3">
              <p className="mb-1 flex items-center gap-2 text-lg font-bold text-stop"><Ban size={20} aria-hidden="true" />{L("सारथी यह कभी नहीं करेगा", "Sarthi will never")}</p>
              <ul className="list-inside list-disc space-y-0.5 text-lg marker:text-stop">{pv.never.map((n) => <li key={n.label_en}>{pick(n)}</li>)}</ul>
            </div>
          </article>
        )}
      </div>
      <div className="flex flex-col gap-3 lg:pt-[4.5rem]">
        {err && <p role="alert" className="sheet border-2 border-stop font-semibold text-stop">{err === "consent_required" ? L("अनुमति दर्ज नहीं हुई। फिर से दबाइए।", "Permission was not recorded. Press it again.")
          : err === "stale_preview" ? L("ब्योरा बदल गया था। नया ब्योरा देखकर फिर अनुमति दीजिए।", "The details changed. Check the updated details and allow again.")
          : `${L("कॉल शुरू नहीं हो पाई", "The call did not start")} (${err})`}</p>}
        <button type="button" className="btn btn-primary min-h-16 text-xl" onClick={() => void go("button")} disabled={busy || !pv}>{busy ? <Loader2 className="animate-spin" aria-hidden="true" /> : <Check aria-hidden="true" />}{L("अनुमति देता हूँ, कॉल शुरू करें", "I allow this. Start the call")}</button>
        <button type="button" className="btn btn-quiet" onClick={onBack} disabled={busy}>{L("वापस जाइए", "Go back")}</button>
        <button type="button" className="btn btn-stop" onClick={onCancel} disabled={busy}>{L("रद्द करें", "Cancel")}</button>
        <p className="mt-2 text-base text-ink-soft">{L("कॉल के बीच कभी भी “रोकें” दबाकर अनुमति वापस ले सकते हैं।", "You can press Stop at any point in the call to take this permission back.")}</p>
        {composer && pv && (
          <div className="sheet mt-2" data-testid="consent-voice">
            <p className="mb-2 text-base">{L("बोलकर भी अनुमति दे सकते हैं: “हाँ, मैं अनुमति देता हूँ”। सिर्फ़ “हाँ” काफ़ी नहीं है।", "You can also say: “Yes, I allow this call”. Just “yes” is not enough.")}</p>
            {composer}
          </div>
        )}
      </div>
    </section>
  );
}
