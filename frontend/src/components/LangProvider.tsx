"use client";
import { createContext, useCallback, useContext, useEffect, useState } from "react";
import type { Language } from "@/lib/types";
import { LOCALES, localeOf, type UiLang } from "@/lib/locales";

/** lang: the UI chrome language (hi|en). locale: the citizen's language for Sarthi's replies and speech (12). */
interface Ctx { lang: UiLang; setLang: (l: UiLang) => void; L: (hi: string, en: string) => string; locale: Language; setLocale: (l: Language) => void }
const C = createContext<Ctx>({ lang: "hi", setLang: () => {}, L: (hi) => hi, locale: "hi", setLocale: () => {} });

export function LangProvider({ children }: { children: React.ReactNode }) {
  const [lang, setLangState] = useState<UiLang>("hi");
  const [locale, setLocaleState] = useState<Language>("hi");
  useEffect(() => {
    const s = localStorage.getItem("sarthi_lang");
    if (s === "en" || s === "hi") setLangState(s);
    const loc = localStorage.getItem("sarthi_locale");
    if (loc && LOCALES.some((x) => x.code === loc)) setLocaleState(loc as Language);
    else if (s === "en" || s === "hi") setLocaleState(s);
  }, []);
  useEffect(() => { document.documentElement.lang = locale; }, [locale]);
  // the hi/en toggle sets both: choosing English or Hindi means replies in that language too
  const setLang = useCallback((l: UiLang) => { setLangState(l); setLocaleState(l); localStorage.setItem("sarthi_lang", l); localStorage.setItem("sarthi_locale", l); }, []);
  const setLocale = useCallback((l: Language) => {
    const ui = localeOf(l).ui;
    setLocaleState(l); setLangState(ui); localStorage.setItem("sarthi_locale", l); localStorage.setItem("sarthi_lang", ui);
  }, []);
  const L = useCallback((hi: string, en: string) => (lang === "hi" ? hi : en), [lang]);
  return <C.Provider value={{ lang, setLang, L, locale, setLocale }}>{children}</C.Provider>;
}
export const useLang = () => useContext(C);

/** Pins a subtree to one language (the judges' control room is English-only). */
export function LangOverride({ lang, children }: { lang: UiLang; children: React.ReactNode }) {
  const L = useCallback((hi: string, en: string) => (lang === "hi" ? hi : en), [lang]);
  return <C.Provider value={{ lang, setLang: () => {}, L, locale: lang, setLocale: () => {} }}>{children}</C.Provider>;
}
