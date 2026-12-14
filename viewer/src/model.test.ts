import { test } from "node:test";
import assert from "node:assert/strict";
import { traditionPairs, eventsInside, areaAt, sharedAcrossBorders, sharedLiving, aroundYear, eventsNear, polityLabel, constellation, timeAngle, timeFrac, short, linksFor, presentAt, search, formatYear, layerOf, snapshotFor, inRing, regionAt, rulerAt, sameRulerIds, timelineAt, bands, sharedSpans, topSharers, rulerColor, PRESENT } from "./model.ts";
import type { Place, Snapshot, VerifiedConnection } from "./types.ts";

const p = (o: Partial<Place>): Place => ({ id: "x", kind: "world_heritage", name: "X", countries: ["Spain"], lat: 0, lon: 0,
  inscribed_year: null, criteria: [], category: "cultural", start_year: null, start_year_source: null, wikidata: null,
  unesco_url: null, wikipedia: null, polities: [], former_states: [], ...o });

test("presentAt treats undated places as present", () => {
  assert.equal(presentAt(p({ start_year: 1500 }), 1400), false);
  assert.equal(presentAt(p({ start_year: 1500 }), 1500), true);
  assert.equal(presentAt(p({}), -3000), true);
});

test("layers and years", () => {
  assert.equal(layerOf(p({ category: null })), "other");
  assert.equal(formatYear(-480), "480 BCE");
  assert.equal(formatYear(null), "no date on record");
});

test("linksFor sorts supported first", () => {
  const l = (v: VerifiedConnection["verdict"], s = "x", t = "y"): VerifiedConnection =>
    ({ source_id: s, target_id: t, theme: "", summary: "", verdict: v, results: [] });
  assert.deepEqual(linksFor("x", [l("contradicted"), l("supported"), l("supported", "a", "b")]).map((x) => x.verdict),
    ["supported", "contradicted"]);
});

test("search ignores accents and case and matches countries", () => {
  const ps = [p({ id: "a", name: "Alhambra, Generalife and Albayzín" }), p({ id: "b", name: "Petra", countries: ["Jordan"] })];
  assert.deepEqual(search(ps, "albayzin").map((x) => x.id), ["a"]);
  assert.deepEqual(search(ps, "jord").map((x) => x.id), ["b"]);
  assert.deepEqual(search(ps, "  "), []);
});

const square = (x0: number, y0: number, x1: number, y1: number) => [x0, y0, x1, y0, x1, y1, x0, y1, x0, y0];
const snaps: Snapshot[] = [
  { year: -500, features: [{ name: "Achaemenid Empire", key: "Achaemenid Empire", subjecto: "Achaemenid Empire", precision: 1, rings: [square(40, 20, 70, 45)] }] },
  { year: 1920, features: [{ name: "USSR", key: "USSR", subjecto: "USSR", precision: 3, rings: [square(50, 35, 70, 60)] }] },
  { year: 1994, features: [{ name: "Uzbekistan", key: "Uzbekistan", subjecto: "Uzbekistan", precision: 3, rings: [square(55, 37, 73, 46)] }] },
];

test("snapshotFor picks the latest snapshot at or before the year", () => {
  assert.equal(snapshotFor(snaps, -600), null);
  assert.equal(snapshotFor(snaps, 1960)?.year, 1920);
  assert.equal(snapshotFor(snaps, 2026)?.year, 1994);
});

test("regionAt and inRing find the containing polygon", () => {
  assert.equal(inRing(square(0, 0, 10, 10), 5, 5), true);
  assert.equal(inRing(square(0, 0, 10, 10), 15, 5), false);
  assert.equal(regionAt(snaps[0], 39.8, 64.4)?.name, "Achaemenid Empire");
  assert.equal(regionAt(snaps[2], 30, 52), null);
});

test("timelineAt merges repeats and keeps gaps", () => {
  assert.deepEqual(timelineAt(snaps, 39.8, 64.4).map((t) => t.name), ["Achaemenid Empire", "USSR", "Uzbekistan"]);
  assert.deepEqual(timelineAt(snaps, 30, 45).map((t) => t.name), ["Achaemenid Empire", null]);
});

test("rulers carry forward and same-ruler sets exclude the place itself", () => {
  const a = p({ id: "a", polities: [[-500, "Achaemenid Empire", "Achaemenid Empire", 1], [1920, "USSR", "USSR", 3]] });
  const b = p({ id: "b", polities: [[-500, "Achaemenid Empire", "Achaemenid Empire", 1], [1920, "Persia", "Persia", 3]] });
  assert.equal(rulerAt(a, 1960)?.[1], "USSR");
  assert.equal(rulerAt(a, -600), null);
  assert.deepEqual([...sameRulerIds(a, [a, b], -400)], ["b"]);
  assert.deepEqual([...sameRulerIds(a, [a, b], 1960)], []);
});

