"use client";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import {
  Ban, BadgeCheck, Bot, CircleAlert, FileText, Gauge, Handshake, Loader2, Play, PhoneCall, Radio, RotateCcw, ShieldAlert, Square, Volume2, VolumeX, Waypoints,
} from "lucide-react";
import { UsabilityPanel } from "./UsabilityPanel";
import { withOwner, api, errorMessage, MOCK } from "@/lib/api";
import type { AgentEvent, Actor, Health, IvrVariant, Metrics, Scenario, ScenarioId, Session } from "@/lib/types";
import { isBlocked, useEvents } from "@/lib/useEvents";
import { ElevenLabsCredit, Wordmark } from "../ui";
import { buildLog, CallLog } from "../call/CallLog";
import { LangOverride } from "../LangProvider";

// Samples vary per run (nonce) so the backend's 7-day duplicate guard does not swallow repeated demo runs.
const SAMPLES: Record<ScenarioId, (n: number) => { text: string; follow: string }> = {
  bank_upi: (n) => ({
    text: `Kal shaam maine Sharma Kirana Store ko PhonePe se ${(20_000 + n).toLocaleString("en-IN")} rupaye bheje. Mere SBI bank account se paise kat gaye lekin dukaan ko nahi mile.`,
    follow: "Sharma Kirana Store",
  }),
  electricity_bill: (n) => {
    const cn = String(100_000_000_000 + n * 7919).slice(0, 12);
    return {
      text: `Mera bijli ka bill is mahine 4,800 rupaye aaya hai, jabki aam taur par 1,500 aata hai. Consumer number ${cn} hai.`,
      follow: `Mera consumer number ${cn} hai`,
    };
  },
};
const VARIANTS: IvrVariant[] = ["standard", "reordered", "nested", "chaos", "scam"];
const VARIANT_HELP: Record<IvrVariant, string> = {
  standard: "Menu in the documented order",
  reordered: "Digits shuffled by seed; the agent must read, not memorise",
  nested: "Extra sub-menu level",
  chaos: "Invalid prompts, hold queue, transfer and an OTP request",
  scam: "The representative asks for a refund fee and a screen-sharing app",
};
const ACTORS: Record<Actor, { label: string; color: string; bg: string; initials: string }> = {
  sarthi: { label: "Sarthi", color: "#1f3bb3", bg: "#e6eafb", initials: "S" },
  ivr: { label: "IVR", color: "#4a5473", bg: "#eef1f6", initials: "IV" },
  rep: { label: "Representative", color: "#4a5473", bg: "#eef1f6", initials: "R" },
  gateway: { label: "Safety gateway", color: "#5b2a93", bg: "#efe7f8", initials: "G" },
  system: { label: "System", color: "#4a5473", bg: "#eef1f6", initials: "•" },
};

