import type { Metadata } from "next";
import forecast from "./forecast.generated.json";
import runHistory from "./history.generated.json";
import backtests from "./backtests.generated.json";
import "./federal-forecast.css";

export const metadata: Metadata = {
  title: "Australian Federal Election Forecast (next election)",
  description: "Experimental forecast of the next Australian federal election: House of Representatives (150 seats, full preferences) and the half-Senate (40 seats).",
};

type Fam = "ALP" | "LIB_NAT" | "ONP" | "GRN" | "OTH_IND";
const FAMS: Fam[] = ["ALP", "LIB_NAT", "ONP", "GRN", "OTH_IND"];
const LABEL: Record<Fam, string> = { ALP: "Labor", LIB_NAT: "Coalition", ONP: "One Nation", GRN: "Greens", OTH_IND: "Ind/Other" };
const SHORT: Record<Fam, string> = { ALP: "ALP", LIB_NAT: "L/NP", ONP: "ONP", GRN: "GRN", OTH_IND: "IND/OTH" };
const STATES = ["NSW", "VIC", "QLD", "WA", "SA", "TAS", "ACT", "NT"];

type Range = { mean: number; p10: number; p90: number; median?: number };
type Pair = { pair: Fam[]; probability: number; first_share_pct: number | null };
type Division = {
  id: number; name: string; state: string; incumbent: Fam; win: Record<Fam, number>;
  primary_pct: Record<Fam, number>; result_2025_pct: Record<Fam, number>; final_pairs: Pair[];
};
type SenateTicket = { ticket: string; family: Fam; seats_mean: number; p_at_least_one: number };
type SenateState = { seats: number; families: Record<Fam, number>; tickets: SenateTicket[] };
type Senate = {
  seats_up: number; chamber: number; continuing: Record<Fam, number>;
  elected: Record<Fam, Range>; chamber_seats: Record<Fam, Range>; states: Record<string, SenateState>;
  exhaustion: Record<string, number>;
};
type RunRow = {
  cutoff: string; polls_used: number; latest_poll: string; vote: Record<Fam, number>; seats: Record<Fam, number>;
  senate_chamber: Partial<Record<Fam, number>>; no_majority: number; most_seats: Record<Fam, number>;
};
type Backtest = {
  year: number; polls_used: number; winner_accuracy: number; hold_baseline: number; brier: number;
  oracle_winner_accuracy: number; seats_mean: Record<Fam, number>; seats_actual: Record<Fam, number>;
  senate_seats_right: number | null; senate_seats: number | null;
};
type Forecast = {
  frozen?: boolean;
  cutoff: string; sims: number; polls_used: number; latest_poll: string; majority: number; seats: number;
  probabilities: { alp_majority: number; coalition_majority: number; onp_majority: number; no_majority: number; most_seats: Record<Fam, number> };
  national_pct: Record<Fam, { centre: number; p10: number; p90: number }>;
  seats_by_family: Record<Fam, Range>;
  seats_held: Record<Fam, number>;
  seat_histogram: Record<Fam, number[]>;
  divisions: Division[];
  senate: Senate;
  local_information: { seat_polls_used: number; divisions_with_seat_polls: number };
  assumptions: string[];
};

const f = forecast as unknown as Forecast;
const runs = [...(runHistory as unknown as RunRow[])].reverse();
const bts = backtests as unknown as Backtest[];
const pct = (x: number) => (x > 0 && x < 0.005 ? "<1%" : x < 1 && x >= 0.995 ? ">99%" : `${Math.round(x * 100)}%`);
const one = (x: number) => x.toFixed(1);
const rng = (r: Range) => `${Math.round(r.p10)}–${Math.round(r.p90)}`;

function Fav({ win }: { win: Record<Fam, number> }) {
  const top = FAMS.reduce((a, b) => (win[b] > win[a] ? b : a));
  return <span className={`fed-chip fed-${top}`}>{SHORT[top]} {pct(win[top])}</span>;
}

