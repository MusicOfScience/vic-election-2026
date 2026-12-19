import type { Metadata } from "next";
import "./globals.css";
import "./elections.css";
import { ElectionSwitcher } from "./election-switcher";

export const metadata: Metadata = {
  title: "Election forecasts",
  description: "Transparent experimental election forecasts, with each election's data and model kept for later review.",
  icons: {
    icon: "/favicon.svg",
    shortcut: "/favicon.svg",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en-AU">
      <body>
        <ElectionSwitcher />
        {children}
      </body>
    </html>
  );
}