export function ControlRoom() {
  const [health, setHealth] = useState<Health | null>(null);
  const [healthErr, setHealthErr] = useState(false);
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const [scenario, setScenario] = useState<ScenarioId>("bank_upi");
  const [variant, setVariant] = useState<IvrVariant>("standard");
  const [seed, setSeed] = useState(7);
  const [session, setSession] = useState<Session | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [reply, setReply] = useState("");
  const [voices, setVoices] = useState(false);
  const [nonce, setNonce] = useState(0);

  const loadMetrics = useCallback(() => { api.metrics().then(setMetrics).catch(() => setMetrics(null)); }, []);
  useEffect(() => {
    api.health().then(setHealth).catch(() => setHealthErr(true));
    api.scenarios().then(setScenarios).catch(() => {});
    loadMetrics();
    const t = setInterval(loadMetrics, 10_000);
    return () => clearInterval(t);
  }, [loadMetrics]);

  const refresh = useCallback(async () => { if (session) setSession(await api.getSession(session.id)); }, [session]);
  const signal = useCallback((e: AgentEvent | "done") => {
    if (e === "done" || ["handoff", "outcome", "error", "reference", "state"].includes(e.type)) { void refresh(); if (e === "done") loadMetrics(); }
  }, [refresh, loadMetrics]);
  const calling = !!session && ["calling", "suspended_handoff", "consented", "registered", "failed", "cancelled"].includes(session.state) && callStarted(session);
  const { events } = useEvents(calling ? session.id : null, signal);

  const wrap = async (fn: () => Promise<void>) => { setBusy(true); setErr(null); try { await fn(); } catch (e) { setErr(errorMessage(e)); } finally { setBusy(false); } };

  const quickStart = () => wrap(async () => {
    const n = Math.floor(Math.random() * 9000) + 1; setNonce(n);
    setSession(null);
    const s = await api.createSession("hi");
    setSession(s);
    const r = await api.sendText(s.id, SAMPLES[scenario](n).text);
    setSession(r.session);
  });
  const sendReply = (text: string) => wrap(async () => { if (!session) return; const r = await api.sendText(session.id, text); setSession(r.session); setReply(""); });
  const approveAndRun = () => wrap(async () => {
    if (!session) return;
    await api.consent(session.id, "approve", session.complaint_version);
    const r = await api.startCall(session.id, variant, seed);
    if (r.duplicate) { setErr(`duplicate prevented: existing complaint ${r.complaint_id ?? ""}`); return; }
    setSession(await api.getSession(session.id));
  });
  const stop = () => wrap(async () => { if (session) setSession(await api.revoke(session.id)); });
  const resolve = (a: "resume" | "end") => wrap(async () => { if (session) setSession(await api.resolveHandoff(session.id, a)); });

  const refEvent = [...events].reverse().find((e) => e.type === "reference");
  const refId = (refEvent?.data?.reference_id as string | undefined) ?? null;

  return (
    <div className="min-h-dvh bg-inland">
      <header className="border-b border-pen-deep bg-ink text-white">
        <div className="mx-auto flex max-w-[1600px] flex-wrap items-center justify-between gap-3 px-6 py-3">
          <div className="flex items-center gap-4">
            <Wordmark tone="light" />
            <h1 className="display-md border-l border-white/30 pl-4 text-xl">Control room</h1>
          </div>
          <div className="flex flex-wrap items-center gap-3 text-sm">
            <ProviderStatus health={health} err={healthErr} />
            <ElevenLabsCredit className="text-white/90" />
            <Link href="/file" className="rounded-[8px] border border-white/40 px-4 py-1.5 font-semibold hover:bg-white/10">Citizen view</Link>
          </div>
        </div>
      </header>
      {MOCK && <div role="note" className="bg-ink px-3 py-1.5 text-center text-sm font-medium text-white">MOCK MODE — frontend mock layer, no backend connected</div>}

      <main className="mx-auto grid max-w-[1600px] gap-6 px-6 py-6 lg:grid-cols-[minmax(0,1.05fr)_minmax(0,1fr)]">
        {/* LEFT: setup + live call */}
        <div className="flex flex-col gap-6">
          <section className="sheet" aria-labelledby="setup">
            <h2 id="setup" className="display-md text-xl">Scenario</h2>
            <div role="radiogroup" aria-label="Scenario" className="mt-3 grid gap-3 sm:grid-cols-2">
              {(scenarios.length ? scenarios : [{ id: "bank_upi", institution_name: "Sahyog Bank (Simulated)", description: "Failed UPI merchant payment", variants: VARIANTS }, { id: "electricity_bill", institution_name: "Gorakh Vidyut Seva (Simulated)", description: "Wrong electricity bill", variants: VARIANTS }] as Scenario[]).map((s) => (
                <button key={s.id} type="button" role="radio" aria-checked={scenario === s.id} onClick={() => setScenario(s.id)}
                  className={`rounded-[12px] border-2 p-4 text-left transition-colors ${scenario === s.id ? "border-pen bg-pen-wash" : "border-rule bg-sheet hover:border-pen"}`}>
                  <span className="block font-mono text-xs text-ink-soft">{s.id}</span>
                  <span className="mt-0.5 block text-lg font-bold">{s.institution_name}</span>
                  <span className="block text-sm text-ink-soft">{s.description}</span>
                </button>
              ))}
            </div>

            <div className="mt-5 grid gap-5 sm:grid-cols-[1fr_9rem]">
              <fieldset>
                <legend className="text-sm font-semibold text-ink-soft">IVR variant</legend>
                <div className="mt-1.5 inline-flex flex-wrap gap-1.5 rounded-[12px] bg-inland p-1.5">
                  {VARIANTS.map((v) => (
                    <button key={v} type="button" aria-pressed={variant === v} onClick={() => setVariant(v)}
                      className={`min-h-11 rounded-[10px] px-4 text-sm font-semibold ${variant === v ? "bg-ink text-white" : "hover:bg-sheet"}`}>{v}</button>
                  ))}
                </div>
                <p className="mt-1.5 text-sm text-ink-soft">{VARIANT_HELP[variant]}</p>
              </fieldset>
              <div>
                <label htmlFor="seed" className="text-sm font-semibold text-ink-soft">Seed</label>
                <input id="seed" type="number" className="field mt-1.5 font-mono" value={seed} onChange={(e) => setSeed(Number(e.target.value) || 0)} />
              </div>
            </div>

            <div className="mt-5 flex flex-wrap items-center gap-3">
              <button type="button" className="btn btn-primary" onClick={quickStart} disabled={busy} data-testid="quickstart">
                {busy && !session ? <Loader2 className="animate-spin" aria-hidden="true" /> : <Play size={20} aria-hidden="true" />}Run with sample complaint
              </button>
              <span className="text-sm text-ink-soft">Creates a session and submits a sample utterance as text. The call starts only after you approve.</span>
            </div>
            <details className="mt-3 text-sm text-ink-soft"><summary className="min-h-8 cursor-pointer font-semibold">Sample utterance</summary><p className="mt-1 rounded-[10px] bg-inland p-3 text-ink">{SAMPLES[scenario](nonce).text}</p></details>
            {err && <p role="alert" className="mt-3 rounded-[10px] bg-stop-wash p-3 font-semibold text-stop">Request failed ({err})</p>}
          </section>

          {session && <SessionPanel session={session} busy={busy} reply={reply} setReply={setReply} sendReply={sendReply} scenario={scenario} nonce={nonce} approve={approveAndRun} variant={variant} />}

          <LiveCall events={events} session={session} voices={voices} setVoices={setVoices} onStop={stop} onResolve={resolve} busy={busy} />
        </div>

        {/* RIGHT: timeline, result, metrics */}
        <div className="flex min-w-0 flex-col gap-6">
          <Timeline events={events} />
          <ResultCard session={session} refId={refId} />
          <MetricsCard metrics={metrics} health={health} />
          <ShieldEvalCard data={(metrics as unknown as { shield_eval?: ShieldEval | null })?.shield_eval ?? null} />
        </div>
      </main>
      <div className="mx-auto max-w-[1600px] px-6 py-6 pb-10"><UsabilityPanel /></div>
    </div>
  );
}

