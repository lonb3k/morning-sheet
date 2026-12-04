import type { Metadata, Viewport } from "next";
import "./globals.css";
import Nav from "@/components/Nav";

export const metadata: Metadata = {
  title: { default: "Morning sheets", template: "%s · Morning sheets" },
  description: "Six short market notes rebuilt from public data: volatility, dispersion, stock baskets, a simulated options book, commodity hedging and Norwegian gas.",
  icons: { icon: "/icon.svg" },
};

export const viewport: Viewport = { themeColor: "#ffffff", width: "device-width", initialScale: 1 };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <Nav />
        <main>{children}</main>
        <footer>
          Built by Ramzan Makhmaev, ESCP. Data from Yahoo Finance, CBOE, Gassco and ENTSOG, calibrated on Bloomberg history.
          A student research project, not investment advice. <a href="https://github.com/lonb3k">GitHub</a>
        </footer>
      </body>
    </html>
  );
}
