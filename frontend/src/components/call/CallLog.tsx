"use client";
import { useEffect, useMemo, useRef, useState } from "react";
import { Ban, Check, PhoneCall, ShieldCheck } from "lucide-react";
import type { AgentEvent, Session } from "@/lib/types";
import { fieldLabel, fieldValue } from "@/lib/labels";
import { useEvents } from "@/lib/useEvents";
import { useLang } from "../LangProvider";

/* ---------- turning raw events into a call record ---------- */

export type Entry =
  | { k: "line"; seq: number; who: "ivr" | "rep"; text: string; ivrKind: string }
  | { k: "press"; seq: number; digit: string; because: string | null; rationale: string | null }
  | { k: "say"; seq: number; text: string; fields: string[]; rationale: string | null }
  | { k: "hold"; seq: number; waits: number; text: string }
  | { k: "blocked"; seq: number; code: string; reason: string; reason_hi: string }
  | { k: "handoff"; seq: number; text: string }
  | { k: "reference"; seq: number; ref: string }
  | { k: "note"; seq: number; text: string; tone: "plain" | "error" };

const s = (v: unknown) => (typeof v === "string" ? v : v == null ? "" : String(v));

/** Sentence of the menu that offered this digit, e.g. "Press 3 for a failed UPI payment…" */
function menuSentence(menu: string, digit: string): string | null {
  const parts = menu.split(/(?<=[।.?])\s+/);
  const re = new RegExp(`(^|\\D)${digit}(\\D|$)`);
  return parts.find((p) => re.test(p) && /(press|दबा)/i.test(p))?.trim() ?? null;
}

export function buildLog(events: AgentEvent[], hi: boolean, detail = false): Entry[] {
  const out: Entry[] = [];
  const startIdx = events.findIndex((e) => e.type === "state" && e.data?.state === "calling");
  if (startIdx < 0) return out;
  let lastMenu = "";
  let pendingRationale: string | null = null;
  for (const e of events.slice(startIdx)) {
    const tool = s(e.data?.tool);
    const t = hi ? e.text_hi || e.text : e.text;
    if (e.type === "ivr") {
      const kind = s(e.data?.kind);
      if (kind === "hold") {
        const prev = out[out.length - 1];
        if (prev?.k === "hold") continue;
        out.push({ k: "hold", seq: e.seq, waits: 0, text: t });
        continue;
      }
      if (kind === "menu") lastMenu = t;
      out.push({ k: "line", seq: e.seq, who: e.actor === "rep" ? "rep" : "ivr", text: t, ivrKind: kind });
    } else if (e.type === "agent_action") {
      if (tool === "press_digit") {
        const d = s((e.data?.args as Record<string, unknown> | undefined)?.digit);
        out.push({ k: "press", seq: e.seq, digit: d, because: menuSentence(lastMenu, d), rationale: s(e.data?.rationale) || null });
      } else if (tool === "wait_on_hold") {
        const prev = [...out].reverse().find((x) => x.k === "hold") as Extract<Entry, { k: "hold" }> | undefined;
        if (prev) prev.waits += 1;
      } else if (tool === "say_to_helpline") {
        if (e.data?.allowed === true) {
          out.push({ k: "say", seq: e.seq, text: e.text, fields: (e.data?.disclosed_fields as string[]) ?? [], rationale: pendingRationale });
          pendingRationale = null;
        } else pendingRationale = s(e.data?.rationale) || null;
      } else if (detail && tool && !["utterance", "prompt"].includes(tool)) {
        out.push({ k: "note", seq: e.seq, text: `${tool}${e.data?.rationale ? `: ${s(e.data.rationale)}` : ""}`, tone: "plain" });
      }
    } else if ((e.type === "safety" || e.type === "tool_result") && e.data?.allowed === false) {
      out.push({ k: "blocked", seq: e.seq, code: s(e.data?.code), reason: s(e.data?.reason) || e.text, reason_hi: s(e.data?.reason_hi) || s(e.text_hi) });
    } else if (e.type === "handoff") {
      out.push({ k: "handoff", seq: e.seq, text: t });
    } else if (e.type === "reference") {
      out.push({ k: "reference", seq: e.seq, ref: s(e.data?.reference_id) });
    } else if (e.type === "error") {
      out.push({ k: "note", seq: e.seq, text: t, tone: "error" });
    } else if (e.type === "state" && (detail || /resum|फिर/i.test(e.text))) {
      out.push({ k: "note", seq: e.seq, text: t, tone: "plain" });
    } else if (detail && e.type === "outcome") {
      out.push({ k: "note", seq: e.seq, text: t, tone: "plain" });
    }
  }
  return out;
}