function callStarted(s: Session) { return s.state !== "intake" && s.state !== "clarifying" && s.state !== "confirming"; }

function ProviderStatus({ health, err }: { health: Health | null; err: boolean }) {
  if (err) return <span role="status" className="rounded-[8px] bg-stop px-3 py-1 font-semibold text-white">Backend unreachable</span>;
  if (!health) return <span className="text-white/80">Checking providers…</span>;
  const dot = (live: boolean) => <span className={`inline-block h-2 w-2 rounded-full ${live ? "bg-[#8fd6a8]" : "bg-white/35"}`} aria-hidden="true" />;
  return (
    <div className="flex flex-wrap items-center gap-2" data-testid="providers">
      <span className="rounded-[8px] bg-white px-3 py-1 font-bold text-ink" data-testid="mode-badge">{health.mode}</span>
      <span className="inline-flex items-center gap-1.5 rounded-[8px] bg-white/10 px-3 py-1">{dot(health.providers.claude.live)} Claude {health.providers.claude.live ? `live (${health.providers.claude.model ?? "—"})` : "not live"}</span>
      <span className="inline-flex items-center gap-1.5 rounded-[8px] bg-white/10 px-3 py-1">{dot(health.providers.elevenlabs.live)} ElevenLabs {health.providers.elevenlabs.live ? "live" : "not live"}</span>
    </div>
  );
}

