import type {
  AgentEvent, Complaint, ConsentPreview, EscalationDraft, ExecutionMode, Health, IvrVariant, Language, Metrics, Scenario,
  Session, StatusQueryResult, TtsResult, TurnResult,
} from "./types";
import { mock } from "./mock";
import { audioExt } from "./voice";

// Mock mode is ONLY enabled by an explicit env flag. Never automatic.
export const MOCK = process.env.NEXT_PUBLIC_MOCK === "1";

export class ApiError extends Error {
  constructor(public status: number, public body: unknown, message?: string) {
    super(message ?? `HTTP ${status}`);
  }
  get code(): string | undefined {
    const b = this.body as { error?: string } | null;
    return b && typeof b === "object" ? b.error : undefined;
  }
}

/** Anonymous owner token for this browser profile. Every case, event, receipt and audio file is scoped to it. */
const OWNER_KEY = "sarthi_owner";
export function ownerToken(): string {
  if (typeof window === "undefined") return "";
  let t = localStorage.getItem(OWNER_KEY);
  if (!t || !/^[A-Za-z0-9_-]{16,64}$/.test(t)) {
    t = (crypto.randomUUID?.() ?? `${Date.now()}-${Math.random()}`).replace(/[^A-Za-z0-9]/g, "").slice(0, 32).padEnd(16, "0");
    localStorage.setItem(OWNER_KEY, t);
  }
  return t;
}
/** For URLs a browser fetches without our headers (EventSource, receipt links, <audio src>). */
export function withOwner(url: string): string {
  if (!url.startsWith("/api/")) return url;
  return `${url}${url.includes("?") ? "&" : "?"}owner=${encodeURIComponent(ownerToken())}`;
}

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  headers.set("x-sarthi-owner", ownerToken());
  const res = await fetch(`/api${path}`, { cache: "no-store", ...init, headers });
  const text = await res.text();
  let body: unknown = null;
  try { body = text ? JSON.parse(text) : null; } catch { body = text; }
  if (!res.ok) throw new ApiError(res.status, body);
  return body as T;
}
const json = (method: string, data?: unknown): RequestInit => ({
  method, headers: { "content-type": "application/json" }, body: data === undefined ? undefined : JSON.stringify(data),
});

