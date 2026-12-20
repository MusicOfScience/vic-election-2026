import assert from "node:assert/strict";
import test from "node:test";

async function render(path) {
  const workerUrl = new URL("../dist/server/index.js", import.meta.url);
  workerUrl.searchParams.set("test", `${process.pid}-${Date.now()}`);
  const { default: worker } = await import(workerUrl.href);

  const response = await worker.fetch(
    new Request(`http://localhost${path}`, {
      headers: { accept: "text/html" },
    }),
    {
      ASSETS: {
        fetch: async () => new Response("Not found", { status: 404 }),
      },
    },
    {
      waitUntil() {},
      passThroughOnException() {},
    },
  );

  return response;
}

test("renders the election index with the frozen Victorian forecast linked", async () => {
  const response = await render("/");
  assert.equal(response.status, 200);
  const html = await response.text();
  assert.match(html, /<title>Election forecasts<\/title>/);
  assert.match(html, /aria-label="Elections"/);
  assert.match(html, /data-election="vic-2026"/);
  assert.match(html, /href="\/vic\/2026\/?"/);
  assert.match(html, /data-election="nsw-2027"/);
  assert.match(html, /13 Mar 2027/);
  assert.match(html, /data-election="federal-next"/);
  assert.match(html, /Not yet set/);
});

test("renders the NSW 2027 forecast with both houses and every district", async () => {
  const response = await render("/nsw/2027");
  assert.equal(response.status, 200);
  const html = await response.text();
  assert.match(html, /<title>NSW Election Forecast 2027<\/title>/);
  assert.match(html, /Legislative Assembly · 93 seats/);
  assert.match(html, /Legislative Council · 21 of 42 seats/);
  assert.match(html, /Labor majority \(47\+\)/);
  assert.match(html, /Wagga Wagga/);
  assert.match(html, /Kiama/);
  assert.match(html, /aria-label="Elections"/);
});

test("renders the federal forecast with both chambers and every division", async () => {
  const response = await render("/federal/next");
  assert.equal(response.status, 200);
  const html = await response.text();
  assert.match(html, /<title>Australian Federal Election Forecast \(next election\)<\/title>/);
  assert.match(html, /House of Representatives · 150 seats/);
  assert.match(html, /Senate · 40 of 76 seats/);
  assert.match(html, /Hunter/);
  assert.match(html, /Lingiari/);
  assert.match(html, /aria-label="Elections"/);
});

test("renders the joint experimental forecast dashboard", async () => {
  const response = await render("/vic/2026");
  assert.equal(response.status, 200);
  assert.match(
    response.headers.get("content-type") ?? "",
    /^text\/html\b/i,
  );
  const html = await response.text();
  assert.match(html, /<title>Victorian Election Forecast 2026<\/title>/);
  assert.match(html, /A forecast you can interrogate/);
  assert.match(html, /Coalition near the Assembly majority threshold/);
  assert.match(html, /Limits of the Assembly estimates/);
  assert.match(html, /5,000[^<]*<!-- -->?[^<]*whole-election simulations/i);
  assert.match(html, /Experimental forecast/i);
  assert.match(html, /What this forecast is saying/i);
  assert.match(html, /How to read the forecast/i);
  assert.match(html, /88 electorates/i);
  assert.match(html, /Every seat, at a glance/i);
  assert.match(html, /Top three on first preferences/i);
  assert.match(html, /Labor–Coalition two-party preferred/i);
  assert.match(html, /See polling inputs/i);
  assert.match(html, /Middle 80% of simulated totals/i);
  const seatIds = [...html.matchAll(/data-seat="([^"]+)"/g)].map((match) => match[1]);
  assert.equal(seatIds.length, 88);
  assert.equal(new Set(seatIds).size, 88);
  assert.match(html, /Final pre-election experimental forecast/);
  assert.match(html, /Campaign update/);
  assert.match(html, /Latest statewide poll reviewed/);
  assert.match(html, /Latest statewide poll used/);
  assert.match(html, /Website compiled/);
  assert.match(html, /Where the count could turn/i);
  assert.match(html, /Three ways a seat becomes a hotspot/i);
  assert.match(html, /Swing history/i);
  assert.match(html, /Data &amp; sources/i);
  assert.match(html, /Skip to forecast navigation/i);
  assert.match(html, /aria-label="Forecast sections"/i);
  assert.match(html, /Party colour key/i);
  assert.match(html, /15 Nov 2026/i);
});