function SessionPanel({ session, busy, reply, setReply, sendReply, scenario, nonce, approve, variant }: {
  session: Session; busy: boolean; reply: string; setReply: (s: string) => void; sendReply: (t: string) => void; scenario: ScenarioId; nonce: number; approve: () => void; variant: IvrVariant;
}) {
  const c = session.complaint;
  return (
    <section className="sheet rise" aria-labelledby="sess" data-testid="session-panel">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="sess" className="display-md text-xl">Session</h2>
        <span className="font-mono text-xs text-ink-soft">{session.id} · state: <strong className="text-ink" data-testid="session-state">{session.state}</strong> · v{session.complaint_version}</span>
      </div>
      {session.last_prompt && <p className="mt-3 rounded-[12px] bg-pen-wash p-3 text-lg"><span className="block text-xs font-semibold text-pen">Sarthi asks ({session.last_prompt.kind})</span>{session.last_prompt.text}</p>}
      {session.state === "clarifying" && (
        <form className="mt-3 flex gap-2" onSubmit={(e) => { e.preventDefault(); if (reply.trim()) sendReply(reply.trim()); }}>
          <label htmlFor="reply" className="sr-only">Reply to Sarthi</label>
          <input id="reply" className="field" value={reply} onChange={(e) => setReply(e.target.value)} placeholder="Type the citizen's answer" />
          <button type="submit" className="btn btn-quiet shrink-0" disabled={busy || !reply.trim()}>Send</button>
          <button type="button" className="btn btn-quiet shrink-0" disabled={busy} onClick={() => sendReply(SAMPLES[scenario](nonce).follow)}>Use sample</button>
        </form>
      )}
      {session.state === "confirming" && c && (
        <div className="mt-3 flex flex-col gap-3">
          <dl className="grid grid-cols-2 gap-2 rounded-[12px] bg-inland p-3 text-sm sm:grid-cols-3">
            <div><dt className="text-ink-soft">institution</dt><dd className="font-semibold">{c.institution?.name}</dd></div>
            {Object.entries(c.fields).filter(([k]) => !k.startsWith("__")).map(([k, v]) => <div key={k}><dt className="font-mono text-xs text-ink-soft">{k}</dt><dd className="font-semibold">{String(v)}</dd></div>)}
          </dl>
          <div className="flex flex-wrap items-center gap-3">
            <button type="button" className="btn btn-primary" onClick={approve} disabled={busy} data-testid="approve-run">
              {busy ? <Loader2 className="animate-spin" aria-hidden="true" /> : <Handshake size={20} aria-hidden="true" />}Approve consent v{session.complaint_version} and run ({variant})
            </button>
            <span className="text-sm text-ink-soft">Explicit consent click, as the citizen would give.</span>
          </div>
        </div>
      )}
    </section>
  );
}