export const api = {
  health: (): Promise<Health> => (MOCK ? mock.health() : req("/health")),
  metrics: (): Promise<Metrics> => (MOCK ? mock.metrics() : req("/metrics")),
  scenarios: (): Promise<Scenario[]> => (MOCK ? mock.scenarios() : req("/scenarios")),

  createSession: (language: Language, mode?: ExecutionMode): Promise<Session> =>
    MOCK ? mock.createSession(language) : req("/sessions", json("POST", { language, mode })),
  getSession: (id: string): Promise<Session> => (MOCK ? mock.getSession(id) : req(`/sessions/${id}`)),

  /** input_mode "browser_stt": the words came from the browser's own speech recogniser (no key). */
  sendText: (id: string, text: string, input_mode: "typed" | "browser_stt" = "typed"): Promise<TurnResult> =>
    MOCK ? mock.sendText(id, text, input_mode) : req(`/sessions/${id}/utterance`, json("POST", { text, input_mode })),
  sendAudio: (id: string, blob: Blob): Promise<TurnResult> => {
    if (MOCK) return mock.sendAudio(id);
    const ext = audioExt(blob.type);
    const fd = new FormData();
    fd.append("audio", blob, `utterance.${ext}`);
    return req(`/sessions/${id}/utterance`, { method: "POST", body: fd });
  },
  usability: (): Promise<import("./usability").UsabilityData> => (MOCK ? mock.usability() : req("/usability")),
  /** Change the reply language mid-case; the complaint is kept. */
  setLanguage: (id: string, language: Language): Promise<{ session: Session; prompt: import("./types").Prompt | null }> =>
    MOCK ? mock.setLanguage(id, language) : req(`/sessions/${id}/language`, json("POST", { language })),
  consentPreview: (id: string): Promise<ConsentPreview> => (MOCK ? mock.consentPreview(id) : req(`/sessions/${id}/consent-preview`)),
  /** extra.preview_digest binds the approval to the preview on screen; via "voice" also needs the utterance. */
  consent: (id: string, decision: "approve" | "deny" | "cancel", complaint_version: number,
    extra?: { preview_digest?: string; via?: "button" | "voice"; utterance?: string }): Promise<Session> =>
    MOCK ? mock.consent(id, decision, complaint_version, extra) : req(`/sessions/${id}/consent`, json("POST", { decision, complaint_version, ...extra })),
  revoke: (id: string): Promise<Session> => (MOCK ? mock.revoke(id) : req(`/sessions/${id}/revoke`, json("POST"))),
  startCall: (id: string, scenario_variant?: IvrVariant, seed?: number): Promise<{ run_id: string | null; duplicate?: boolean; complaint_id?: string }> =>
    MOCK ? mock.startCall(id, scenario_variant, seed) : req(`/sessions/${id}/call`, json("POST", { scenario_variant, seed })),
  resolveHandoff: (id: string, action: "resume" | "end"): Promise<Session> =>
    MOCK ? mock.resolveHandoff(id, action) : req(`/sessions/${id}/handoff/resolve`, json("POST", { action })),

  listComplaints: (): Promise<Complaint[]> => (MOCK ? mock.listComplaints() : req("/complaints")),
  getComplaint: (id: string): Promise<Complaint> => (MOCK ? mock.getComplaint(id) : req(`/complaints/${id}`)),
  receiptUrl: (id: string, download = false) => withOwner(`/api/complaints/${id}/receipt${download ? "?download=1" : ""}`),
  escalation: async (id: string): Promise<EscalationDraft> => {
    if (MOCK) return mock.escalation(id);
    try { return await req<EscalationDraft>(`/complaints/${id}/escalation`); }
    catch (e) {
      // Contract: not eligible may come back as an error status carrying {eligible:false, reason}.
      if (e instanceof ApiError && e.body && typeof e.body === "object" && "eligible" in (e.body as object)) return e.body as EscalationDraft;
      throw e;
    }
  },
  statusQuery: (id: string, text?: string): Promise<StatusQueryResult> =>
    MOCK ? mock.statusQuery(id, text) : req(`/complaints/${id}/status-query`, json("POST", { text })),
  tts: (text: string, role: "sarthi" | "ivr" | "rep", language: Language): Promise<TtsResult> =>
    MOCK ? mock.tts() : req("/tts", json("POST", { text, role, language })),

  /** SSE subscription. Returns an unsubscribe function. */
  subscribeEvents(id: string, onEvent: (e: AgentEvent) => void, onDone: () => void, onError?: () => void): () => void {
    if (MOCK) return mock.subscribe(id, onEvent, onDone);
    const es = new EventSource(withOwner(`/api/sessions/${id}/events`));
    const seen = new Set<number>();
    es.addEventListener("agent", (m) => {
      try {
        const ev = JSON.parse((m as MessageEvent).data) as AgentEvent;
        if (seen.has(ev.seq)) return; // replay on reconnect
        seen.add(ev.seq);
        onEvent(ev);
      } catch { /* ignore malformed */ }
    });
    es.addEventListener("done", () => { es.close(); onDone(); });
    es.onerror = () => { onError?.(); };
    return () => es.close();
  },
};

/** What went wrong with a turn, so the citizen gets a fallback that fits. The complaint is never discarded. */
export type TurnErrorKind = "server_stt_unavailable" | "empty_transcript" | "provider" | "quota" | "unsupported_audio" | "network" | "other";
export function turnErrorKind(e: unknown): TurnErrorKind {
  if (e instanceof ApiError) {
    const b = (e.body ?? {}) as { error?: string; provider?: string };
    if (b.provider === "server_stt_unavailable") return "server_stt_unavailable";
    if (b.error === "empty_transcript") return "empty_transcript";
    if (e.status === 415 || e.status === 413) return "unsupported_audio";
    if (e.status === 429) return "quota";
    if (b.error === "provider_error") return "provider";
    if (e.status >= 500) return "network";
    return "other";
  }
  return "network";
}

export function errorMessage(e: unknown): string {
  if (e instanceof ApiError) {
    if (e.code === "consent_required") return "consent_required";
    return `${e.status}`;
  }
  return e instanceof Error ? e.message : String(e);
}
