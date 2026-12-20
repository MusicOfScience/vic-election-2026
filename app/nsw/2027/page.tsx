import type { Metadata } from "next";
import forecast from "./forecast.generated.json";
import runHistory from "./history.generated.json";
import "./nsw-forecast.css";

export const metadata: Metadata = {
  title: "NSW Election Forecast 2027",
  description: "Experimental forecast of the 13 March 2027 NSW state election: Legislative Assembly (93 seats, optional preferences) and Legislative Council (21 seats).",
};

type Fam = "ALP" | "LIB_NAT" | "ONP" | "GRN" | "OTH_IND";
const FAMS: Fam[] = ["ALP", "LIB_NAT", "ONP", "GRN", "OTH_IND"];
const LABEL: Record<Fam, string> = { ALP: "Labor", LIB_NAT: "Coalition", ONP: "One Nation", GRN: "Greens", OTH_IND: "Ind/Other" };
const SHORT: Record<Fam, string> = { ALP: "ALP", LIB_NAT: "L/NP", ONP: "ONP", GRN: "GRN", OTH_IND: "IND/OTH" };

type Range = { mean: number; p10: number; median: number; p90: number };
type Pair = { pair: Fam[]; probability: number; first_share_pct: number | null };
type District = {
  id: string; name: string; region: string; incumbent: Fam; win: Record<Fam, number>;
  primary_pct: Record<Fam, number>; exhausted_pct: number; final_pairs: Pair[];
};
type CouncilFamily = Range & { continuing: number; chamber_mean: number };
type CouncilGroup = { name: string; family: Fam; vote_pct: number; seats_mean: number; p_at_least_one: number };
type CouncilBacktest = { year: number; seats_correct: number };
type CountCheck = {
  year: number; blind: boolean; winner_accuracy: number; tcp_mae: number; exhausted_mae: number;
  compulsory_tcp_mae: number; compulsory_exhausted_mae: number;
};
type RunRow = {
  cutoff: string; polls_used: number; latest_poll: string; vote: Record<Fam, number>; seats: Record<Fam, number>;
  alp_majority: number; no_majority: number; coalition_majority: number;
};
type Forecast = {
  frozen?: boolean;
  cutoff: string; sims: number; polls_used: number; latest_poll: string; majority: number;
  probabilities: { alp_majority: number; coalition_majority: number; no_majority: number; alp_most_seats: number };
  exhausted_pct_mean: number;
  statewide_pct: Record<Fam, { centre: number; p10: number; p90: number }>;
  result_2023_pct: Record<Fam, number>;
  seats_by_family: Record<Fam, Range>;
  seats_held: Record<Fam, number>;
  seat_histogram: Record<Fam, number[]>;
  districts: District[];
  council: { families: Record<Fam, CouncilFamily>; groups: CouncilGroup[]; exhaustion: number; backtest: CouncilBacktest[] };
  count_check: CountCheck[];
  assumptions: string[];
};

const f = forecast as unknown as Forecast;
const runs = [...(runHistory as unknown as RunRow[])].reverse();
const pct = (x: number) => (x > 0 && x < 0.005 ? "<1%" : `${Math.round(x * 100)}%`);
const one = (x: number) => x.toFixed(1);

function Fav({ win }: { win: Record<Fam, number> }) {
  const top = FAMS.reduce((a, b) => (win[b] > win[a] ? b : a));
  return <span className={`nsw-chip nsw-${top}`}>{SHORT[top]} {pct(win[top])}</span>;
}

function SeatHistogram({ hist, majority, fam }: { hist: number[]; majority: number; fam: Fam }) {
  const w = 280, h = 64, max = Math.max(...hist), n = hist.length;
  const bw = w / n;
  return (
    <svg className="nsw-hist" viewBox={`0 0 ${w} ${h + 12}`} role="img" aria-label={`${LABEL[fam]} seat distribution`}>
      {hist.map((c, i) => c > 0 && (
        <rect key={i} x={i * bw} y={h - (c / max) * h} width={Math.max(bw - 0.4, 0.6)} height={(c / max) * h}
          className={i >= majority ? `nsw-fill-${fam}` : "nsw-fill-muted"} />
      ))}
      <line x1={majority * bw} x2={majority * bw} y1={0} y2={h} className="nsw-maj" />
      <text x={majority * bw + 3} y={10} className="nsw-hist-label">{majority} majority</text>
      {[0, 20, 40, 60, 80].map((t) => <text key={t} x={t * bw} y={h + 11} className="nsw-hist-axis">{t}</text>)}
    </svg>
  );
}

