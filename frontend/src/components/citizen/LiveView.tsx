"use client";
import { useCallback, useMemo, useState } from "react";
import { Loader2, ShieldAlert, Square } from "lucide-react";
import { api } from "@/lib/api";
import type { AgentEvent, Session } from "@/lib/types";
import { useEvents } from "@/lib/useEvents";
import { useLang } from "../LangProvider";
import { ApprovedFields, buildLog, CallHeader, CallLog, callPhase, disclosedFields, useElapsed } from "../call/CallLog";

export function LiveView({ session, onChange }: { session: Session; onChange: () => Promise<void> }) {
  const { L, lang } = useLang();
  const [stopping, setStopping] = useState(false);
  const [resolving, setResolving] = useState(false);
  const signal = useCallback((e: AgentEvent | "done") => {
    if (e === "done" || ["handoff", "outcome", "error", "reference"].includes(e.type)) void onChange();
  }, [onChange]);
  const { events, connError } = useEvents(session.id, signal);
  const suspended = session.state === "suspended_handoff";
  const entries = useMemo(() => buildLog(events, lang === "hi"), [events, lang]);
  const said = useMemo(() => disclosedFields(events), [events]);
  const phase = callPhase(events, session.state);
  const elapsed = useElapsed(events, !suspended);
  // What paused the call: a credential request (OTP/PIN) or a Sarthi Shield scam pattern
  const scam = useMemo(() => {
    const h = [...events].reverse().find((e) => e.type === "handoff");
    if (h?.data?.reason !== "scam_request") return null;
    const s = [...events].reverse().find((e) => e.type === "safety" && e.data?.code === "scam_request");
    // text_local: the full warning in the citizen's regional language (the helpline itself may have spoken English)
    return { hi: String(s?.data?.reason_hi ?? ""), en: String(s?.data?.reason ?? ""), local: h?.data?.text_local ? String(h.data.text_local) : null };
  }, [events]);

  // Structured Shield incident (backend tools.shield_incident): what was asked, what was blocked, what is protected, next steps.
  const incident = useMemo(() => {
    const h = [...events].reverse().find((e) => e.type === "handoff");
    return (h?.data?.incident as Incident | undefined) ?? null;
  }, [events]);

  const stop = async () => { setStopping(true); try { await api.revoke(session.id); } finally { await onChange(); } };
  const resolve = async (a: "resume" | "end") => { setResolving(true); try { await api.resolveHandoff(session.id, a); } finally { await onChange(); setResolving(false); } };

  return (
    <section aria-labelledby="lv" className="flex flex-col gap-6">
      <div>
        <h1 id="lv" className="display text-[2.1rem] sm:text-[2.6rem]">{L("सारथी आपके लिए कॉल पर है", "Sarthi is on the call for you")}</h1>
        <p className="mt-1 text-xl text-ink-soft">{L("आपको लाइन पर रुकने की ज़रूरत नहीं। हर कदम यहाँ लिखा जा रहा है।", "You do not need to stay on the line. Every step is written down here.")}</p>
      </div>

      {suspended && (
        <div role="alert" className="sheet log-in border-2 border-stop" data-testid="handoff">
          <p className="flex items-start gap-3 text-xl font-bold"><ShieldAlert className="mt-0.5 shrink-0 text-stop" size={28} aria-hidden="true" />{scam ? L("हेल्पलाइन ने धोखे जैसी माँग की। सारथी ने मना कर दिया।", "The helpline made a scam-like request. Sarthi refused.") : L("हेल्पलाइन ने OTP माँगा। सारथी ने मना कर दिया।", "The helpline asked for an OTP. Sarthi refused.")}</p>
          <p className="mt-2 text-lg">{scam
            ? L(`${scam.hi} कुछ भरा या भेजा नहीं गया। कॉल अभी रुकी है; आप तय कीजिए।`, `${scam.en} Nothing was paid or shared. The call is paused until you decide.`)
            : L("OTP कभी किसी को नहीं देना होता, बैंक को भी नहीं। आपकी कोई जानकारी नहीं गई। कॉल अभी रुकी है; आप तय कीजिए।", "An OTP is never given to anyone, not even the bank. Nothing of yours was shared. The call is paused until you decide.")}</p>
          {scam?.local && <p className="mt-3 border-t border-rule pt-3 text-lg font-semibold" data-testid="shield-local" lang={session.language}>{scam.local}</p>}
          {incident && <IncidentList incident={incident} />}
          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            <button type="button" className="btn btn-primary" onClick={() => resolve("resume")} disabled={resolving}>{scam ? L("बिना कुछ भेजे जारी रखें", "Continue without paying or sharing") : L("बिना OTP के जारी रखें", "Continue without the OTP")}</button>
            <button type="button" className="btn btn-quiet" onClick={() => resolve("end")} disabled={resolving}>{L("कॉल खत्म करें", "End the call")}</button>
          </div>
        </div>
      )}

      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="overflow-hidden rounded-[14px] border border-rule bg-sheet" data-testid="live-current">
          <CallHeader institution={session.complaint?.institution?.name.replace(/\s*\(Simulated\)/i, "") ?? ""} phase={phase} elapsed={elapsed} />
          {entries.length === 0
            ? <p className="flex items-center gap-2 px-5 py-6 text-lg text-ink-soft"><Loader2 className="animate-spin" size={20} aria-hidden="true" />{L("नंबर मिला रहा हूँ…", "Dialling…")}</p>
            : <CallLog entries={entries} className="max-h-[62vh] overflow-y-auto" />}
          {connError && <p className="border-t border-rule px-5 py-2 text-base text-stop">{L("कनेक्शन दोबारा जोड़ रहे हैं…", "Reconnecting…")}</p>}
        </div>

        <aside className="flex flex-col gap-4 lg:sticky lg:top-4">
          <div className="sheet"><ApprovedFields session={session} said={said} /></div>
          <button type="button" className="btn btn-stop w-full" onClick={stop} disabled={stopping}>
            {stopping ? <Loader2 className="animate-spin" aria-hidden="true" /> : <Square size={18} aria-hidden="true" />}{L("रोकें और अनुमति वापस लें", "Stop and take back permission")}
          </button>
        </aside>
      </div>
    </section>
  );
}