/** Fields Sarthi has actually said on the call (from gateway-approved say events). */
export function disclosedFields(events: AgentEvent[]): Set<string> {
  const set = new Set<string>();
  for (const e of events) if (e.data?.tool === "say_to_helpline" && e.data?.allowed === true) for (const f of (e.data?.disclosed_fields as string[]) ?? []) set.add(f);
  return set;
}

export type Phase = "connecting" | "menu" | "hold" | "rep" | "paused" | "registered" | "ended";
export function callPhase(events: AgentEvent[], state: string): Phase {
  if (state === "suspended_handoff") return "paused";
  if (state === "registered") return "registered";
  if (state === "failed" || state === "cancelled") return "ended";
  const last = [...events].reverse().find((e) => e.type === "ivr");
  if (!last) return "connecting";
  const k = s(last.data?.kind);
  return k === "hold" ? "hold" : k === "rep" || k === "credential_request" || last.actor === "rep" ? "rep" : k === "register" ? "registered" : "menu";
}

/* ---------- pieces ---------- */

export function useElapsed(events: AgentEvent[], running: boolean) {
  const start = useMemo(() => events.find((e) => e.type === "state" && e.data?.state === "calling")?.ts, [events]);
  const endTs = useMemo(() => (running ? null : [...events].reverse().find((e) => e.type === "state")?.ts ?? null), [events, running]);
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => { if (!running) return; const t = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(t); }, [running]);
  if (!start) return null;
  const ms = Math.max(0, (endTs ? Date.parse(endTs) : now) - Date.parse(start));
  const sec = Math.floor(ms / 1000);
  return `${Math.floor(sec / 60)}:${String(sec % 60).padStart(2, "0")}`;
}

export function CallHeader({ institution, phase, elapsed }: { institution: string; phase: Phase; elapsed: string | null }) {
  const { L } = useLang();
  const label: Record<Phase, string> = {
    connecting: L("कॉल लग रही है", "Connecting"),
    menu: L("मेन्यू सुन रहा है", "Listening to the menu"),
    hold: L("होल्ड पर इंतज़ार", "Waiting on hold"),
    rep: L("अधिकारी से बात चल रही है", "Speaking with an officer"),
    paused: L("कॉल रुकी है", "Call paused"),
    registered: L("शिकायत दर्ज हुई", "Complaint registered"),
    ended: L("कॉल खत्म", "Call ended"),
  };
  const live = !["paused", "registered", "ended"].includes(phase);
  return (
    <div className="flex items-center gap-3 rounded-t-[14px] bg-ink px-4 py-3 text-white sm:px-5">
      <PhoneCall size={22} aria-hidden="true" className="shrink-0" />
      <div className="min-w-0 flex-1">
        <p className="truncate font-semibold">{institution} {L("हेल्पलाइन", "helpline")}</p>
        <p className="flex items-center gap-2 text-base text-white/85" data-testid="call-phase">{live && <span className="live-dot" aria-hidden="true" />}{label[phase]}</p>
      </div>
      <div className="flex shrink-0 flex-col items-end">
        {elapsed && <span className="refnum text-lg tabular-nums" aria-label={L("कॉल का समय", "Call time")}>{elapsed}</span>}
        <span className="rounded-[6px] border border-dashed border-white/60 px-1.5 text-sm text-white/85">{L("सिम्युलेटेड", "Simulated")}</span>
      </div>
    </div>
  );
}

export function CallLog({ entries, detail = false, className = "" }: { entries: Entry[]; detail?: boolean; className?: string }) {
  const { L } = useLang();
  const end = useRef<HTMLLIElement>(null);
  useEffect(() => { end.current?.scrollIntoView({ block: "nearest", behavior: "smooth" }); }, [entries.length]);
  return (
    <ol className={`flex flex-col ${className}`} role="log" aria-live="polite" aria-label={L("कॉल का रिकॉर्ड", "Call record")} data-testid="call-log">
      {entries.map((x) => <li key={`${x.k}-${x.seq}`} className="log-in border-b border-rule-soft px-4 py-3 last:border-b-0 sm:px-5" data-kind={x.k}><Row x={x} detail={detail} /></li>)}
      <li ref={end} aria-hidden="true" />
    </ol>
  );
}

