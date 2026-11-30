"use client";
import { Check, Pencil, Volume2, X } from "lucide-react";
import type { Session } from "@/lib/types";
import type { useSpeaker } from "@/lib/voice";
import { useLang } from "../LangProvider";
import { SimBadge } from "../ui";
import { CATEGORY_LABEL, fieldLabel, fieldValue } from "@/lib/labels";

export function ReadbackView({ session, speaker, busy, correcting, onApprove, onChange, onCancel, composer }: {
  session: Session; speaker: ReturnType<typeof useSpeaker>; busy: boolean; correcting: boolean;
  onApprove: () => void; onChange: () => void; onCancel: () => void; composer: React.ReactNode;
}) {
  const { L, lang } = useLang();
  const hi = lang === "hi";
  const c = session.complaint!;
  // regional sessions: the server's readback in the citizen's language is the summary to show
  const regional = session.language !== "hi" && session.language !== "en";
  const summary = regional && session.last_prompt?.text ? session.last_prompt.text : hi ? c.summary_hi : c.summary_en;
  const facts = Object.entries(c.fields).filter(([k, v]) => v != null && v !== "" && !k.startsWith("__"));
  return (
    <section aria-labelledby="rb" className="grid items-start gap-8 lg:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)] lg:gap-12">
      <div className="flex flex-col gap-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h1 id="rb" className="display text-[2.1rem] sm:text-[2.6rem]">{L("क्या मैंने सही समझा?", "Did I get this right?")}</h1>
          {session.last_prompt && (
            <button type="button" className="btn btn-quiet btn-sm" data-testid="readback-replay" onClick={() => speaker.speak(session.last_prompt!.speak || session.last_prompt!.text, session.last_prompt!.language, session.last_prompt!.audio_url)}>
              <Volume2 size={18} aria-hidden="true" />{L("सुनें", "Listen")}{speaker.via === "browser" && <span className="text-sm font-normal">({L("ब्राउज़र वॉइस", "browser voice")})</span>}
            </button>
          )}
        </div>
        <article className="sheet p-0" data-testid="readback">
          <div className="border-b border-rule px-5 py-4">
            <p className="text-base font-semibold text-ink-soft">{CATEGORY_LABEL[c.category]?.[hi ? 0 : 1]}</p>
            <p className="display-md mt-1 text-[1.5rem]" lang={session.language} data-testid="readback-summary">{summary}</p>
          </div>
          {facts.length > 0 && (
            <dl className="px-5">
              {facts.map(([k, v]) => (
                <div key={k} className="flex items-baseline justify-between gap-4 border-b border-rule-soft py-2.5 last:border-b-0">
                  <dt className="text-ink-soft">{fieldLabel(k, hi)}</dt><dd className="text-right font-semibold">{fieldValue(k, v, hi)}</dd>
                </div>
              ))}
            </dl>
          )}
          {c.institution && (
            <p className="flex flex-wrap items-center gap-2 border-t border-rule bg-inland/50 px-5 py-3 text-base">
              <span className="text-ink-soft">{L("शिकायत यहाँ होगी:", "Complaint goes to:")}</span><strong>{c.institution.name.replace(/\s*\(Simulated\)/i, "")}</strong><SimBadge />
            </p>
          )}
        </article>
      </div>

      <div className="flex flex-col gap-3 lg:pt-[4.5rem]">
        {!correcting ? (
          <>
            <button type="button" className="btn btn-primary min-h-16 text-xl" onClick={onApprove} disabled={busy}><Check aria-hidden="true" />{L("हाँ, सही है", "Yes, correct")}</button>
            <button type="button" className="btn btn-quiet" onClick={onChange} disabled={busy}><Pencil size={20} aria-hidden="true" />{L("बदलना है", "Change something")}</button>
            <button type="button" className="btn btn-stop" onClick={onCancel} disabled={busy}><X size={20} aria-hidden="true" />{L("रद्द करें", "Cancel")}</button>
            <p className="mt-2 text-base text-ink-soft">{L("अभी कोई कॉल नहीं हुई है। अगले कदम में आप तय करेंगे कि क्या बताया जाए।", "No call has been made yet. Next you decide what may be shared.")}</p>
            {/* zero typing: say "haan, sahi hai", a correction, "dobara" or "ruko" without pressing anything else first */}
            <div className="sheet mt-2" data-testid="readback-voice">
              <p className="mb-2 text-base">{L("बोलकर भी बता सकते हैं: “हाँ, सही है”, या जो बदलना है।", "You can also say it: “Yes, that's right”, or what to change.")}</p>
              {composer}
            </div>
          </>
        ) : (
          <div className="sheet log-in">
            <p className="mb-3 text-xl font-semibold">{L("क्या बदलना है? बोलकर या लिखकर बताइए।", "What should change? Say it or type it.")}</p>
            {composer}
          </div>
        )}
      </div>
    </section>
  );
}