interface Incident {
  request_text: string; category: string; risk: string; risk_explanation: [string, string]; blocked_action: [string, string];
  protected: [string, string]; call_suspended: boolean; language: string; next_steps: [string, string]; audit_seq: number | null;
}
const CATEGORY_NAME: Record<string, [string, string]> = {
  credential: ["गोपनीय कोड माँगना", "Credential theft (OTP / PIN / password)"], advance_fee: ["फ़र्ज़ी रिफंड शुल्क", "Fake refund fee"],
  remote_access: ["रिमोट एक्सेस ऐप", "Remote-access app"], qr_collect: ["क्यूआर / कलेक्ट रिक्वेस्ट", "QR code / collect request"],
  suspicious_transfer: ["संदिग्ध ट्रांसफ़र", "Suspicious money transfer"], off_channel: ["निजी चैट या अनजान लिंक", "Personal chat or unknown link"],
  social_engineering: ["दबाव या गोपनीयता", "Pressure or secrecy"],
};

/** The nine elements of a Shield stop, from the backend's incident record. */
function IncidentList({ incident: i }: { incident: Incident }) {
  const { L, lang } = useLang();
  const pick = (p: [string, string]) => (lang === "hi" ? p[1] : p[0]);
  const rows: [string, string, React.ReactNode][] = [
    ["request", L("हेल्पलाइन की संदिग्ध माँग", "Suspicious request received"), <q key="q">{i.request_text}</q>],
    ["category", L("धोखे का प्रकार", "Scam category"), pick(CATEGORY_NAME[i.category] ?? [i.category, i.category])],
    ["risk", L("जोखिम", "Risk"), <span key="r"><b className="uppercase text-stop">{i.risk === "high" ? L("ऊँचा", "High") : i.risk}</b> · {pick(i.risk_explanation)}</span>],
    ["blocked", L("रोका गया कदम", "Action blocked"), pick(i.blocked_action)],
    ["protected", L("सुरक्षित जानकारी", "Information protected"), pick(i.protected)],
    ["suspended", L("कॉल", "Call"), i.call_suspended ? L("सिम्युलेटेड कॉल रोकी गई", "Simulated call suspended") : L("जारी", "Continuing")],
    ["language", L("आपकी भाषा में सूचना", "You were told in your language"), i.language.toUpperCase()],
    ["next", L("अब क्या करें", "Safe next steps"), pick(i.next_steps)],
    ["audit", L("रिकॉर्ड", "Audit trail"), i.audit_seq != null ? L(`घटना #${i.audit_seq} के रूप में दर्ज`, `Recorded as event #${i.audit_seq}`) : L("दर्ज", "Recorded")],
  ];
  return (
    <dl className="mt-4 grid gap-0 border-t border-rule text-base" data-testid="shield-incident">
      {rows.map(([k, label, v], n) => (
        <div key={k} data-row={k} className="grid gap-1 border-b border-rule-soft py-2 sm:grid-cols-[14rem_1fr]">
          <dt className="font-semibold text-ink-soft"><span className="mr-2 text-stop">{n + 1}.</span>{label}</dt>
          <dd>{v}</dd>
        </div>
      ))}
    </dl>
  );
}