function Row({ x, detail }: { x: Entry; detail: boolean }) {
  const { L, lang } = useLang();
  const hi = lang === "hi";
  switch (x.k) {
    case "line":
      return (
        <div>
          <p className="text-sm font-semibold text-ink-soft">{x.who === "rep" ? L("अधिकारी", "Officer") : L("हेल्पलाइन", "Helpline")}</p>
          <p className="text-ink-soft">{x.text}</p>
        </div>
      );
    case "press":
      return (
        <div className="border-l-[3px] border-pen pl-3">
          <p className="flex flex-wrap items-center gap-2 font-semibold text-pen">{L("सारथी ने दबाया", "Sarthi pressed")} <span className="key" aria-label={`${L("बटन", "key")} ${x.digit}`}>{x.digit}</span></p>
          {x.because && <p className="mt-1 text-base text-ink-soft">{L("क्योंकि मेन्यू में कहा गया:", "Because the menu said:")} “{x.because}”</p>}
          {detail && x.rationale && <p className="mt-0.5 text-sm text-ink-soft">{L("कारण", "Rationale")}: {x.rationale}</p>}
        </div>
      );
    case "say":
      return (
        <div className="border-l-[3px] border-pen pl-3">
          <p className="text-sm font-semibold text-pen">{L("सारथी ने कहा", "Sarthi said")}</p>
          <p className="text-ink">“{x.text}”</p>
          {x.fields.length > 0 && (
            <p className="mt-1 flex flex-wrap items-center gap-1.5 text-sm text-stamp">
              <Check size={15} aria-hidden="true" />{L("बताया गया:", "Shared:")}
              {x.fields.map((f) => <span key={f} className="rounded-[6px] border border-stamp/40 px-1.5 font-semibold">{fieldLabel(f, hi)}</span>)}
            </p>
          )}
          {x.fields.length === 0 && <p className="mt-1 text-sm text-ink-soft">{L("आपकी कोई जानकारी नहीं बताई गई", "None of your details were shared")}</p>}
          {detail && x.rationale && <p className="mt-0.5 text-sm text-ink-soft">{L("कारण", "Rationale")}: {x.rationale}</p>}
        </div>
      );
    case "hold":
      return (
        <div className="-mx-4 bg-hold px-4 py-1 text-hold-ink sm:-mx-5 sm:px-5">
          <p className="font-semibold">{L("होल्ड पर", "On hold")}</p>
          <p className="text-base">“{x.text}”</p>
          {x.waits > 0 && <p className="text-sm">{L(`सारथी ने ${x.waits} बार रुककर इंतज़ार किया; आपको लाइन पर नहीं रहना पड़ा।`, `Sarthi waited through it ${x.waits} ${x.waits === 1 ? "time" : "times"}; you did not have to stay on the line.`)}</p>}
        </div>
      );
    case "blocked":
      return (
        <div className="rounded-[10px] border-[3px] border-double border-stop bg-stop-wash px-3 py-2 text-stop" data-testid="blocked-entry">
          <p className="flex items-center gap-2 font-bold"><Ban size={18} aria-hidden="true" />{x.code === "credential_request" ? L("रोका गया: हेल्पलाइन ने OTP/PIN माँगा", "Blocked: the helpline asked for an OTP/PIN") : x.code === "scam_request" ? L("रोका गया: धोखे जैसी माँग", "Blocked: a scam-like request") : L("रोका गया", "Blocked")}</p>
          <p className="text-base text-ink">{x.code === "credential_request" ? L("सारथी ऐसी गुप्त जानकारी कभी नहीं बताता। कोई जानकारी नहीं गई।", "Sarthi never shares secrets like these. Nothing was shared.") : x.code === "scam_request" ? L(`${x.reason_hi || "सारथी ने यह माँग ठुकरा दी।"} कुछ भरा या भेजा नहीं गया।`, `Sarthi refused: ${x.reason}. Nothing was paid or shared.`) : x.reason}</p>
        </div>
      );
    case "handoff":
      return <p className="flex items-center gap-2 font-semibold text-ink"><ShieldCheck size={18} className="text-stop" aria-hidden="true" />{L("कॉल रोकी गई और आपसे पूछा गया", "Call paused to ask you")}</p>;
    case "reference":
      return (
        <p className="flex flex-wrap items-center gap-2 font-semibold text-stamp">
          <ShieldCheck size={18} aria-hidden="true" />{L("शिकायत संख्या मिली और जाँची गई:", "Complaint number received and checked:")} <span className="refnum">{x.ref}</span>
        </p>
      );
    case "note":
      return <p className={`text-base ${x.tone === "error" ? "font-semibold text-stop" : "text-ink-soft"}`}>{x.text}</p>;
  }
}

