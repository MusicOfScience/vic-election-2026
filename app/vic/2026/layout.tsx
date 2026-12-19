import type { Metadata } from "next";
import "../../party-visual-language.css";
import "../../analyst-evidence.css";
import "../../evidence-freshness-status.css";
import "../../poll-review-dossier.css";
import "../../candidate-review-dossier.css";
import "../../prediction-audit.css";
import "../../november-prediction-integrity.css";
import "../../official-candidate-directory.css";
import "../../print.css";
import { PartyVisualKey } from "../../party-visual-key";
import { AnalystEvidenceGuide } from "../../analyst-evidence-guide";
import { EvidenceFreshnessStatus } from "../../evidence-freshness-status";

export const metadata: Metadata = {
  title: "Victorian Election Forecast 2026",
  description:
    "A transparent experimental Victorian election forecast covering polls, all 88 electorates, eight Council regions, uncertainty, sources and validation.",
};

export default function Vic2026Layout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <>
      {children}
      <PartyVisualKey />
      <AnalystEvidenceGuide />
      <EvidenceFreshnessStatus />
    </>
  );
}