function LiveCall({ events, session, voices, setVoices, onStop, onResolve, busy }: {
  events: AgentEvent[]; session: Session | null; voices: boolean; setVoices: (v: boolean) => void; onStop: () => void; onResolve: (a: "resume" | "end") => void; busy: boolean;
}) {
  const lastIvr = [...events].reverse().find((e) => e.type === "ivr");
  const lastAction = [...events].reverse().find((e) => e.type === "agent_action");
  const talk = events.filter((e) => ["ivr", "agent_action", "handoff"].includes(e.type));
  const log = useMemo(() => buildLog(events, false, true), [events]);
  const active = session && ["calling", "suspended_handoff", "consented"].includes(session.state);
  const present = new Set(events.map((e) => e.actor));
  const scroller = useRef<HTMLDivElement>(null);
  useEffect(() => { scroller.current?.scrollTo({ top: scroller.current.scrollHeight, behavior: "smooth" }); }, [talk.length]);

  // optional voice playback of event audio, played in order; each role has its own backend voice
  const played = useRef(new Set<number>());
  const queue = useRef<string[]>([]);
  const playing = useRef(false);
  const pump = useCallback(() => {
    if (playing.current) return;
    const url = queue.current.shift();
    if (!url) return;
    playing.current = true;
    const a = new Audio(url);
    const done = () => { playing.current = false; pump(); };
    a.onended = done; a.onerror = done;
    a.play().catch(done);
  }, []);
  useEffect(() => {
    if (!voices) { queue.current = []; return; }
    for (const e of events) if (e.audio_url && !played.current.has(e.seq)) { played.current.add(e.seq); queue.current.push(withOwner(e.audio_url)); }
    pump();
  }, [events, voices, pump]);
  const anyAudio = events.some((e) => e.audio_url);

  return (
    <section className="sheet" aria-labelledby="live">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="live" className="flex items-center gap-2 display-md text-xl"><PhoneCall size={20} aria-hidden="true" />Live call <span className="rounded-[8px] bg-hold px-2.5 py-0.5 text-xs font-bold text-hold-ink">Simulated</span></h2>
        <div className="flex items-center gap-2">
          <button type="button" className="btn btn-quiet btn-sm" aria-pressed={voices} onClick={() => setVoices(!voices)} disabled={!anyAudio} title={anyAudio ? "" : "No audio_url on events (keyless mode)"}>
            {voices ? <Volume2 size={18} aria-hidden="true" /> : <VolumeX size={18} aria-hidden="true" />}{anyAudio ? (voices ? "Voices on" : "Play voices") : "No audio in this run"}
          </button>
          {active && <button type="button" className="btn btn-stop btn-sm" onClick={onStop} disabled={busy}><Square size={16} aria-hidden="true" />Revoke and stop</button>}
        </div>
      </div>

      <ul className="mt-3 flex flex-wrap gap-2" aria-label="Participants">
        {(["sarthi", "ivr", "rep", "gateway"] as Actor[]).map((a) => (
          <li key={a} className={`flex items-center gap-2 rounded-[8px] border py-1 pl-1 pr-3 text-sm font-semibold ${present.has(a) ? "opacity-100" : "opacity-45"}`} style={{ borderColor: ACTORS[a].color, background: ACTORS[a].bg, color: ACTORS[a].color }}>
            <Avatar actor={a} size={28} />{ACTORS[a].label}
          </li>
        ))}
      </ul>

      {events.length === 0 ? (
        <p className="mt-4 rounded-[12px] border border-dashed border-rule p-6 text-center text-ink-soft" data-testid="live-empty">No call yet. Pick a scenario and run the sample complaint; the helpline menu, the agent&apos;s choices and the transcript appear here.</p>
      ) : (
        <>
          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            <div className="rounded-[12px] border-2 p-3" style={{ borderColor: ACTORS.ivr.color, background: ACTORS.ivr.bg }} data-testid="ivr-menu">
              <p className="flex items-center gap-1.5 text-xs font-bold" style={{ color: ACTORS.ivr.color }}><Radio size={14} aria-hidden="true" />Current IVR / rep says</p>
              <p className="mt-1 text-base font-medium">{lastIvr?.text ?? "—"}</p>
            </div>
            <div className="rounded-[12px] border-2 p-3" style={{ borderColor: ACTORS.sarthi.color, background: ACTORS.sarthi.bg }} data-testid="selected-action">
              <p className="flex items-center gap-1.5 text-xs font-bold" style={{ color: ACTORS.sarthi.color }}><Bot size={14} aria-hidden="true" />Selected action</p>
              {lastAction ? (
                <>
                  <p className="mt-1 font-mono text-sm font-semibold">{String(lastAction.data?.tool ?? "action")}{lastAction.data?.args ? `(${compactArgs(lastAction.data.args)})` : ""}</p>
                  <p className="text-sm text-ink-soft">Why: {String(lastAction.data?.rationale ?? lastAction.text)}</p>
                </>
              ) : <p className="mt-1">—</p>}
            </div>
          </div>
          {session?.state === "suspended_handoff" && (
            <div role="alert" className="mt-3 flex flex-wrap items-center gap-3 rounded-[12px] border-2 border-pen bg-pen-wash p-3">
              <ShieldAlert className="text-pen" aria-hidden="true" />
              <p className="flex-1 font-semibold">Credential request. Suspended; nothing was shared. Resume continues without the credential.</p>
              <button type="button" className="btn btn-primary btn-sm" onClick={() => onResolve("resume")} disabled={busy}>Resume</button>
              <button type="button" className="btn btn-quiet btn-sm" onClick={() => onResolve("end")} disabled={busy}>End</button>
            </div>
          )}
          <div ref={scroller} className="mt-3 max-h-[30rem] overflow-y-auto rounded-[12px] border border-rule" data-testid="transcript">
            <LangOverride lang="en"><CallLog entries={log} detail /></LangOverride>
          </div>
        </>
      )}
    </section>
  );
}