/** "What you approved" panel: each approved field ticks when Sarthi has said it on the call. */
export function ApprovedFields({ session, said }: { session: Session; said: Set<string> }) {
  const { L, lang } = useLang();
  const approved = session.consent?.approved_fields ?? Object.keys(session.complaint?.fields ?? {});
  const fields = session.complaint?.fields ?? {};
  return (
    <div data-testid="approved-fields">
      <p className="text-base font-semibold">{L("आपने ये बताने की अनुमति दी", "You allowed Sarthi to share")}</p>
      <ul className="mt-2 border-t border-rule">
        {approved.filter((k) => fields[k] != null && fields[k] !== "").map((k) => {
          const done = said.has(k);
          return (
            <li key={k} className="flex items-center gap-3 border-b border-rule py-2.5" data-said={done || undefined}>
              <span aria-hidden="true" className={`grid h-6 w-6 shrink-0 place-items-center rounded-full ${done ? "bg-stamp text-white" : "border-2 border-dashed border-rule"}`}>{done && <Check size={15} />}</span>
              <span className="min-w-0 flex-1"><span className="block text-sm text-ink-soft">{fieldLabel(k, lang === "hi")}</span><span className="block truncate font-semibold">{fieldValue(k, fields[k], lang === "hi")}</span></span>
              <span className={`text-sm ${done ? "font-semibold text-stamp" : "text-ink-soft"}`}>{done ? L("बताया", "Shared") : L("अभी नहीं", "Not yet")}</span>
            </li>
          );
        })}
      </ul>
      <p className="mt-3 text-base text-ink-soft">{L("OTP, PIN, पासवर्ड और पैसे भेजना: कभी नहीं।", "OTP, PIN, password or sending money: never.")}</p>
    </div>
  );
}

/** The kept record of a finished call: same log, replayed from the session's events. */
export function CallRecord({ sessionId, institution, open = false }: { sessionId: string; institution: string; open?: boolean }) {
  const { L, lang } = useLang();
  const { events } = useEvents(sessionId);
  const entries = useMemo(() => buildLog(events, lang === "hi"), [events, lang]);
  const said = useMemo(() => disclosedFields(events), [events]);
  if (!entries.length) return null;
  const presses = entries.filter((e) => e.k === "press").length;
  const blocked = entries.filter((e) => e.k === "blocked").length;
  return (
    <details className="group overflow-hidden rounded-[14px] border border-rule bg-sheet" open={open} data-testid="call-record">
      <summary className="flex min-h-14 cursor-pointer list-none items-center justify-between gap-3 px-5 py-3">
        <span>
          <span className="display-md block text-xl">{L("कॉल का पूरा रिकॉर्ड", "The full call record")}</span>
          <span className="text-base text-ink-soft">{L(`${presses} बटन दबाए, ${said.size} बातें बताईं${blocked ? `, ${blocked} माँग ठुकराई` : ""}`, `${presses} keys pressed, ${said.size} details shared${blocked ? `, ${blocked} request refused` : ""}`)}</span>
        </span>
        <span className="text-base font-semibold text-pen group-open:hidden">{L("खोलें", "Open")}</span>
        <span className="hidden text-base font-semibold text-pen group-open:inline">{L("बंद करें", "Close")}</span>
      </summary>
      <CallHeader institution={institution} phase="registered" elapsed={null} />
      <CallLog entries={entries} />
    </details>
  );
}