function SeatHistogram({ hist, majority, fam }: { hist: number[]; majority: number; fam: Fam }) {
  const w = 300, h = 64, max = Math.max(...hist), n = hist.length;
  const bw = w / n;
  return (
    <svg className="fed-hist" viewBox={`0 0 ${w} ${h + 12}`} role="img" aria-label={`${LABEL[fam]} seat distribution`}>
      {hist.map((c, i) => c > 0 && (
        <rect key={i} x={i * bw} y={h - (c / max) * h} width={Math.max(bw - 0.3, 0.5)} height={(c / max) * h}
          className={i >= majority ? `fed-fill-${fam}` : "fed-fill-muted"} />
      ))}
      <line x1={majority * bw} x2={majority * bw} y1={0} y2={h} className="fed-maj" />
      <text x={majority * bw + 3} y={10} className="fed-hist-label">{majority} majority</text>
      {[0, 25, 50, 75, 100, 125, 150].map((t) => <text key={t} x={t * bw} y={h + 11} className="fed-hist-axis">{t}</text>)}
    </svg>
  );
}

export default function FederalNext() {
  const p = f.probabilities;
  const s = f.senate;
  const leader = FAMS.reduce((a, b) => (p.most_seats[b] > p.most_seats[a] ? b : a));
  const divisions = [...f.divisions].sort((a, b) => STATES.indexOf(a.state) - STATES.indexOf(b.state) || a.name.localeCompare(b.name));
  return (
    <main className="fed">
      <header className="fed-head">
        <p className="eyebrow">Australian federal election · date not yet set · experimental forecast</p>
        <h1>Next federal election forecast</h1>
        <p className="fed-meta">
          {f.frozen ? "Frozen final run" : "Run"} of {f.cutoff} · {f.polls_used} national polls to {f.latest_poll} ·{" "}
          {f.sims.toLocaleString("en-AU")} simulations · nominations not yet published, so the ballot is assumed (see Method)
        </p>
      </header>

      <section className="fed-kpis" aria-label="Headline probabilities">
        <div><b>{pct(p.no_majority)}</b><span>No majority (hung parliament)</span></div>
        <div><b>{pct(p.alp_majority)}</b><span>Labor majority ({f.majority}+)</span></div>
        <div><b>{pct(p.onp_majority)}</b><span>One Nation majority</span></div>
        <div><b>{pct(p.coalition_majority)}</b><span>Coalition majority</span></div>
        <div><b>{pct(p.most_seats[leader])}</b><span>{LABEL[leader]} most seats</span></div>
      </section>

      <section className="fed-grid">
        <div>
          <h2>{`House of Representatives · ${f.seats} seats`}</h2>
          <table className="fed-table">
            <thead><tr><th>Party</th><th>Vote</th><th>80% range</th><th>Seats</th><th>80% range</th><th>Held</th><th>Most seats</th></tr></thead>
            <tbody>
              {FAMS.map((k) => (
                <tr key={k}>
                  <th scope="row"><span className={`fed-dot fed-${k}`} />{LABEL[k]}</th>
                  <td>{one(f.national_pct[k].centre)}</td>
                  <td>{one(f.national_pct[k].p10)}–{one(f.national_pct[k].p90)}</td>
                  <td><b>{one(f.seats_by_family[k].mean)}</b></td>
                  <td>{rng(f.seats_by_family[k])}</td>
                  <td>{f.seats_held[k]}</td>
                  <td>{pct(p.most_seats[k])}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="fed-note">
            Vote is national first preferences, %. Held = won at the 2025 election. Ranges are the 10th to 90th percentile of simulations.
            {f.local_information.seat_polls_used === 0 ? " No state or seat polls are in the window this term, so every division moves with the national swing plus its own pattern." : ` ${f.local_information.seat_polls_used} seat polls used in ${f.local_information.divisions_with_seat_polls} divisions.`}
          </p>
        </div>
        <div>
          <h2>Seat distributions</h2>
          {(["ALP", "ONP", "LIB_NAT"] as Fam[]).map((k) => (
            <figure key={k} className="fed-fig">
              <figcaption>{LABEL[k]} seats</figcaption>
              <SeatHistogram hist={f.seat_histogram[k]} majority={f.majority} fam={k} />
            </figure>
          ))}
        </div>
      </section>

      <section>
        <h2>{`Senate · ${s.seats_up} of ${s.chamber} seats`}</h2>
        <div className="fed-grid">
          <table className="fed-table">
            <thead><tr><th>Party</th><th>Seats won</th><th>80% range</th><th>Continuing</th><th>Chamber of {s.chamber}</th><th>80% range</th></tr></thead>
            <tbody>
              {FAMS.map((k) => (
                <tr key={k}>
                  <th scope="row"><span className={`fed-dot fed-${k}`} />{LABEL[k]}</th>
                  <td><b>{one(s.elected[k].mean)}</b></td>
                  <td>{rng(s.elected[k])}</td>
                  <td>{s.continuing[k] ?? 0}</td>
                  <td>{one(s.chamber_seats[k].mean)}</td>
                  <td>{rng(s.chamber_seats[k])}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <table className="fed-table">
            <thead>
              <tr><th>State</th><th className="fed-num">Up</th>{FAMS.map((k) => <th key={k} className="fed-num">{SHORT[k]}</th>)}<th className="fed-num">Exh.</th></tr>
            </thead>
            <tbody>
              {STATES.filter((st) => s.states[st]).map((st) => (
                <tr key={st}>
                  <th scope="row">{st}</th><td className="fed-num">{s.states[st].seats}</td>
                  {FAMS.map((k) => <td key={k} className="fed-num">{s.states[st].families[k] > 0 ? s.states[st].families[k].toFixed(2) : "–"}</td>)}
                  <td className="fed-num">{pct(s.exhaustion[st])}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="fed-note">
          Each state elects 6 senators by STV, each territory 2, counted ticket by ticket with the exhaustion rate fitted to the AEC Senate counts.
          Continuing senators are those elected in 2025 for six-year terms, by the ticket they were elected on; later changes of party are not tracked.
        </p>
      </section>

      <section>
        <h2>Run history · weekly, Mondays</h2>
        <table className="fed-table fed-compact">
          <thead>
            <tr>
              <th>Run</th><th className="fed-num">Polls</th><th>Latest poll</th>
              {FAMS.map((k) => <th key={k} className="fed-num">{SHORT[k]} vote</th>)}
              <th className="fed-num">ALP seats</th><th className="fed-num">ONP seats</th><th className="fed-num">L/NP seats</th>
              <th className="fed-num">No majority</th>
            </tr>
          </thead>
          <tbody>
            {runs.map((r) => (
              <tr key={r.cutoff}>
                <th scope="row">{r.cutoff}</th><td className="fed-num">{r.polls_used}</td><td>{r.latest_poll}</td>
                {FAMS.map((k) => <td key={k} className="fed-num">{one(r.vote[k])}</td>)}
                <td className="fed-num">{one(r.seats.ALP)}</td><td className="fed-num">{one(r.seats.ONP)}</td><td className="fed-num">{one(r.seats.LIB_NAT)}</td>
                <td className="fed-num">{pct(r.no_majority)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="fed-note">
          A run is added each Monday when its inputs have changed (new polls, data or model code). Once the writs are issued the final run is frozen,
          with a SHA-256 manifest of every input, and is not changed after.
        </p>
      </section>

      <section>
        <h2>Divisions</h2>
        <div className="fed-scroll">
          <table className="fed-table fed-districts">
            <thead>
              <tr>
                <th>Division</th><th>State</th><th>Held</th><th>Favourite</th>
                {FAMS.map((k) => <th key={k} className="fed-num">{SHORT[k]} win</th>)}
                <th>Forecast first preferences (ALP / L/NP / ONP / GRN / IND+OTH)</th>
                <th>Likeliest final pair</th>
              </tr>
            </thead>
            <tbody>
              {divisions.map((d) => {
                const fp = d.final_pairs[0];
                return (
                  <tr key={d.id}>
                    <th scope="row">{d.name}</th>
                    <td>{d.state}</td>
                    <td>{SHORT[d.incumbent]}</td>
                    <td><Fav win={d.win} /></td>
                    {FAMS.map((k) => <td key={k} className={`fed-num ${d.win[k] >= 0.5 ? "fed-lead" : ""}`}>{d.win[k] > 0 ? pct(d.win[k]) : "–"}</td>)}
                    <td className="fed-bars">
                      {FAMS.map((k) => <span key={k} className={`fed-bar fed-${k}`} style={{ width: `${d.primary_pct[k]}%` }} title={`${LABEL[k]} ${d.primary_pct[k]}% (2025: ${d.result_2025_pct[k]}%)`} />)}
                      <span className="fed-bar-text">{FAMS.map((k) => Math.round(d.primary_pct[k])).join(" / ")}</span>
                    </td>
                    <td>{fp ? `${fp.pair.map((x) => SHORT[x]).join(" v ")} (${pct(fp.probability)})` : ""}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      <section className="fed-method">
        <h2>Method</h2>
        <ul>
          <li>Polls: recency-weighted average of national polls with pollster house effects and a damped trend; total polling error uses the VIC 2026 widths, with One Nation given the widest.</li>
          <li>Divisions: 2025 first preferences (notional where boundaries changed), swung in log-ratio terms with state and division noise calibrated on the 2019 and 2022 elections. State polls and seat polls or MRPs, when there are any, shift a division&rsquo;s pattern by their precision.</li>
          <li>Count: full preferential count in every division, with flows fitted to every exclusion in the AEC House distributions of preferences 2016–2025.</li>
          <li>Senate: House vote turned into Senate vote with the 2025 Senate-to-House ratios by state, then a ticket-level STV count.</li>
          {f.assumptions.map((a) => <li key={a}>{a}</li>)}
        </ul>
        <h3>Backtests: the same model run on the polls before each election</h3>
        <table className="fed-table fed-compact">
          <thead>
            <tr>
              <th>Election</th><th className="fed-num">Polls</th><th className="fed-num">Winners right</th><th className="fed-num">Hold-every-seat</th>
              <th className="fed-num">With actual national vote</th><th className="fed-num">Brier</th><th>Seats ALP / L/NP / IND+OTH (actual)</th><th className="fed-num">Senate seats right</th>
            </tr>
          </thead>
          <tbody>
            {bts.map((b) => (
              <tr key={b.year}>
                <th scope="row">{b.year}</th><td className="fed-num">{b.polls_used}</td>
                <td className="fed-num">{pct(b.winner_accuracy)}</td><td className="fed-num">{pct(b.hold_baseline)}</td>
                <td className="fed-num">{pct(b.oracle_winner_accuracy)}</td><td className="fed-num">{b.brier.toFixed(3)}</td>
                <td>{(["ALP", "LIB_NAT", "OTH_IND"] as Fam[]).map((k) => `${Math.round(b.seats_mean[k])} (${b.seats_actual[k]})`).join(" / ")}</td>
                <td className="fed-num">{b.senate_seats_right !== null ? `${b.senate_seats_right}/${b.senate_seats}` : "–"}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="fed-note">
          Sources: Australian Electoral Commission results 2016–2025 (© Commonwealth of Australia, CC BY 4.0); published voting-intention polls as
          collected on Wikipedia&rsquo;s opinion polling pages, listed in data/federal/polls.
        </p>
      </section>
    </main>
  );
}
