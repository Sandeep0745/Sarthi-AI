"use client";
import { useEffect, useState } from "react";
import { AlertTriangle, Users } from "lucide-react";
import { api } from "@/lib/api";
import { isYes, usabilityMetrics, type UsabilityData, type UsabilityRow, type UsabilitySet } from "@/lib/usability";

/** Judge Control Room: usability evaluation. Synthetic and real datasets are shown separately and never merged;
 *  every number is computed from the rows (lib/usability.ts). */
export function UsabilityPanel() {
  const [data, setData] = useState<UsabilityData | null>(null);
  const [err, setErr] = useState(false);
  useEffect(() => { api.usability().then(setData).catch(() => setErr(true)); }, []);
  if (err) return null;
  if (!data) return <section className="sheet" data-testid="usability"><p className="text-ink-soft">Loading usability data…</p></section>;
  return (
    <section className="sheet min-w-0" aria-labelledby="ux" data-testid="usability">
      <h2 id="ux" className="display-md flex items-center gap-2 text-xl"><Users size={20} aria-hidden="true" />Usability evaluation</h2>
      <DatasetView set={data.synthetic} kind="synthetic" />
      <div className="mt-6 border-t border-rule pt-4" data-testid="usability-real">
        <h3 className="text-lg font-bold">Real participant results</h3>
        {data.real ? <DatasetView set={data.real} kind="real" />
          : <p className="mt-1 text-ink-soft">Pending: 0 real participants recorded. Sessions follow <code>docs/USABILITY_TEST.md</code>; results go in <code>eval/usability/results.csv</code> and appear here without code changes.</p>}
      </div>
    </section>
  );
}

const fmt = (x: number, d = 1) => (Number.isFinite(x) ? (Number.isInteger(x) ? String(x) : x.toFixed(d)) : "—");

