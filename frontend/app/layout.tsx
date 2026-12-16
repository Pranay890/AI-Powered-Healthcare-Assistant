import "@fontsource-variable/dm-sans";
import "@fontsource-variable/manrope";
import "./styles.css";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "DiagnoSense | Clinic workspace",
  description: "Review fictional reports and symptoms with cited references.",
  other: { "page-type": "software", "site-kind": "software" },
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" data-type="software">
      <body>{children}</body>
    </html>
  );
}
