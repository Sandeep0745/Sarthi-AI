"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowLeft, ExternalLink, FileDown, Loader2, Mic, ScrollText } from "lucide-react";
import { api } from "@/lib/api";
import type { Complaint, EscalationDraft } from "@/lib/types";
import { CATEGORY_LABEL, fieldLabel, fieldValue, fmtDate } from "@/lib/labels";
import { useSpeaker } from "@/lib/voice";
import { useLang } from "../LangProvider";
import { CitizenHeader, MockBanner, SimFooter, StatusChip } from "../ui";
import { Deadlines, Stamp } from "./Deadlines";
import { CallRecord } from "../call/CallLog";

const HISTORY: Record<string, [string, string]> = {
  registered: ["हेल्पलाइन पर दर्ज हुई", "Registered on the helpline"],
  status_query: ["आपने स्थिति पूछी", "You asked for the status"],
  failed: ["दर्ज नहीं हो पाई", "Not registered"],
  cancelled: ["आपने कॉल रोकी", "You stopped the call"],
};

export function ComplaintDetail({ id }: { id: string }) {
  const { L, lang } = useLang();
  const hi = lang === "hi";
  const [c, setC] = useState<Complaint | null>(null);
  const [err, setErr] = useState(false);
  const [esc, setEsc] = useState<EscalationDraft | null>(null);
  const [answer, setAnswer] = useState<string | null>(null);
  const [asking, setAsking] = useState(false);
  const [q, setQ] = useState("");
  const speaker = useSpeaker();

  useEffect(() => {
    api.getComplaint(id).then((x) => { if (x) setC(x); else setErr(true); }).catch(() => setErr(true));
    api.escalation(id).then(setEsc).catch(() => {});
  }, [id]);

  const ask = async (text?: string) => {
    setAsking(true);
    try {
      const r = await api.statusQuery(id, text);
      setAnswer(r.spoken_text); setC(r.complaint);
      speaker.speak(r.spoken_text, lang, r.audio_url);
    } catch { setAnswer(L("अभी स्थिति नहीं मिल पाई। थोड़ी देर बाद फिर पूछिए।", "Could not get the status right now. Ask again in a moment.")); }
    finally { setAsking(false); }
  };

  return (
    <>
      <MockBanner /><CitizenHeader />
      <main className="mx-auto w-full max-w-5xl px-4 pt-5 sm:px-6">
        <Link href="/complaints" className="inline-flex min-h-12 items-center gap-1.5 font-semibold text-pen"><ArrowLeft size={20} aria-hidden="true" />{L("सभी शिकायतें", "All complaints")}</Link>
        {err && <p role="alert" className="sheet mt-3 border-2 border-stop text-stop">{L("यह शिकायत नहीं मिली। सूची से फिर चुनिए।", "This complaint was not found. Pick it again from the list.")}</p>}
        {!c && !err && <p className="mt-3 text-lg text-ink-soft" role="status">{L("खुल रहा है…", "Loading…")}</p>}
        {c && (
          <div className="mt-3 grid items-start gap-8 lg:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)] lg:gap-12">
            <div className="flex flex-col gap-6">
              <header>
                <h1 className="display text-[2.1rem] sm:text-[2.6rem]">{CATEGORY_LABEL[c.category]?.[hi ? 0 : 1]}</h1>
                <p className="mt-1 flex flex-wrap items-center gap-x-4 gap-y-1 text-lg text-ink-soft"><span>{c.institution.name.replace(/\s*\(Simulated\)/i, "")}</span><StatusChip status={c.status} /></p>
              </header>
              {c.reference_id ? <div><Stamp refId={c.reference_id} date={c.created_at} /></div> : <p className="text-lg text-ink-soft" data-testid="reference-id">{L("कोई शिकायत संख्या नहीं", "No complaint number")}</p>}

              <div className="sheet p-5 sm:p-6">
                <h2 className="display-md mb-4 text-2xl">{L("तारीखें", "Dates")}</h2>
                <Deadlines c={c} />
              </div>

              <CallRecord sessionId={c.session_id} institution={c.institution.name.replace(/\s*\(Simulated\)/i, "")} />

              <div className={`rounded-[14px] p-5 sm:p-6 ${esc?.eligible ? "border-2 border-dashed border-ink-soft bg-sheet" : "border border-rule bg-sheet"}`} data-testid="escalation">
                <h2 className="display-md text-2xl">{L("आगे की शिकायत", "Escalation")}</h2>
                {esc?.eligible ? (
                  <>
                    <p className="mt-1 text-base font-semibold text-ink-soft">{L("मसौदा है, भेजा नहीं गया। भेजना आपके हाथ में है।", "A draft, not sent. Sending it is up to you.")}</p>
                    {esc.channel_name && <p className="mt-2">{L("कहाँ भेजें:", "Where to send:")} <a className="font-semibold text-pen underline" href={esc.channel_url} target="_blank" rel="noreferrer">{esc.channel_name}</a></p>}
                    <pre className="mt-3 whitespace-pre-wrap rounded-[10px] bg-inland/60 p-4 font-[inherit] text-base leading-relaxed">{hi ? esc.draft_hi : esc.draft_en}</pre>
                    {esc.attachments?.length ? <p className="mt-2 text-base text-ink-soft">{L("साथ लगाइए:", "Attach:")} {esc.attachments.join(", ")}</p> : null}
                  </>
                ) : (
                  <p className="mt-1 text-lg text-ink-soft">{esc ? ((hi ? esc.reason_hi || esc.reason : esc.reason) ?? L("अभी आगे शिकायत की ज़रूरत नहीं।", "Escalation is not open yet.")) : L("जाँच रहे हैं…", "Checking…")}</p>
                )}
              </div>
            </div>

            <aside className="flex flex-col gap-6">
              <div className="sheet p-5 sm:p-6">
                <h2 className="display-md text-2xl">{L("स्थिति पूछिए", "Ask for the status")}</h2>
                <button type="button" className="btn btn-primary mt-3 w-full" onClick={() => ask()} disabled={asking} data-testid="ask-status">
                  {asking ? <Loader2 className="animate-spin" aria-hidden="true" /> : <Mic aria-hidden="true" />}{L("आवाज़ में स्थिति सुनें", "Hear the status")}
                </button>
                <form className="mt-3 flex gap-2" onSubmit={(e) => { e.preventDefault(); void ask(q.trim() || undefined); }}>
                  <label htmlFor="q" className="sr-only">{L("अपना सवाल लिखिए", "Type your question")}</label>
                  <input id="q" className="field" value={q} onChange={(e) => setQ(e.target.value)} placeholder={L("जैसे: पैसा कब तक आएगा?", "e.g. when should the money come back?")} />
                  <button type="submit" className="btn btn-quiet shrink-0" disabled={asking}>{L("पूछें", "Ask")}</button>
                </form>
                <div aria-live="polite">{answer && <p className="log-in mt-4 border-l-4 border-pen pl-4 text-xl" data-testid="status-answer">{answer}{speaker.via === "browser" && <span className="mt-1 block text-sm text-ink-soft">{L("आवाज़: ब्राउज़र वॉइस", "Voice: browser voice")}</span>}</p>}</div>
              </div>

              <div className="sheet p-5 sm:p-6">
                <h2 className="display-md text-2xl">{L("रसीद", "Receipt")}</h2>
                <p className="mt-1 text-base text-ink-soft">{L("हिंदी और अंग्रेज़ी में, प्रिंट करने लायक।", "In Hindi and English, ready to print.")}</p>
                <div className="mt-3 flex flex-wrap gap-3">
                  <a className="btn btn-quiet btn-sm" href={api.receiptUrl(c.id)} target="_blank" rel="noreferrer"><ScrollText size={18} aria-hidden="true" />{L("रसीद देखें", "View receipt")}</a>
                  <a className="btn btn-quiet btn-sm" href={api.receiptUrl(c.id, true)} download><FileDown size={18} aria-hidden="true" />{L("डाउनलोड", "Download")}</a>
                </div>
              </div>

              <div className="sheet p-5 sm:p-6">
                <h2 className="display-md text-2xl">{L("शिकायत में दर्ज बातें", "What the complaint says")}</h2>
                <dl className="mt-2">
                  {Object.entries(c.fields).filter(([k, v]) => v != null && !k.startsWith("__")).map(([k, v]) => (
                    <div key={k} className="flex items-baseline justify-between gap-4 border-b border-rule-soft py-2 last:border-b-0"><dt className="text-ink-soft">{fieldLabel(k, hi)}</dt><dd className="text-right font-semibold">{fieldValue(k, v, hi)}</dd></div>
                  ))}
                </dl>
                <h3 className="mt-5 text-lg font-semibold">{L("अब तक", "So far")}</h3>
                <ol className="mt-2">
                  {c.history.map((h, i) => (
                    <li key={i} className="border-b border-rule-soft py-2 last:border-b-0">
                      <p className="font-semibold">{HISTORY[h.event] ? (hi ? HISTORY[h.event][0] : HISTORY[h.event][1]) : h.event}</p>
                      {(hi ? h.detail_hi : h.detail) && <p className="text-base text-ink-soft">{hi ? h.detail_hi : h.detail}</p>}
                      <p className="text-sm text-ink-soft">{fmtDate(h.ts, hi)}</p>
                    </li>
                  ))}
                </ol>
                {c.rules.length > 0 && (
                  <>
                    <h3 className="mt-5 text-lg font-semibold">{L("लागू नियम", "Rules that apply")}</h3>
                    <ul className="mt-1">
                      {c.rules.map((r) => (
                        <li key={r.rule_id} className="border-b border-rule-soft py-2 text-base last:border-b-0">
                          <a href={r.source_url} target="_blank" rel="noreferrer" className="inline-flex items-start gap-1 text-pen underline underline-offset-2">{r.title}<ExternalLink size={13} className="mt-1.5 shrink-0" aria-hidden="true" /></a>
                          <span className="block text-sm text-ink-soft">{r.verification === "verified" ? L("स्रोत जाँचा गया", "Source checked") : L("जाँच बाकी", "Not yet verified")}</span>
                        </li>
                      ))}
                    </ul>
                  </>
                )}
              </div>
            </aside>
          </div>
        )}
      </main>
      <SimFooter />
    </>
  );
}