test("bands run to the next change and the last one to the present", () => {
  const x = p({ polities: [[-500, "A", "A", 1], [800, "B", "B", 1]] });
  assert.deepEqual(bands(x).map((b) => [b.from, b.to]), [[-500, 800], [800, PRESENT]]);
});

test("sharedSpans and topSharers measure shared rule", () => {
  const a = p({ id: "a", polities: [[-500, "Achaemenid", "Achaemenid", 1], [-300, "Seleucid", "Seleucid", 1], [800, "Abbasid", "Abbasid", 1], [900, "Samanid", "Samanid", 1]] });
  const b = p({ id: "b", polities: [[-500, "Achaemenid", "Achaemenid", 1], [-323, "Alexander", "Alexander", 1], [700, "Abbasid", "Abbasid", 1], [1000, "Buyid", "Buyid", 1]] });
  const c = p({ id: "c", polities: [[-500, "Achaemenid", "Achaemenid", 1], [-400, "Other", "Other", 1]] });
  assert.deepEqual(sharedSpans(a, b), [{ from: -500, to: -323, power: "Achaemenid" }, { from: 800, to: 900, power: "Abbasid" }]);
  const top = topSharers(a, [a, b, c], 6, 0);
  assert.deepEqual(top.map((t) => [t.place.id, t.rulers]), [["b", 2], ["c", 1]]);
});

test("ruler colors are stable and empty rule is neutral", () => {
  assert.equal(rulerColor("Abbasid Caliphate"), rulerColor("Abbasid Caliphate"));
  assert.equal(rulerColor(null), "#e6e6e6");
  assert.notEqual(rulerColor("Abbasid Caliphate"), rulerColor("Roman Empire"));
});

test("topSharers leaves out close neighbours", () => {
  const a = p({ id: "a", lat: 39.77, lon: 64.42, polities: [[-500, "X", "X", 1]] });
  const near = p({ id: "near", lat: 39.65, lon: 66.96, polities: [[-500, "X", "X", 1]] });  // about 220 km
  const far = p({ id: "far", lat: 29.93, lon: 52.89, polities: [[-500, "X", "X", 1]] });    // about 1,500 km
  assert.deepEqual(topSharers(a, [a, near, far]).map((t) => t.place.id), ["far"]);
});

test("time scale and circle run from the top, clockwise, leaving a gap", () => {
  assert.equal(timeFrac(-3000), 0); assert.equal(timeFrac(2026), 1); assert.equal(timeFrac(-500), 0.12); assert.equal(timeFrac(1900), 0.76);
  assert.ok(timeAngle(-3000) > -Math.PI / 2 && timeAngle(2026) < 1.5 * Math.PI);
  assert.ok(timeAngle(0) < timeAngle(1000));
});

test("constellation links each shared span to the anchor's matching ruler arc", () => {
  const a = p({ id: "a", lat: 39.8, lon: 64.4, polities: [[-500, "Achaemenid", "Achaemenid", 1], [-323, "Alexander", "Alexander", 1], [800, "Abbasid", "Abbasid", 1], [900, "Samanid", "Samanid", 1]] });
  const b = p({ id: "b", lat: 29.9, lon: 52.9, polities: [[-500, "Achaemenid", "Achaemenid", 1], [-300, "Seleucid", "Seleucid", 1], [800, "Abbasid", "Abbasid", 1], [900, "Saffarids", "Saffarids", 1]] });
  const c = constellation(a, [a, b]);
  assert.deepEqual(c.segments.map((s) => s.power), ["Achaemenid", "Alexander", "Abbasid", "Samanid"]);
  assert.equal(c.nodes.length, 1);
  assert.deepEqual(c.links.map((l) => c.segments[l.seg].power), ["Achaemenid", "Abbasid"]);
  assert.deepEqual(c.links.map((l) => l.primary), [true, false]);  // Achaemenid span (177 years) is longer
});

test("constellation spreads crowded nodes apart", () => {
  const a = p({ id: "a", lat: 0, lon: 0, polities: [[-500, "X", "X", 1]] });
  const others = [1, 2, 3, 4].map((i) => p({ id: `o${i}`, lat: 0, lon: 20 + i, polities: [[-500, "X", "X", 1]] }));
  const c = constellation(a, [a, ...others], 18, 0, 0.2);
  const angles = c.nodes.map((n) => n.angle).sort((x, y) => x - y);
  for (let i = 1; i < angles.length; i++) assert.ok(angles[i] - angles[i - 1] > 0.19);
});

test("short names drop subtitles", () => {
  assert.equal(short("Samarkand – Crossroad of Cultures"), "Samarkand");
  assert.equal(short("Alhambra, Generalife and Albayzín, Granada"), "Alhambra");
});