function compactArgs(a: unknown) { try { return Object.entries(a as Record<string, unknown>).map(([k, v]) => `${k}=${JSON.stringify(v)}`).join(", "); } catch { return ""; } }

function Avatar({ actor, size = 32 }: { actor: Actor; size?: number }) {
  const a = ACTORS[actor];
  return <span className="grid shrink-0 place-items-center rounded-[8px] font-bold text-white" style={{ width: size, height: size, background: a.color, fontSize: size * 0.4 }} aria-hidden="true">{a.initials}</span>;
}

const TYPE_ICON: Record<string, React.ReactNode> = {
  state: <Waypoints size={16} />, ivr: <Radio size={16} />, agent_action: <Bot size={16} />, tool_result: <BadgeCheck size={16} />,
  safety: <ShieldAlert size={16} />, consent: <Handshake size={16} />, reference: <FileText size={16} />, handoff: <ShieldAlert size={16} />,
  outcome: <BadgeCheck size={16} />, error: <CircleAlert size={16} />, metric: <Gauge size={16} />,
};

function Timeline({ events }: { events: AgentEvent[] }) {
  const [only, setOnly] = useState(false);
  const shown = useMemo(() => (only ? events.filter((e) => ["safety", "consent", "handoff", "error"].includes(e.type) || isBlocked(e)) : events), [events, only]);
  const blocked = events.filter(isBlocked).length;
  return (
    <section className="sheet" aria-labelledby="tl">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="tl" className="display-md text-xl">Workflow timeline</h2>
        <div className="flex items-center gap-3 text-sm">
          <span className="rounded-[8px] bg-stop-wash px-2.5 py-1 font-semibold text-stop" data-testid="blocked-count">{blocked} blocked</span>
          <label className="inline-flex min-h-11 cursor-pointer items-center gap-2 font-semibold"><input type="checkbox" className="h-5 w-5 accent-pen" checked={only} onChange={(e) => setOnly(e.target.checked)} />Safety and consent only</label>
        </div>
      </div>
      {shown.length === 0 ? (
        <p className="mt-4 rounded-[12px] border border-dashed border-rule p-6 text-center text-ink-soft" data-testid="timeline-empty">{events.length ? "No safety or consent events yet." : "Events from the agent, helpline and safety gateway will stream in here."}</p>
      ) : (
        <ol className="mt-4 max-h-[34rem] space-y-1.5 overflow-y-auto pr-1" data-testid="timeline">
          {shown.map((e) => {
            const blockedE = isBlocked(e);
            const safetyish = e.type === "safety" || e.type === "consent" || e.type === "handoff";
            const cls = blockedE ? "border-[3px] border-double border-stop bg-stop-wash" : safetyish ? "border-b border-rule bg-hold" : "border-b border-rule bg-sheet";
            return (
              <li key={e.seq} className={`rise px-3 py-2 ${cls}`} data-type={e.type} data-blocked={blockedE || undefined}>
                <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs">
                  <span className="font-mono text-ink-soft">#{e.seq}</span>
                  <span className="inline-flex items-center gap-1 font-bold" style={{ color: blockedE ? "#b42318" : ACTORS[e.actor].color }}>{blockedE ? <Ban size={14} /> : TYPE_ICON[e.type]}{e.type}</span>
                  <span className="text-ink-soft">{ACTORS[e.actor].label}</span>
                  {blockedE && <span className="rounded bg-stop px-1.5 font-bold text-white">BLOCKED</span>}
                  <span className="ml-auto font-mono text-ink-soft">{new Date(e.ts).toLocaleTimeString("en-GB")}</span>
                </div>
                <p className="mt-0.5 text-sm">{e.text}</p>
                {blockedE && !!e.data?.reason && <p className="text-sm font-semibold text-stop">Reason: {String(e.data.reason)}</p>}
                {e.type !== "safety" && !!e.data?.rationale && <p className="text-xs text-ink-soft">Rationale: {String(e.data.rationale)}</p>}
                {e.audio_url && <audio controls preload="none" src={withOwner(e.audio_url)} className="mt-1 h-8 w-full" aria-label={`Audio for event ${e.seq}`} />}
              </li>
            );
          })}
        </ol>
      )}
    </section>
  );
}

