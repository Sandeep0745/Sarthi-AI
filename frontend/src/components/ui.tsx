"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { useLang } from "./LangProvider";
import { LOCALES } from "@/lib/locales";
import type { Language } from "@/lib/types";
import { api, MOCK } from "@/lib/api";
import type { ComplaintStatus } from "@/lib/types";

/** Mark: "सा" set in Anek on a ballpoint-blue tile; reads as a signature initial on a form. */
export function Wordmark({ size = "md", tone = "ink" }: { size?: "md" | "lg"; tone?: "ink" | "light" }) {
  const s = size === "lg" ? 40 : 34;
  return (
    <span className="inline-flex items-center gap-2.5">
      <span aria-hidden="true" className="grid place-items-center rounded-[9px] bg-pen text-white" style={{ width: s, height: s }}>
        <span className="display" style={{ fontSize: s * 0.52, lineHeight: 1, transform: "translateY(2px)" }}>सा</span>
      </span>
      <span className={`display text-[1.4rem] leading-none ${tone === "light" ? "text-white" : "text-ink"}`}>Sarthi</span>
    </span>
  );
}

export function LangToggle() {
  const { lang, setLang, locale, setLocale } = useLang();
  return (
    <div className="flex flex-wrap items-center gap-2">
      <div role="group" aria-label="Language / भाषा" className="inline-flex rounded-[12px] border border-rule bg-sheet p-1">
        {(["hi", "en"] as const).map((l) => (
          <button key={l} type="button" onClick={() => setLang(l)} aria-pressed={locale === l}
            className={`min-h-11 min-w-[4.5rem] rounded-[9px] px-3 text-base font-semibold transition-colors ${locale === l ? "bg-ink text-white" : "text-ink-soft hover:text-ink"}`}>
            {l === "hi" ? "हिंदी" : "English"}
          </button>
        ))}
      </div>
      <label className="sr-only" htmlFor="locale">{lang === "hi" ? "बातचीत की भाषा" : "Conversation language"}</label>
      <select id="locale" data-testid="locale" value={locale} onChange={(e) => setLocale(e.target.value as Language)}
        className="min-h-11 rounded-[12px] border border-rule bg-sheet px-2 text-base font-semibold">
        {LOCALES.map((l) => <option key={l.code} value={l.code}>{l.native}{l.code !== "en" ? ` · ${l.name}` : ""}</option>)}
      </select>
    </div>
  );
}

/** Dashed tag = not real. Every simulated thing carries one. */
export function SimBadge({ className = "", label }: { className?: string; label?: string }) {
  const { L } = useLang();
  return <span className={`tag-sim ${className}`}>{label ?? L("सिम्युलेटेड", "Simulated")}</span>;
}

export function MockBanner() {
  if (!MOCK) return null;
  return <div role="note" className="bg-ink px-3 py-1.5 text-center text-sm font-medium text-white">Mock mode: demo data from the frontend mock layer, no backend connected</div>;
}

export function CitizenHeader() {
  const { L } = useLang();
  const path = usePathname();
  const nav = [{ href: "/file", label: L("नई शिकायत", "New complaint") }, { href: "/complaints", label: L("मेरी शिकायतें", "My complaints") }];
  return (
    <header className="mx-auto w-full max-w-5xl px-4 pt-4 sm:px-6">
      <div className="flex items-center justify-between gap-3">
        <Link href="/" aria-label="Sarthi home" className="rounded-[10px]"><Wordmark /></Link>
        <LangToggle />
      </div>
      <nav aria-label="Main" className="mt-3 flex gap-6 border-b border-rule">
        {nav.map((n) => {
          const on = path.startsWith(n.href);
          return (
            <Link key={n.href} href={n.href} aria-current={on ? "page" : undefined}
              className={`-mb-px inline-flex min-h-12 items-center border-b-[3px] text-[1.05rem] font-semibold ${on ? "border-pen text-ink" : "border-transparent text-ink-soft hover:text-ink"}`}>
              {n.label}
            </Link>
          );
        })}
      </nav>
    </header>
  );
}

const CHIP: Record<ComplaintStatus, { hi: string; en: string; mark: string }> = {
  draft: { hi: "मसौदा", en: "Draft", mark: "border-2 border-dashed border-ink-soft" },
  registered: { hi: "दर्ज हुई", en: "Registered", mark: "bg-stamp" },
  pending: { hi: "जवाब का इंतज़ार", en: "Awaiting reply", mark: "bg-hold-ink" },
  resolved: { hi: "हल हुई", en: "Resolved", mark: "bg-pen" },
  failed: { hi: "दर्ज नहीं हुई", en: "Not registered", mark: "bg-stop" },
  cancelled: { hi: "रोकी गई", en: "Stopped", mark: "bg-ink-soft" },
  escalation_eligible: { hi: "आगे शिकायत कर सकते हैं", en: "Can escalate", mark: "bg-stop" },
};
export function StatusChip({ status }: { status: ComplaintStatus }) {
  const { L } = useLang();
  const c = CHIP[status] ?? CHIP.draft;
  return (
    <span className="inline-flex items-center gap-2 text-base font-semibold text-ink">
      <span className={`h-2.5 w-2.5 rounded-[3px] ${c.mark}`} aria-hidden="true" />{L(c.hi, c.en)}
    </span>
  );
}

/** Attribution required by the ElevenLabs free tier; shown only when ElevenLabs is live. */
export function ElevenLabsCredit({ className = "" }: { className?: string }) {
  const [live, setLive] = useState(false);
  useEffect(() => { api.health().then((h) => setLive(!!h.providers?.elevenlabs?.live)).catch(() => setLive(false)); }, []);
  if (!live) return null;
  return <span className={className} data-testid="elevenlabs-credit">Voice by <a href="https://elevenlabs.io" target="_blank" rel="noreferrer" className="underline">ElevenLabs</a></span>;
}

export function SimFooter() {
  const { L } = useLang();
  return (
    <footer className="mx-auto w-full max-w-5xl px-4 pb-10 pt-10 text-base text-ink-soft sm:px-6">
      <p className="max-w-2xl">{L("यह डेमो है। हेल्पलाइन, सहयोग बैंक और गोरख विद्युत सेवा काल्पनिक हैं; किसी असली संस्था को कॉल नहीं होती।", "This is a demo. The helplines, Sahyog Bank and Gorakh Vidyut Seva are fictional; no real institution is ever called.")}</p>
      <ElevenLabsCredit className="mt-1 block" />
    </footer>
  );
}
