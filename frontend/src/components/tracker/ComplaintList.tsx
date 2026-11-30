"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { ChevronRight, Mic } from "lucide-react";
import { api } from "@/lib/api";
import type { Complaint } from "@/lib/types";
import { CATEGORY_LABEL, fmtDate } from "@/lib/labels";
import { useLang } from "../LangProvider";
import { CitizenHeader, MockBanner, SimFooter, StatusChip } from "../ui";

export function ComplaintList() {
  const { L, lang } = useLang();
  const hi = lang === "hi";
  const [items, setItems] = useState<Complaint[] | null>(null);
  const [err, setErr] = useState(false);
  useEffect(() => { api.listComplaints().then(setItems).catch(() => setErr(true)); }, []);
  return (
    <>
      <MockBanner /><CitizenHeader />
      <main className="mx-auto w-full max-w-5xl px-4 pt-6 sm:px-6 sm:pt-10">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <h1 className="display text-[2.1rem] sm:text-[2.6rem]">{L("मेरी शिकायतें", "My complaints")}</h1>
          {items && items.length > 0 && <p className="text-base text-ink-soft">{L(`${items.length} शिकायतें`, `${items.length} complaints`)}</p>}
        </div>
        {err && <p role="alert" className="sheet mt-5 border-2 border-stop text-stop">{L("सूची नहीं खुल पाई। इंटरनेट जाँचकर पेज फिर खोलिए।", "The list did not load. Check the connection and reload the page.")}</p>}
        {items === null && !err && <p className="mt-5 text-lg text-ink-soft" role="status">{L("खुल रहा है…", "Loading…")}</p>}
        {items?.length === 0 && (
          <div className="mt-5 max-w-xl" data-testid="empty">
            <p className="text-xl font-semibold">{L("अभी कोई शिकायत नहीं है", "No complaints yet")}</p>
            <p className="mt-1 text-ink-soft">{L("बोलकर शिकायत दर्ज करवाइए। उसकी संख्या और आगे की तारीखें यहाँ रहेंगी।", "Speak a complaint and its number and upcoming dates will be kept here.")}</p>
            <Link href="/file" className="btn btn-primary mt-4"><Mic aria-hidden="true" />{L("बोलना शुरू करें", "Start speaking")}</Link>
          </div>
        )}
        {items && items.length > 0 && (
          <ul className="sheet mt-5 p-0">
            {items.map((c) => (
              <li key={c.id} className="border-b border-rule last:border-b-0">
                <Link href={`/complaints/${c.id}`} className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 gap-y-1 px-5 py-4 hover:bg-inland/40 sm:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)_auto]" data-testid="complaint-row">
                  <div className="min-w-0">
                    <p className="text-lg font-semibold">{CATEGORY_LABEL[c.category]?.[hi ? 0 : 1] ?? c.category}</p>
                    <p className="truncate text-base text-ink-soft">{c.institution.name.replace(/\s*\(Simulated\)/i, "")}, {fmtDate(c.created_at, hi)}</p>
                  </div>
                  <div className="col-start-1 row-start-2 sm:col-start-2 sm:row-start-1">
                    <p className="refnum text-base text-stamp">{c.reference_id ?? "—"}</p>
                    <StatusChip status={c.status} />
                  </div>
                  <ChevronRight className="row-span-2 shrink-0 text-ink-soft sm:row-span-1" aria-hidden="true" />
                </Link>
              </li>
            ))}
          </ul>
        )}
        {items && items.length > 0 && <p className="mt-3 text-base text-ink-soft">{L("सभी संख्याएँ सिम्युलेटेड हेल्पलाइन से हैं।", "All numbers come from simulated helplines.")}</p>}
      </main>
      <SimFooter />
    </>
  );
}
