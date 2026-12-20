import registry from "../elections/registry.json";

export type ElectionStatus = "live" | "archived" | "review" | "planned";

export type Election = {
  id: string;
  jurisdiction: string;
  jurisdiction_name: string;
  name: string;
  short_name: string;
  polling_day: string | null;
  status: ElectionStatus;
  houses: string[];
  route: string | null;
  rules: string | null;
  data_root: string | null;
  archive_manifest: string | null;
  summary: string;
};

export const elections = registry.elections as Election[];

export const statusLabel: Record<ElectionStatus, string> = {
  live: "Live",
  archived: "Archived",
  review: "In review",
  planned: "Planned",
};

export function electionsByJurisdiction(): [string, Election[]][] {
  const groups = new Map<string, Election[]>();
  for (const election of elections) {
    const list = groups.get(election.jurisdiction_name) ?? [];
    list.push(election);
    groups.set(election.jurisdiction_name, list);
  }
  return [...groups.entries()];
}

export function formatPollingDay(iso: string | null): string {
  if (!iso) return "Not yet set";
  return new Intl.DateTimeFormat("en-AU", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" }).format(new Date(`${iso}T00:00:00Z`));
}
