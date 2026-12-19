import Link from "next/link";
import { electionsByJurisdiction, formatPollingDay, statusLabel } from "@/lib/elections";

// Thin bar above every page. Server-rendered with a native <details> menu, so
// it needs no client JavaScript and works in the static GitHub Pages export.
export function ElectionSwitcher() {
  const groups = electionsByJurisdiction();
  return (
    <nav className="election-switcher" aria-label="Elections">
      <div className="election-switcher-inner">
        <Link href="/" className="election-switcher-home">Elections</Link>
        <details className="election-switcher-menu">
          <summary>Choose an election</summary>
          <div className="election-switcher-panel">
            {groups.map(([jurisdiction, list]) => (
              <div key={jurisdiction} className="election-switcher-group">
                <p>{jurisdiction}</p>
                <ul>
                  {list.map((election) => (
                    <li key={election.id}>
                      {election.route ? (
                        <Link href={election.route}>{election.short_name}</Link>
                      ) : (
                        <span aria-disabled="true">{election.short_name}</span>
                      )}
                      <span className="election-switcher-date">{formatPollingDay(election.polling_day)}</span>
                      <span className={`election-status election-status-${election.status}`}>{statusLabel[election.status]}</span>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </details>
      </div>
    </nav>
  );
}
