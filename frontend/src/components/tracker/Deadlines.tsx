"use client";
import { ExternalLink } from "lucide-react";
import type { Complaint } from "@/lib/types";
import { useLang } from "../LangProvider";

// Plain-words lines for known rules; anything else falls back to the backend's own explanation.
const PLAIN: Record<string, { deadline?: [string, string]; escalate?: [string, string] }> = {
  rbi_tat_upi_merchant: { deadline: ["बैंक को कटा हुआ पैसा अपने आप लौटाना चाहिए (RBI नियम: T+5 दिन)", "The bank should reverse the debit on its own (RBI rule: T+5 days)"] },
  rbi_tat_upi_p2p: { deadline: ["बैंक को कटा हुआ पैसा अपने आप लौटाना चाहिए (RBI नियम: T+1 दिन)", "The bank should reverse the debit on its own (RBI rule: T+1 day)"] },
  rbi_integrated_ombudsman: { escalate: ["जवाब न मिले या ठीक न लगे, तो RBI लोकपाल (cms.rbi.org.in, 14448) के पास जा सकते हैं", "No reply or a poor one: you may go to the RBI Ombudsman (cms.rbi.org.in, 14448)"] },
  electricity_cgrf_billing: {
    deadline: ["बिजली विभाग को बिल की शिकायत निपटानी चाहिए", "The utility should settle the billing complaint"],
    escalate: ["हल न हो, तो उपभोक्ता शिकायत निवारण फ़ोरम (CGRF) के पास जा सकते हैं", "If unresolved, you may approach the Consumer Grievance Redressal Forum (CGRF)"],
  },
};

const fmt = (d: string, hi: boolean) => { try { return new Date(d).toLocaleDateString(hi ? "hi-IN" : "en-IN", { day: "numeric", month: "long" }); } catch { return d; } };

type Item = { when: string; date: string; text: string; verified: boolean | null; url?: string; tone: "done" | "wait" | "later" };

export function Deadlines({ c }: { c: Complaint }) {
  const { L, lang } = useLang();
  const hi = lang === "hi";
  const items: Item[] = [{ when: L("आज", "Today"), date: c.created_at, text: c.reference_id ? L("शिकायत हेल्पलाइन पर दर्ज हुई", "Complaint registered on the helpline") : L("शिकायत तैयार हुई", "Complaint prepared"), verified: null, tone: "done" }];
  for (const r of c.rules) {
    const p = PLAIN[r.rule_id];
    const verified = r.verification === "verified";
    if (r.deadline) items.push({ when: L(`${fmt(r.deadline, hi)} तक`, `By ${fmt(r.deadline, hi)}`), date: r.deadline, text: p?.deadline ? (hi ? p.deadline[0] : p.deadline[1]) : (hi ? r.explanation_hi : r.explanation_en), verified, url: r.source_url, tone: "wait" });
    if (r.escalation_eligible_after) items.push({ when: L(`${fmt(r.escalation_eligible_after, hi)} के बाद`, `After ${fmt(r.escalation_eligible_after, hi)}`), date: r.escalation_eligible_after, text: p?.escalate ? (hi ? p.escalate[0] : p.escalate[1]) : (hi ? r.explanation_hi : r.explanation_en), verified, url: r.source_url, tone: "later" });
  }
  items.sort((a, b) => Date.parse(a.date) - Date.parse(b.date));
  return (
    <ol className="relative" data-testid="deadlines">
      {items.map((it, i) => (
        <li key={i} className="relative flex gap-4 pb-5 last:pb-0">
          {i < items.length - 1 && <span aria-hidden="true" className="absolute left-[9px] top-6 bottom-0 w-0.5 bg-rule" />}
          <span aria-hidden="true" className={`relative z-10 mt-1 h-5 w-5 shrink-0 rounded-full ${it.tone === "done" ? "bg-stamp" : it.tone === "wait" ? "border-[3px] border-pen bg-sheet" : "border-2 border-dashed border-ink-soft bg-sheet"}`} />
          <div className="min-w-0">
            <p className="display-md text-xl">{it.when}</p>
            <p className="text-lg">{it.text}</p>
            {it.verified !== null && (
              <p className="mt-0.5 flex flex-wrap items-center gap-x-3 text-sm text-ink-soft">
                <span>{it.verified ? L("नियम का स्रोत जाँचा गया", "Rule source checked") : L("नियम की जाँच बाकी है; अपने राज्य का नियम देखें", "Rule not yet verified; check your state's rule")}</span>
                {it.url && <a href={it.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 font-semibold text-pen underline underline-offset-2">{L("स्रोत", "Source")}<ExternalLink size={13} aria-hidden="true" /></a>}
              </p>
            )}
          </div>
        </li>
      ))}
    </ol>
  );
}

export function Stamp({ refId, date, land = false }: { refId: string; date?: string; land?: boolean }) {
  const { L, lang } = useLang();
  return (
    <div className={`stamp ${land ? "stamp-land" : ""}`} data-testid="stamp">
      <span className="display-md text-base">{L("शिकायत दर्ज", "Complaint registered")}</span>
      <span className="refnum text-[1.2rem] sm:text-[1.6rem]" data-testid="reference-id">{refId}</span>
      <span className="text-sm">{date ? new Date(date).toLocaleDateString(lang === "hi" ? "hi-IN" : "en-IN", { day: "numeric", month: "short", year: "numeric" }) : ""}{L(", सिम्युलेटेड", ", simulated")}</span>
    </div>
  );
}
