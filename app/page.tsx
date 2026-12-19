import Link from "next/link";
import { elections, formatPollingDay, statusLabel } from "@/lib/elections";
import { LegacyHashRedirect } from "./legacy-hash-redirect";

export default function ElectionIndex() {
  return (
    <main className="election-index">
      <LegacyHashRedirect />
      <p className="eyebrow">Election forecasts</p>
      <h1>Elections</h1>
      <p className="election-index-lede">
        Each election has its own forecast and data. Archived elections are frozen as published, so they stay reproducible for later reviews.
      </p>
      <table>
        <thead>
          <tr>
            <th scope="col">Election</th>
            <th scope="col">Status</th>
            <th scope="col">Polling day</th>
            <th scope="col">Houses</th>
            <th scope="col">Notes</th>
          </tr>
        </thead>
        <tbody>
          {elections.map((election) => (
            <tr key={election.id} data-election={election.id}>
              <td>{election.route ? <Link href={election.route}>{election.name}</Link> : election.name}</td>
              <td><span className={`election-status election-status-${election.status}`}>{statusLabel[election.status]}</span></td>
              <td>{formatPollingDay(election.polling_day)}</td>
              <td><ul>{election.houses.map((house) => <li key={house}>{house}</li>)}</ul></td>
              <td>{election.summary}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </main>
  );
}
