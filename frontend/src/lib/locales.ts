/** Mirrors backend app/i18n LOCALES. UI chrome exists in Hindi and English; `ui` says which one a locale shows.
 *  The reply language (Sarthi's prompts, readback, consent, warnings) and speech use the locale itself. */
import type { Language } from "./types";

export type UiLang = "hi" | "en";
export const LOCALES: { code: Language; native: string; name: string; bcp47: string; ui: UiLang }[] = [
  { code: "hi", native: "हिंदी", name: "Hindi", bcp47: "hi-IN", ui: "hi" },
  { code: "en", native: "English", name: "English", bcp47: "en-IN", ui: "en" },
  { code: "pa", native: "ਪੰਜਾਬੀ", name: "Punjabi", bcp47: "pa-IN", ui: "hi" },
  { code: "mr", native: "मराठी", name: "Marathi", bcp47: "mr-IN", ui: "hi" },
  { code: "bn", native: "বাংলা", name: "Bengali", bcp47: "bn-IN", ui: "en" },
  { code: "gu", native: "ગુજરાતી", name: "Gujarati", bcp47: "gu-IN", ui: "hi" },
  { code: "ta", native: "தமிழ்", name: "Tamil", bcp47: "ta-IN", ui: "en" },
  { code: "te", native: "తెలుగు", name: "Telugu", bcp47: "te-IN", ui: "en" },
  { code: "kn", native: "ಕನ್ನಡ", name: "Kannada", bcp47: "kn-IN", ui: "en" },
  { code: "ml", native: "മലയാളം", name: "Malayalam", bcp47: "ml-IN", ui: "en" },
  { code: "or", native: "ଓଡ଼ିଆ", name: "Odia", bcp47: "or-IN", ui: "en" },
  { code: "as", native: "অসমীয়া", name: "Assamese", bcp47: "as-IN", ui: "en" },
];
export const localeOf = (c: string) => LOCALES.find((l) => l.code === c) ?? LOCALES[0];
export const isRegional = (c: string) => c !== "hi" && c !== "en";