function DatasetView({ set, kind }: { set: UsabilitySet; kind: "synthetic" | "real" }) {
  const m = usabilityMetrics(set.rows);
  const rows = set.rows;
  const maxT = Math.max(...rows.map((r) => Number(r.time_s) || 0), 1);
  const maxE = Math.max(...rows.map((r) => Number(r.speech_errors) || 0), 1);
  return (
    <div data-testid={`usability-${kind}`}>
      {kind === "synthetic" && (
        <p role="note" className="mt-3 flex items-start gap-2 rounded-[10px] border-2 border-hold-ink/40 bg-hold p-3 font-bold text-hold-ink" data-testid="synthetic-banner">
          <AlertTriangle size={20} className="mt-0.5 shrink-0" aria-hidden="true" />{set.label}
        </p>
      )}
      <p className="mt-2 text-sm text-ink-soft">Source: <code>{set.source ?? "—"}</code> · {m.participants} {kind === "synthetic" ? "illustrative participants (not real people)" : "participants"} · computed live from the rows</p>

      {/* headline tiles */}
      <dl className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6" data-testid="usability-tiles">
        <Tile k="Completion rate" v={`${fmt(m.completionRate)}%`} sub={`${m.completed} of ${m.participants} completed`} id="completion" />
        <Tile k="Avg successful time" v={`${fmt(m.avgSuccessTime)} s`} sub={`median ${fmt(m.medianSuccessTime)} s`} id="time" />
        <Tile k="Avg taps (all attempts)" v={fmt(m.avgTaps)} id="taps" />
        <Tile k="Avg speech errors" v={fmt(m.avgSpeechErrors)} id="errors" />
        <Tile k="Typing required" v={`${fmt(m.typedWords, 0)} words`} sub={`zero-typing rate ${fmt(m.zeroTypingRate)}%`} id="typing" />
        <Tile k="Independent completion" v={`${fmt(m.independent)}%`} id="independent" />
      </dl>

      <div className="mt-5 grid gap-5 lg:grid-cols-2">
        <Chart title="Completion by participant" note="Filled = completed; hatched = not completed">
          <ul className="flex flex-wrap gap-2" aria-label="Completion by participant">
            {rows.map((r) => { const ok = isYes(r.completed); return (
              <li key={r.participant} title={`${r.participant}: ${ok ? "completed" : "not completed"}`}
                className={`flex min-w-[4.5rem] flex-col items-center rounded-[8px] border-2 border-pen px-2 py-1 text-sm ${ok ? "bg-pen text-white" : "hatch text-ink"}`}>
                <b className={ok ? "" : "rounded bg-sheet px-1"}>{r.participant}</b><span className={ok ? "" : "mt-0.5 rounded bg-sheet px-1 text-stop"}>{ok ? "completed" : "not completed"}</span>
              </li>); })}
          </ul>
        </Chart>
        <Chart title="Completion time by participant (seconds)" note="Hatched bar = attempt not completed">
          <Bars rows={rows} value={(r) => Number(r.time_s) || 0} max={maxT} unit=" s" testid="chart-time" />
        </Chart>
        <Chart title="Speech-recognition errors by participant">
          <Bars rows={rows} value={(r) => Number(r.speech_errors) || 0} max={maxE} unit="" testid="chart-errors" />
        </Chart>
        <Chart title="Consent and safety understanding">
          <Meters items={[["Understood consent", m.consent], ["Understood safety warning", m.safety], ["Completed independently", m.independent]]} testid="chart-understanding" />
        </Chart>
        <Chart title="Accessibility indicators" wide>
          <Meters items={[["Zero-typing rate", m.zeroTypingRate], ["Completion rate", m.completionRate]]} testid="chart-access" />
          <p className="mt-2 text-sm text-ink-soft">Typed words across all attempts: <b className="text-ink">{fmt(m.typedWords, 0)}</b> · average taps per attempt: <b className="text-ink">{fmt(m.avgTaps)}</b>.</p>
        </Chart>
      </div>

      {/* participant table (also the accessible table view of every chart) */}
      <div className="mt-5 max-w-full overflow-x-auto">
        <table className="w-full min-w-[46rem] text-sm" data-testid="usability-table">
          <caption className="mb-2 text-left font-semibold">Participant-level results{kind === "synthetic" ? " (synthetic, illustrative)" : ""}</caption>
          <thead><tr className="border-b border-rule text-left">
            {["Participant", "Age", "Complaint", "Language", "Completed", "Time (s)", "Taps", "Typed words", "Speech errors", "Consent", "Safety", "Independent"].map((h) => <th key={h} className="py-1 pr-3">{h}</th>)}
          </tr></thead>
          <tbody>{rows.map((r) => (
            <tr key={r.participant} className="border-b border-rule-soft">
              <td className="py-1 pr-3 font-semibold">{r.participant}</td><td className="pr-3">{r.age}</td><td className="pr-3">{r.complaint}</td><td className="pr-3">{r.language}</td>
              <td className="pr-3">{isYes(r.completed) ? "Yes" : <b className="text-stop">No</b>}</td><td className="pr-3 tabular-nums">{r.time_s}</td>
              <td className="pr-3 tabular-nums">{r.taps}</td><td className="pr-3 tabular-nums">{r.typed_words}</td><td className="pr-3 tabular-nums">{r.speech_errors}</td>
              <td className="pr-3">{isYes(r.understood_consent) ? "Yes" : "No"}</td><td className="pr-3">{isYes(r.understood_safety) ? "Yes" : "No"}</td>
              <td className="pr-3">{isYes(r.independent_completion) ? "Yes" : "No"}</td>
            </tr>))}
          </tbody>
        </table>
      </div>

      {m.notCompleted.length > 0 && (
        <div className="mt-4 rounded-[10px] border border-rule bg-inland/50 p-3 text-sm" data-testid="usability-failures">
          <p className="font-bold">Unsuccessful {m.notCompleted.length === 1 ? "attempt" : "attempts"}</p>
          {rows.filter((r) => !isYes(r.completed)).map((r) => (
            <p key={r.participant} className="mt-1">
              <b>{r.participant}</b>{kind === "synthetic" ? " (illustrative)" : ""}: age {r.age}, {r.language}, {r.complaint.toLowerCase()}. Not completed after {r.time_s} s, {r.taps} taps and {r.speech_errors} speech-recognition errors;
              understood consent: {isYes(r.understood_consent) ? "yes" : "no"}, understood the safety warning: {isYes(r.understood_safety) ? "yes" : "no"}, independent: {isYes(r.independent_completion) ? "yes" : "no"}.
              {" "}The dataset does not record why the attempt failed, so no cause is stated here. A real session should note the observed cause.
            </p>))}
        </div>
      )}
    </div>
  );
}

