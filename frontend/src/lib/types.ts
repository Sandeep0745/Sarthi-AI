// Mirrors context/api_contract.md (v1). Keep in sync with the backend.
export type Language = "hi" | "en" | "pa" | "mr" | "bn" | "gu" | "ta" | "te" | "kn" | "ml" | "or" | "as";
export type ExecutionMode = "keyless" | "live_ai" | "full_voice";
export type Category = "upi_failed_merchant" | "upi_failed_p2p" | "electricity_bill_high" | "unknown";
export type SessionState =
  | "intake" | "clarifying" | "confirming" | "consented" | "calling"
  | "suspended_handoff" | "registered" | "failed" | "cancelled";
export type ComplaintStatus =
  | "draft" | "registered" | "pending" | "resolved" | "failed" | "cancelled" | "escalation_eligible";
export type ScenarioId = "bank_upi" | "electricity_bill";
export type IvrVariant = "standard" | "reordered" | "nested" | "chaos" | "scam";

export interface Health {
  status: "ok";
  mode: ExecutionMode;
  providers: {
    claude: { live: boolean; model: string | null };
    elevenlabs: { live: boolean; stt_model: string | null; tts_model: string | null };
  };
  /** Recording, recognition and playback are separate. Absent on older backends. */
  speech?: { server_stt: boolean; server_stt_provider: string | null; server_tts: boolean; accepted_audio: string[]; browser_stt_accepted: boolean; max_audio_seconds: number };
  budget: { elevenlabs_chars_used: number; elevenlabs_chars_limit: number };
}

export interface Institution { id: string; name: string; simulated: true }
export interface ComplaintFields {
  citizen_name?: string; phone_last4?: string; amount_inr?: number; txn_date?: string; upi_ref?: string;
  merchant_name?: string; upi_app?: string; consumer_number?: string; bill_month?: string;
  billed_amount_inr?: number; usual_amount_inr?: number; meter_reading?: string | number; description?: string;
  [k: string]: unknown;
}
export interface ComplaintDraft {
  category: Category; institution: Institution | null; fields: ComplaintFields;
  summary_hi: string; summary_en: string;
}
export interface Consent {
  id: string; complaint_version: number; institution_id: string; approved_fields: string[];
  permitted_actions: string[]; granted_at: string; revoked_at: string | null; valid: boolean;
}
export type PromptKind = "question" | "readback" | "consent" | "info" | "outcome" | "error";
/** speak: what to say aloud when it differs from the text shown (e.g. a reference read digit by digit). */
export interface Prompt { text: string; language: Language; audio_url: string | null; kind: PromptKind; speak?: string | null }
/** The one server-side consent preview: screen, spoken readback, approval and gateway all use it. */
export interface ConsentPreview {
  session_id: string; complaint_version: number; digest: string;
  institution: { id: string; name: string; name_en: string; name_hi: string; simulated: true };
  fields: { key: string; label_en: string; label_hi: string; value: unknown; display_en: string; display_hi: string; label?: string; display?: string }[];
  withheld: string[];
  permitted_actions: { key: string; label_en: string; label_hi: string; label?: string }[];
  never: { label_en: string; label_hi: string; label?: string }[];
  spoken: string; spoken_en: string; spoken_hi: string; language?: Language;
}
export interface Session {
  id: string; language: Language; mode: ExecutionMode; state: SessionState;
  complaint: ComplaintDraft | null; complaint_version: number; consent: Consent | null;
  missing_fields: string[]; last_prompt: Prompt | null; complaint_id: string | null; created_at: string;
  /** after an interrupted call: settled from the helpline's reference ledger, never guessed */
  recovery?: { status: "recovered" | "not_registered" | "uncertain"; run_id: string; reference_id?: string; checked_at: string } | null;
}
export interface TurnResult {
  session: Session; transcript: string; transcript_redacted: boolean; prompt: Prompt;
  extraction_provider: "claude" | "rules"; stt_provider: "elevenlabs" | "browser" | "none";
  voice_intent?: "approve" | "deny" | "ambiguous" | "repeat" | "stop"; consent_preview?: ConsentPreview;
}
export type EventType =
  | "state" | "ivr" | "agent_action" | "tool_result" | "safety" | "consent" | "reference"
  | "handoff" | "outcome" | "error" | "metric";
export type Actor = "sarthi" | "ivr" | "rep" | "system" | "gateway";
export interface AgentEvent {
  seq: number; ts: string; type: EventType; actor: Actor; text: string; text_hi?: string;
  data?: Record<string, unknown>; audio_url?: string | null; simulated: boolean;
}
export interface RuleResult {
  rule_id: string; title: string; source_url: string; effective_date: string;
  verification: "verified" | "needs_verification"; deadline: string | null;
  escalation_eligible_after: string | null; required_evidence: string[];
  explanation_en: string; explanation_hi: string;
}
export interface HistoryItem { ts: string; event: string; detail: string; detail_hi?: string }
export interface Complaint {
  id: string; session_id: string; category: Category; institution: Institution; status: ComplaintStatus;
  reference_id: string | null; reference_simulated: true; fields: ComplaintFields;
  created_at: string; updated_at: string; history: HistoryItem[]; rules: RuleResult[];
  next_steps_hi: string[]; next_steps_en: string[];
}
export interface EscalationDraft {
  eligible: boolean; reason?: string; reason_hi?: string; channel_name?: string; channel_url?: string;
  draft_en?: string; draft_hi?: string; attachments?: string[]; is_draft_only?: true;
}
export interface StatusQueryResult { spoken_text: string; audio_url: string | null; complaint: Complaint }
export interface Scenario { id: ScenarioId; institution_name: string; variants: IvrVariant[]; description: string }
export interface TtsResult { audio_url: string | null; provider: "elevenlabs" | "cache" | "none" }
export interface Metrics {
  runs: number; completed: number; avg_latency_ms: number | Record<string, number> | null;
  provider_usage: Record<string, unknown> | null; eval_summary: Record<string, unknown> | null;
}