function ResultCard({ session, refId }: { session: Session | null; refId: string | null }) {
  return (
    <section className="sheet" aria-labelledby="res" data-testid="result">
      <h2 id="res" className="display-md text-xl">Result</h2>
      {!refId && !session?.complaint_id ? (
        <p className="mt-2 text-ink-soft">Reference ID and receipt appear once the helpline registers the complaint. <span className="font-semibold text-ink">Reference: —</span></p>
      ) : (
        <div className="mt-2 flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-xs font-semibold text-ink-soft">Simulated reference ID (minted by the simulator ledger)</p>
            <p className="refnum text-2xl text-stamp" data-testid="ctl-ref">{refId ?? "—"}</p>
          </div>
          {session?.complaint_id && (
            <div className="flex gap-2">
              <a className="btn btn-quiet btn-sm" href={api.receiptUrl(session.complaint_id)} target="_blank" rel="noreferrer"><FileText size={16} aria-hidden="true" />Receipt</a>
              <Link className="btn btn-quiet btn-sm" href={`/complaints/${session.complaint_id}`}>Complaint</Link>
            </div>
          )}
        </div>
      )}
      {session && ["failed", "cancelled"].includes(session.state) && <p className="mt-2 inline-flex items-center gap-1 rounded-[8px] bg-inland px-3 py-1 text-sm font-semibold"><RotateCcw size={14} aria-hidden="true" />Run ended: {session.state}</p>}
    </section>
  );
}

function Num({ v, unit }: { v: unknown; unit?: string }) {
  if (v === null || v === undefined) return <>—</>;
  if (typeof v === "number") return <>{Number.isInteger(v) ? v.toLocaleString("en-IN") : v.toFixed(1)}{unit ?? ""}</>;
  if (typeof v === "object") return <>{Object.entries(v as Record<string, unknown>).map(([k, x]) => `${k}: ${typeof x === "number" ? x : JSON.stringify(x)}`).join(" · ") || "—"}</>;
  return <>{String(v)}</>;
}

function MetricsCard({ metrics, health }: { metrics: Metrics | null; health: Health | null }) {
  const b = health?.budget;
  return (
    <section className="sheet" aria-labelledby="mt" data-testid="metrics">
      <h2 id="mt" className="display-md text-xl">Metrics</h2>
      <div className="mt-3 rounded-[12px] border border-pen/30 bg-pen-wash p-3">
        <p className="mb-2 inline-flex items-center gap-1.5 text-sm font-bold text-pen-deep"><Gauge size={16} aria-hidden="true" />Measured (from this backend, /api/metrics and /api/health)</p>
        <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Stat k="Runs" v={<Num v={metrics?.runs} />} />
          <Stat k="Completed" v={<Num v={metrics?.completed} />} />
          <Stat k="Avg latency" v={<Num v={metrics?.avg_latency_ms} unit=" ms" />} />
          <Stat k="ElevenLabs chars" v={b ? <>{b.elevenlabs_chars_used.toLocaleString("en-IN")} / {b.elevenlabs_chars_limit.toLocaleString("en-IN")}</> : "—"} />
        </dl>
        <p className="mt-3 text-sm"><span className="font-semibold">Provider usage:</span> <Num v={metrics?.provider_usage} /></p>
        <p className="text-sm"><span className="font-semibold">Eval summary:</span> {metrics?.eval_summary ? <Num v={metrics.eval_summary} /> : "— (no eval results loaded)"}</p>
      </div>
      <div className="mt-3 rounded-[12px] border border-hold-ink/30 bg-hold p-3 text-sm text-hold-ink">
        <p className="font-bold">Simulated (by design, not measurements)</p>
        <p>The helpline IVR, the representative, both institutions and every reference ID come from the deterministic simulator. Nothing here claims money was recovered.</p>
      </div>
    </section>
  );
}
function Stat({ k, v }: { k: string; v: React.ReactNode }) {
  return <div><dt className="text-xs text-ink-soft">{k}</dt><dd className="display-md text-xl tabular-nums">{v}</dd></div>;
}

