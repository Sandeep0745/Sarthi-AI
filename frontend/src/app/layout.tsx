import type { Metadata, Viewport } from "next";
import { Anek_Devanagari, Mukta } from "next/font/google";
import "./globals.css";
import { LangProvider } from "@/components/LangProvider";

const mukta = Mukta({ subsets: ["latin", "devanagari"], weight: ["400", "500", "600", "700"], variable: "--font-mukta", display: "swap" });
const anek = Anek_Devanagari({ subsets: ["latin", "devanagari"], variable: "--font-anek", display: "swap", axes: ["wdth"] });

export const metadata: Metadata = {
  title: "Sarthi — आप एक बार बोलिए, कॉल सारथी करेगा",
  description: "You speak once. It makes the calls. A simulated citizen-side voice advocate for helpline complaints.",
};
export const viewport: Viewport = { width: "device-width", initialScale: 1, themeColor: "#e8edf4" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="hi" className={`${mukta.variable} ${anek.variable}`}>
      <body>
        <LangProvider>{children}</LangProvider>
      </body>
    </html>
  );
}