test("timelineAt keeps a change of ruling power even when the polity name stays", () => {
  const sq = [30, 20, 35, 20, 35, 32, 30, 32, 30, 20];
  const s: Snapshot[] = [
    { year: 1878, features: [{ name: "Egypt", key: "Egypt", subjecto: "Ottoman Empire", precision: 3, rings: [sq] }] },
    { year: 1900, features: [{ name: "Egypt", key: "Egypt", subjecto: "Egypt", precision: 3, rings: [sq] }] },
    { year: 1914, features: [{ name: "Egypt", key: "Egypt", subjecto: "United Kingdom", precision: 3, rings: [sq] }] },
  ];
  assert.deepEqual(timelineAt(s, 26, 32).map((t) => polityLabel(t.name, t.power)),
    ["Egypt (under Ottoman Empire)", "Egypt", "Egypt (under United Kingdom)"]);
});

test("aroundYear splits events from rises and falls and ranks by importance", () => {
  const E = [
    { id: "1", kind: "state", name: "Western Roman Empire", type: "state", from: 395, to: 476, lat: null, lon: null, links: 90, wikipedia: null },
    { id: "2", kind: "state", name: "Ostrogothic Kingdom", type: "state", from: 493, to: 553, lat: null, lon: null, links: 40, wikipedia: null },
    { id: "3", kind: "event", name: "Battle of Adrianople", type: "battle", from: 378, to: null, lat: 41.8, lon: 26.6, links: 52, wikipedia: null },
    { id: "4", kind: "event", name: "Hundred Years' War", type: "war", from: 1337, to: 1453, lat: null, lon: null, links: 128, wikipedia: null },
  ] as any;
  const r = aroundYear(E, 476, 50);
  assert.deepEqual(r.fell.map((e: any) => e.name), ["Western Roman Empire"]);
  assert.deepEqual(r.rose.map((e: any) => e.name), ["Ostrogothic Kingdom"]);
  assert.deepEqual(aroundYear(E, 1400, 10).happened.map((e: any) => e.name), ["Hundred Years' War"]);  // ongoing war counts
  const istanbul = p({ lat: 41.0, lon: 29.0 });
  assert.deepEqual(eventsNear(E, istanbul, 400).map((e: any) => e.name), ["Battle of Adrianople"]);
});

test("living heritage shared across borders", () => {
  const L = [
    p({ id: "n", kind: "intangible", name: "Nowruz", countries: ["Iran", "Uzbekistan", "Turkey"], lat: null, lon: null }),
    p({ id: "s", kind: "intangible", name: "shashmaqam", countries: ["Uzbekistan", "Tajikistan"], lat: null, lon: null }),
    p({ id: "k", kind: "intangible", name: "katta ashula", countries: ["Uzbekistan"], lat: null, lon: null }),
  ];
  assert.deepEqual(sharedAcrossBorders(L, ["Uzbekistan"]).map((x) => x.id), ["n", "s"]);
  assert.deepEqual(sharedLiving(L, ["Uzbekistan"], ["Iran"]).map((x) => x.id), ["n"]);
  assert.deepEqual(sharedLiving(L, ["Uzbekistan"], ["Uzbekistan"]), []);  // same country is not "across borders"
});

test("tradition pairs count shared elements per country pair", () => {
  const L = [p({ kind: "intangible", country_iso: ["364", "860", "792"] } as any), p({ kind: "intangible", country_iso: ["860", "364"] } as any)];
  const m = traditionPairs(L);
  assert.equal(m.get("364-860"), 2); assert.equal(m.get("364-792"), 1); assert.equal(m.get("792-860"), 1);
});

test("events inside a polity are judged against the map of their own time", () => {
  const sq = [10, 40, 20, 40, 20, 50, 10, 50, 10, 40];
  const S: Snapshot[] = [{ year: 100, features: [{ name: "Roman Empire", key: "Rome", subjecto: "Roman Empire", precision: 1, rings: [sq] }] },
    { year: 500, features: [{ name: "Ostrogoths", key: "Ostrogoths", subjecto: "Ostrogoths", precision: 1, rings: [sq] }] }];
  const pol = { key: "Rome", names: ["Roman Empire"], first: 100, last: 100, series: [[100, 4000000]], centroids: {}, before: [], after: [] } as any;
  const E = [{ id: "a", kind: "event", name: "inside", type: "battle", from: 150, to: null, lat: 45, lon: 15, links: 1, wikipedia: null },
             { id: "b", kind: "event", name: "later", type: "battle", from: 520, to: null, lat: 45, lon: 15, links: 1, wikipedia: null }] as any;
  assert.deepEqual(eventsInside(E, S, pol).map((e) => e.name), ["inside"]);
  assert.equal(areaAt(pol, S, 300), 4000000); assert.equal(areaAt(pol, S, 600), null);
});