function Tile({ k, v, sub, id }: { k: string; v: string; sub?: string; id: string }) {
  return (
    <div className="rounded-[10px] border border-rule p-3" data-metric={id}>
      <dt className="text-sm text-ink-soft">{k}</dt>
      <dd className="display text-[1.8rem] leading-tight text-ink" data-value>{v}</dd>
      {sub && <dd className="text-xs text-ink-soft">{sub}</dd>}
    </div>
  );
}

function Chart({ title, note, wide, children }: { title: string; note?: string; wide?: boolean; children: React.ReactNode }) {
  return (
    <figure className={`min-w-0 rounded-[12px] border border-rule p-3 ${wide ? "lg:col-span-2" : ""}`}>
      <figcaption className="mb-2"><span className="font-bold">{title}</span>{note && <span className="block text-xs text-ink-soft">{note}</span>}</figcaption>
      {children}
    </figure>
  );
}

/** Single-series horizontal bars (one hue). An attempt not completed is hatched and labelled, never colour alone. */
function Bars({ rows, value, max, unit, testid }: { rows: UsabilityRow[]; value: (r: UsabilityRow) => number; max: number; unit: string; testid: string }) {
  return (
    <ul className="flex flex-col gap-1.5" data-testid={testid}>
      {rows.map((r) => { const v = value(r); const ok = isYes(r.completed); return (
        <li key={r.participant} className="grid grid-cols-[6.5rem_minmax(0,1fr)_3.5rem] items-center gap-2 py-0.5" title={`${r.participant}: ${v}${unit}${ok ? "" : " (not completed)"}`} aria-label={`${r.participant}: ${v}${unit}${ok ? "" : ", not completed"}`}>
          <span className="text-sm font-semibold leading-tight">{r.participant}{ok ? "" : <span className="block text-xs font-normal text-stop">not completed</span>}</span>
          <span className="h-4 rounded-r-[4px] bg-rule-soft">
            <span className={`block h-4 rounded-r-[4px] ${ok ? "bg-pen" : "hatch border border-pen"}`} style={{ width: `${Math.max(v > 0 ? 2 : 0, (100 * v) / max)}%` }} />
          </span>
          <span className="text-right text-sm tabular-nums">{v}{unit}</span>
        </li>); })}
    </ul>
  );
}

function Meters({ items, testid }: { items: [string, number][]; testid: string }) {
  return (
    <ul className="flex flex-col gap-2" data-testid={testid}>
      {items.map(([label, v]) => (
        <li key={label} title={`${label}: ${fmt(v)}%`} aria-label={`${label}: ${fmt(v)} percent`}>
          <span className="flex justify-between text-sm"><span>{label}</span><b className="tabular-nums">{fmt(v)}%</b></span>
          <span className="mt-0.5 block h-3 rounded-[4px] bg-rule-soft"><span className="block h-3 rounded-[4px] bg-pen" style={{ width: `${Number.isFinite(v) ? v : 0}%` }} /></span>
        </li>))}
    </ul>
  );
}