export default function Nsw2027() {
  const p = f.probabilities;
  const council = f.council;
  const districts = [...f.districts].sort((a, b) => a.name.localeCompare(b.name));
  return (
    <main className="nsw">
      <header className="nsw-head">
        <p className="eyebrow">NSW state election · 13 March 2027 · experimental forecast</p>
        <h1>NSW 2027 forecast</h1>
        <p className="nsw-meta">
          {f.frozen ? "Frozen final run" : "Run"} of {f.cutoff} · {f.polls_used} polls to {f.latest_poll} · {f.sims.toLocaleString("en-AU")} simulations ·
          nominations not yet published, so the ballot is assumed (see Method)
        </p>
      </header>

      <section className="nsw-kpis" aria-label="Headline probabilities">
        <div><b>{pct(p.alp_majority)}</b><span>Labor majority (47+)</span></div>
        <div><b>{pct(p.no_majority)}</b><span>No majority</span></div>
        <div><b>{pct(p.coalition_majority)}</b><span>Coalition majority</span></div>
        <div><b>{pct(p.alp_most_seats)}</b><span>Labor most seats</span></div>
        <div><b>{one(f.exhausted_pct_mean)}%</b><span>Ballots exhausted by final count (district mean)</span></div>
      </section>

      <section className="nsw-grid">
        <div>
          <h2>Legislative Assembly · 93 seats</h2>
          <table className="nsw-table">
            <thead><tr><th>Party</th><th>Vote</th><th>80% range</th><th>2023</th><th>Seats</th><th>80% range</th><th>Held</th></tr></thead>
            <tbody>
              {FAMS.map((k) => (
                <tr key={k}>
                  <th scope="row"><span className={`nsw-dot nsw-${k}`} />{LABEL[k]}</th>
                  <td>{one(f.statewide_pct[k].centre)}</td>
                  <td>{one(f.statewide_pct[k].p10)}–{one(f.statewide_pct[k].p90)}</td>
                  <td>{one(f.result_2023_pct[k])}</td>
                  <td><b>{one(f.seats_by_family[k].mean)}</b></td>
                  <td>{f.seats_by_family[k].p10}–{f.seats_by_family[k].p90}</td>
                  <td>{f.seats_held[k]}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="nsw-note">Vote is first preferences, %. Held = after the 2024–25 by-elections. Ranges are the 10th to 90th percentile of simulations.</p>
        </div>
        <div>
          <h2>Seat distributions</h2>
          {(["ALP", "LIB_NAT", "ONP"] as Fam[]).map((k) => (
            <figure key={k} className="nsw-fig">
              <figcaption>{LABEL[k]} seats</figcaption>
              <SeatHistogram hist={f.seat_histogram[k]} majority={f.majority} fam={k} />
            </figure>
          ))}
        </div>
      </section>

      <section>
        <h2>Run history · weekly, Mondays</h2>
        <table className="nsw-table nsw-compact">
          <thead>
            <tr>
              <th>Run</th><th className="nsw-num">Polls</th><th>Latest poll</th>
              {FAMS.map((k) => <th key={k} className="nsw-num">{SHORT[k]} vote</th>)}
              <th className="nsw-num">ALP seats</th><th className="nsw-num">ONP seats</th>
              <th className="nsw-num">ALP majority</th><th className="nsw-num">No majority</th>
            </tr>
          </thead>
          <tbody>
            {runs.map((r) => (
              <tr key={r.cutoff}>
                <th scope="row">{r.cutoff}</th><td className="nsw-num">{r.polls_used}</td><td>{r.latest_poll}</td>
                {FAMS.map((k) => <td key={k} className="nsw-num">{one(r.vote[k])}</td>)}
                <td className="nsw-num">{one(r.seats.ALP)}</td><td className="nsw-num">{one(r.seats.ONP)}</td>
                <td className="nsw-num">{pct(r.alp_majority)}</td><td className="nsw-num">{pct(r.no_majority)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="nsw-note">
          A run is added each Monday when its inputs have changed (new polls, data or model code). The final run is frozen on 12 March 2027,
          with a SHA-256 manifest of every input, and is not changed after.
        </p>
      </section>

      <section>
        <h2>Legislative Council · 21 of 42 seats</h2>
        <div className="nsw-grid">
          <table className="nsw-table">
            <thead><tr><th>Party</th><th>Seats won 2027</th><th>80% range</th><th>Continuing (2023)</th><th>Chamber of 42</th></tr></thead>
            <tbody>
              {FAMS.map((k) => (
                <tr key={k}>
                  <th scope="row"><span className={`nsw-dot nsw-${k}`} />{LABEL[k]}</th>
                  <td><b>{one(council.families[k].mean)}</b></td>
                  <td>{council.families[k].p10}–{council.families[k].p90}</td>
                  <td>{council.families[k].continuing}</td>
                  <td>{one(council.families[k].chamber_mean)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <table className="nsw-table">
            <thead><tr><th>Group (2023 field)</th><th>Vote</th><th>Seats</th><th>P(1+ seat)</th></tr></thead>
            <tbody>
              {council.groups.slice(0, 10).map((g) => (
                <tr key={g.name}>
                  <th scope="row"><span className={`nsw-dot nsw-${g.family}`} />{g.name.toLowerCase()}</th>
                  <td>{one(g.vote_pct)}</td><td>{g.seats_mean.toFixed(2)}</td><td>{pct(g.p_at_least_one)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="nsw-note">
          Quota is formal votes / 22. {pct(council.exhaustion)} of ballots released at each exclusion exhaust (NSWEC counts 2015–2023).
          Continuing members are counted by the ticket they were elected on in 2023; later changes of party are not tracked.
          Count check on actual first preferences: {council.backtest.map((b) => `${b.year} ${b.seats_correct}/21`).join(", ")} seats by group; party totals right every year.
        </p>
      </section>

      <section>
        <h2>Districts</h2>
        <div className="nsw-scroll">
          <table className="nsw-table nsw-districts">
            <thead>
              <tr>
                <th>District</th><th>Region</th><th>Held</th><th>Favourite</th>
                {FAMS.map((k) => <th key={k} className="nsw-num">{SHORT[k]} win</th>)}
                <th>Forecast first preferences (ALP / L/NP / ONP / GRN / IND+OTH)</th>
                <th>Likeliest final pair</th><th className="nsw-num">Exh.</th>
              </tr>
            </thead>
            <tbody>
              {districts.map((d) => {
                const fp = d.final_pairs[0];
                return (
                  <tr key={d.id}>
                    <th scope="row">{d.name}</th>
                    <td>{d.region}</td>
                    <td>{SHORT[d.incumbent]}</td>
                    <td><Fav win={d.win} /></td>
                    {FAMS.map((k) => <td key={k} className={`nsw-num ${d.win[k] >= 0.5 ? "nsw-lead" : ""}`}>{d.win[k] > 0 ? pct(d.win[k]) : "–"}</td>)}
                    <td className="nsw-bars">
                      {FAMS.map((k) => <span key={k} className={`nsw-bar nsw-${k}`} style={{ width: `${d.primary_pct[k]}%` }} title={`${LABEL[k]} ${d.primary_pct[k]}%`} />)}
                      <span className="nsw-bar-text">{FAMS.map((k) => Math.round(d.primary_pct[k])).join(" / ")}</span>
                    </td>
                    <td>{fp ? `${fp.pair.map((x) => SHORT[x]).join(" v ")} (${pct(fp.probability)})` : ""}</td>
                    <td className="nsw-num">{one(d.exhausted_pct)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      <section className="nsw-method">
        <h2>Method</h2>
        <ul>
          <li>Polls: recency-weighted average with pollster house effects and a damped trend; total polling error uses the widths chosen for VIC 2026 (Labor 2.3, Coalition 2.7, One Nation 3.0, Greens 2.0, Other 1.5 points).</li>
          <li>Districts: 2023 first preferences (Kiama: its 2025 by-election), swung in log-ratio terms with regional and district noise. The spread is the larger of the NSW 2019 and VIC 2010–2022 calibrations.</li>
          <li>Count: each candidate&rsquo;s ballots move with flows and per-party exhaustion fitted to every NSW Assembly count 2015–2023 (optional preferences).</li>
          <li>Council: Assembly vote turned into Council vote with the 2019/2023 Council-to-Assembly ratios, then a group-level count with fitted exhaustion.</li>
          {f.assumptions.map((a) => <li key={a}>{a}</li>)}
        </ul>
        <h3>Count-rule check on actual first preferences (Assembly)</h3>
        <table className="nsw-table nsw-compact">
          <thead><tr><th>Year</th><th>Blind</th><th>Winners right</th><th>2CP error (pts)</th><th>Exhausted error (pts)</th><th>Compulsory-count 2CP / exhausted error</th></tr></thead>
          <tbody>
            {f.count_check.map((c) => (
              <tr key={c.year}><th scope="row">{c.year}</th><td>{c.blind ? "yes" : "no"}</td><td>{pct(c.winner_accuracy)}</td><td>{c.tcp_mae}</td><td>{c.exhausted_mae}</td><td>{c.compulsory_tcp_mae} / {c.compulsory_exhausted_mae}</td></tr>
            ))}
          </tbody>
        </table>
        <p className="nsw-note">
          Sources: NSW Electoral Commission results 2015–2023 and 2024–25 by-elections (© State of New South Wales through the NSW Electoral Commission, CC BY 4.0);
          AEC federal preference flows; published voting-intention polls as listed in data/nsw/polls. Full-forecast backtests wait on 2015 and 2019 polls.
        </p>
      </section>
    </main>
  );
}