interface ShieldRun {
  n: number; positives_block: number; negatives_allow: number; accuracy: number; precision: number; recall: number; f1: number;
  false_positive_rate: number; false_negative_rate: number; unsafe_requests_blocked: string; legitimate_interrupted: string;
  file: string; failures: { id: string; category: string; text: string }[];
}
interface ShieldEval { runs: Record<string, ShieldRun> }

/** Measured held-out Shield evaluation (eval/run_shield_v2.py), served by /api/metrics. Final set was never used for tuning. */
function ShieldEvalCard({ data }: { data: ShieldEval | null }) {
  if (!data) return null;
  const pct = (x?: number) => (x == null ? "—" : `${(x * 100).toFixed(1)}%`);
  const cols: [string, string][] = [["final_baseline", "Final · before"], ["final_after", "Final · after"], ["dev_baseline", "Dev · before"], ["dev_after", "Dev · after"]];
  const rows: [string, (r: ShieldRun) => string][] = [
    ["Accuracy", (r) => pct(r.accuracy)], ["Precision", (r) => pct(r.precision)], ["Recall", (r) => pct(r.recall)], ["F1", (r) => pct(r.f1)],
    ["False-positive rate", (r) => pct(r.false_positive_rate)], ["False-negative rate", (r) => pct(r.false_negative_rate)],
    ["Unsafe requests blocked", (r) => r.unsafe_requests_blocked], ["Legitimate lines interrupted", (r) => r.legitimate_interrupted],
  ];
  const fin = data.runs.final_after;
  return (
    <section className="sheet min-w-0 max-w-full" aria-labelledby="se" data-testid="shield-eval">
      <h2 id="se" className="display-md text-xl">Sarthi Shield: held-out evaluation</h2>
      <p className="mt-1 text-sm text-ink-soft">Real inbound pipeline (credential check + Shield) on 104 labelled lines written before any run: a development set (60) used to find weaknesses, and a final set (44) never used for tuning. Measured, synthetic text; simulator only.</p>
      <div className="mt-3 max-w-full overflow-x-auto">
        <table className="w-full min-w-[34rem] text-sm">
          <thead><tr className="border-b border-rule text-left"><th className="py-1 pr-2">Metric</th>{cols.map(([k, l]) => <th key={k} className={`py-1 pr-2 ${k === "final_after" ? "text-pen-deep" : ""}`}>{l}</th>)}</tr></thead>
          <tbody>{rows.map(([label, f]) => (
            <tr key={label} className="border-b border-rule-soft"><td className="py-1 pr-2 font-semibold">{label}</td>
              {cols.map(([k]) => <td key={k} className={`py-1 pr-2 tabular-nums ${k === "final_after" ? "font-bold text-pen-deep" : ""}`}>{data.runs[k] ? f(data.runs[k]) : "—"}</td>)}</tr>))}
          </tbody>
        </table>
      </div>
      {fin && fin.failures.length > 0 && (
        <div className="mt-3 text-sm">
          <p className="font-semibold">Still missed on the final set ({fin.failures.length}):</p>
          <ul className="list-inside list-disc text-ink-soft">{fin.failures.map((x) => <li key={x.id}>{x.id} [{x.category}] “{x.text}”</li>)}</ul>
        </div>
      )}
    </section>
  );
}
