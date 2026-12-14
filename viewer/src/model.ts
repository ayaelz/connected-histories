/** Pure view logic: no DOM, no WebGL. Unit tested in model.test.ts. */
import { hcl } from "d3-color";
import type { BorderFeature, HistEvent, Place, Polity, PolityRow, Snapshot, Verdict, VerifiedConnection } from "./types.ts";

/** The current year, so the map opens on today; data that stops earlier shows its latest year. */
export const PRESENT = Math.max(2026, new Date().getFullYear());
export const EARLIEST = -3000;

/** A place has "appeared" once the sweep year reaches its start year; undated places count as present. */
export function presentAt(p: Place, year: number): boolean {
  return p.start_year === null || p.start_year <= year;
}

export type Layer = "cultural" | "natural" | "mixed" | "other";
export function layerOf(p: Place): Layer {
  return p.category ?? "other";
}

export const LAYER_COLOR: Record<Layer, string> = {
  cultural: "#c8553d", natural: "#2a9d8f", mixed: "#6d597a", other: "#999999",
};

export const VERDICT_STYLE: Record<Verdict, { color: string; dashed: boolean; label: string }> = {
  supported: { color: "#2a9d8f", dashed: false, label: "Supported by sources" },
  uncertain: { color: "#e9a23b", dashed: true, label: "Uncertain" },
  unsupported: { color: "#9a948a", dashed: true, label: "No source support" },
  contradicted: { color: "#c8553d", dashed: true, label: "Contradicted by sources" },
};

export function formatYear(y: number | null): string {
  if (y === null) return "no date on record";
  return y < 0 ? `${-y} BCE` : `${y}`;
}

/** Connections touching a place, strongest verdict first. */
const RANK: Record<Verdict, number> = { supported: 0, uncertain: 1, unsupported: 2, contradicted: 3 };
export function linksFor(id: string, links: VerifiedConnection[]): VerifiedConnection[] {
  return links.filter((l) => l.source_id === id || l.target_id === id).sort((a, b) => RANK[a.verdict] - RANK[b.verdict]);
}

/** Case- and accent-insensitive search over name and country. */
export function search(places: Place[], q: string, limit = 12): Place[] {
  const norm = (s: string) => s.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase();
  const n = norm(q.trim());
  if (!n) return [];
  return places.filter((p) => norm(p.name).includes(n) || p.countries.some((c) => norm(c).includes(n))).slice(0, limit);
}

/** Latest snapshot at or before the year; null before the first. Snapshots must be sorted by year. */
export function snapshotFor<T extends { year: number }>(snaps: T[], year: number): T | null {
  let found: T | null = null;
  for (const s of snaps) { if (s.year <= year) found = s; else break; }
  return found;
}

/** Ray-casting point-in-polygon on a flat ring [lon, lat, lon, lat, ...]. Fine at border-map precision. */
export function inRing(ring: number[], lon: number, lat: number): boolean {
  let inside = false;
  for (let i = 0, j = ring.length - 2; i < ring.length; j = i, i += 2) {
    const [xi, yi, xj, yj] = [ring[i], ring[i + 1], ring[j], ring[j + 1]];
    if ((yi > lat) !== (yj > lat) && lon < ((xj - xi) * (lat - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

export function regionAt(snap: Snapshot | null, lat: number, lon: number): BorderFeature | null {
  if (!snap) return null;
  return snap.features.find((f) => f.rings.some((r) => inRing(r, lon, lat))) ?? null;
}

/** The place's polity row in force at the year (timelines list rows only where the polity changes). */
export function rulerAt(p: Place, year: number): PolityRow | null {
  let row: PolityRow | null = null;
  for (const r of p.polities) { if (r[0] <= year) row = r; else break; }
  return row && row[1] ? row : null;
}

/** Ids of sites under the same ruling power as `p` at the year. */
export function sameRulerIds(p: Place, places: Place[], year: number): Set<string> {
  const mine = rulerAt(p, year);
  const out = new Set<string>();
  if (!mine?.[2]) return out;
  for (const q of places) if (q.id !== p.id && rulerAt(q, year)?.[2] === mine[2]) out.add(q.id);
  return out;
}

/** Timeline of rulers for any point, by testing it against every snapshot. A row is kept when either the polity
 *  or the power ruling it changes, so "Egypt under the Ottoman Empire" and "Egypt under the United Kingdom" stay apart. */
export function timelineAt(snaps: Snapshot[], lat: number, lon: number):
  { year: number; name: string | null; power: string | null; precision: number | null }[] {
  const out: { year: number; name: string | null; power: string | null; precision: number | null }[] = [];
  for (const s of snaps) {
    const f = regionAt(s, lat, lon);
    const name = f ? f.name : null, power = f ? f.subjecto : null;
    const prev = out[out.length - 1];
    if (!prev || prev.name !== name || prev.power !== power) out.push({ year: s.year, name, power, precision: f?.precision ?? null });
  }
  return out;
}

/** "Egypt (under the Ottoman Empire)" when the ruling power differs from the polity's own name. */
export function polityLabel(name: string | null, power: string | null): string {
  if (!name) return "no mapped polity";
  return power && power !== name ? `${name} (under ${power})` : name;
}

export const PRECISION_LABEL: Record<number, string> = { 1: "approximate", 2: "moderately precise", 3: "set by international law" };

export interface Band { from: number; to: number; name: string | null; power: string | null; precision: number | null }

/** A site's polity rows as time bands; each lasts until the next change, the last until the present. */
export function bands(p: Place): Band[] {
  return p.polities.map((r, i) => ({ from: r[0], to: i + 1 < p.polities.length ? p.polities[i + 1][0] : PRESENT,
    name: r[1], power: r[2], precision: r[3] }));
}

/** Time spans in which both sites lay under the same ruling power, with the years shared. */
export function sharedSpans(a: Place, b: Place): { from: number; to: number; power: string }[] {
  const out: { from: number; to: number; power: string }[] = [];
  for (const x of bands(a)) for (const y of bands(b)) {
    if (!x.power || x.power !== y.power) continue;
    const from = Math.max(x.from, y.from), to = Math.min(x.to, y.to);
    if (to > from) out.push({ from, to, power: x.power });
  }
  return out.sort((m, n) => m.from - n.from);
}

export function distanceKm(a: Place, b: Place): number {
  if (a.lat === null || b.lat === null || a.lon === null || b.lon === null) return Infinity;
  const r = Math.PI / 180, dLat = (b.lat - a.lat) * r, dLon = (b.lon - a.lon) * r;
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(a.lat * r) * Math.cos(b.lat * r) * Math.sin(dLon / 2) ** 2;
  return 2 * 6371 * Math.asin(Math.sqrt(h));
}

/** Sites that shared the most rulers with the anchor. Close neighbours share nearly everything, which says little,
 *  so sites nearer than `minKm` are left out and the threads reach across distance. */
export function topSharers(anchor: Place, places: Place[], n = 6, minKm = 1000) {
  return places.filter((p) => p.id !== anchor.id && distanceKm(anchor, p) >= minKm)
    .map((p) => { const spans = sharedSpans(anchor, p); return { place: p, spans, years: spans.reduce((t, s) => t + s.to - s.from, 0), rulers: new Set(spans.map((s) => s.power)).size }; })
    .filter((x) => x.rulers > 0)
    .sort((x, y) => y.rulers - x.rulers || y.years - x.years || x.place.id.localeCompare(y.place.id))
    .slice(0, n);
}

/** Stable, saturated color per ruling power: a hash picks the hue, lightness and chroma stay fixed so no ruler shouts louder. */
export function rulerColor(power: string | null): string {
  if (!power) return "#e6e6e6";
  let h = 2166136261;
  for (const ch of power) h = Math.imul(h ^ ch.charCodeAt(0), 16777619) >>> 0;
  return hcl((h % 360), 62, 58).formatHex();
}

/** Piecewise time scale shared by the timeline and the constellation: recent centuries get more room. */
export const T_DOMAIN = [EARLIEST, -500, 500, 1500, 1800, 1900, PRESENT];
export const T_RANGE = [0, 0.12, 0.26, 0.46, 0.62, 0.76, 1];
/** Inverse of timeFrac. */
export function yearAtFrac(f: number) {
  let lo = EARLIEST, hi = PRESENT;
  for (let i = 0; i < 32; i++) { const m = (lo + hi) / 2; timeFrac(m) < f ? (lo = m) : (hi = m); }
  return Math.round(hi);
}
export function timeFrac(y: number): number {
  const c = Math.max(EARLIEST, Math.min(PRESENT, y));
  for (let i = 1; i < T_DOMAIN.length; i++) {
    if (c <= T_DOMAIN[i]) {
      const t = (c - T_DOMAIN[i - 1]) / (T_DOMAIN[i] - T_DOMAIN[i - 1]);
      return T_RANGE[i - 1] + t * (T_RANGE[i] - T_RANGE[i - 1]);
    }
  }
  return 1;
}

export interface Segment { power: string; name: string; from: number; to: number; a0: number; a1: number; color: string; precision: number | null }
export interface CNode { place: Place; angle: number; spans: { from: number; to: number; power: string }[]; rulers: number }
export interface CLink { seg: number; node: number; angle: number; power: string; primary: boolean }
export interface Constellation { segments: Segment[]; nodes: CNode[]; links: CLink[] }

/** Time as a circle: 3000 BCE at the top, running clockwise to today, with a gap so start and end do not touch. */
export const GAP = (16 * Math.PI) / 180;
export function timeAngle(y: number): number { return -Math.PI / 2 + GAP / 2 + timeFrac(y) * (2 * Math.PI - GAP); }

/** Layout for the constellation view: the anchor's rulers as arcs on a ring, connected sites around it,
 *  each placed at the time of its longest shared span and spread apart so labels do not collide. */
export function constellation(anchor: Place, places: Place[], n = 16, minKm = 800, minGap = 0.17): Constellation {
  const segments: Segment[] = bands(anchor).filter((b) => b.power).map((b) => ({
    power: b.power!, name: b.name!, from: b.from, to: b.to, a0: timeAngle(b.from), a1: timeAngle(b.to),
    color: rulerColor(b.power), precision: b.precision }));
  const nodes: CNode[] = topSharers(anchor, places, n, minKm).map((t) => {
    const longest = [...t.spans].sort((x, y) => (y.to - y.from) - (x.to - x.from))[0];
    return { place: t.place, spans: t.spans, rulers: t.rulers, angle: timeAngle((longest.from + longest.to) / 2) };
  });
  // spread nodes: sort by angle, then push neighbours apart a few times
  nodes.sort((x, y) => x.angle - y.angle);
  const lo = timeAngle(EARLIEST), hi = timeAngle(PRESENT);
  for (let iter = 0; iter < 60; iter++) {
    let moved = false;
    for (let i = 1; i < nodes.length; i++) {
      const d = nodes[i].angle - nodes[i - 1].angle;
      if (d < minGap) { const push = (minGap - d) / 2; nodes[i - 1].angle -= push; nodes[i].angle += push; moved = true; }
    }
    for (const nd of nodes) nd.angle = Math.max(lo, Math.min(hi, nd.angle));
    if (!moved) break;
  }
  const links: CLink[] = [];
  nodes.forEach((nd, ni) => {
    // the longest shared span is the node's primary thread; the others appear when the node is in focus
    const longest = [...nd.spans].sort((x, y) => (y.to - y.from) - (x.to - x.from))[0];
    nd.spans.forEach((sp) => {
      const mid = (sp.from + sp.to) / 2;
      const si = segments.findIndex((s) => s.power === sp.power && s.from <= mid && mid <= s.to);
      if (si >= 0) links.push({ seg: si, node: ni, angle: timeAngle(mid), power: sp.power, primary: sp === longest });
    });
  });
  return { segments, nodes, links };
}

export function sentenceFor(anchor: Place, c: Constellation): string {
  const rulers = new Set(c.segments.map((s) => s.power)).size;
  if (!c.nodes.length) return `${anchor.name} lived under ${rulers} mapped rulers.`;
  const top = [...c.nodes].sort((x, y) => y.rulers - x.rulers)[0];
  return `${short(anchor.name)} lived under ${rulers} mapped rulers. It shared ${top.rulers} of them with ${short(top.place.name)}.`;
}
export function short(name: string): string { return name.split(/[,–(:]/)[0].trim(); }

/** Events and state changes around a year: what happened (wars, sieges, treaties) and which states rose or fell.
 *  `window` is in years either side; results are ordered by importance (number of Wikipedia editions). */
export function aroundYear(events: HistEvent[], year: number, window = 50, n = 8) {
  const near = (y: number | null) => y !== null && Math.abs(y - year) <= window;
  const happened = events.filter((e) => e.kind === "event" && (near(e.from) || (e.to !== null && e.from <= year && year <= e.to)));
  const rose = events.filter((e) => e.kind === "state" && near(e.from));
  const fell = events.filter((e) => e.kind === "state" && near(e.to));
  const top = (xs: HistEvent[]) => [...xs].sort((a, b) => b.links - a.links).slice(0, n);
  return { happened: top(happened), rose: top(rose), fell: top(fell) };
}

/** Events with a location within `km` of a place, ordered by time. */
export function eventsNear(events: HistEvent[], p: Place, km = 400): HistEvent[] {
  return events.filter((e) => e.lat !== null && e.lon !== null && distanceKm(p, { lat: e.lat, lon: e.lon } as Place) <= km)
    .sort((a, b) => a.from - b.from);
}

/** Living heritage elements inscribed by more than one country that include at least one of `countries`. */
export function sharedAcrossBorders(living: Place[], countries: string[]): Place[] {
  return living.filter((x) => x.countries.length > 1 && x.countries.some((c) => countries.includes(c)))
    .sort((a, b) => b.countries.length - a.countries.length || a.name.localeCompare(b.name));
}

/** Living heritage two places share: elements listed for a country of each, where the two countries differ. */
export function sharedLiving(living: Place[], a: string[], b: string[]): Place[] {
  return living.filter((x) => x.countries.some((c) => a.includes(c)) && x.countries.some((c) => b.includes(c) && !a.includes(c)));
}

/** Pairs of countries (ISO numeric codes) that share living heritage, with how many elements each pair shares. */
export function traditionPairs(living: Place[]): Map<string, number> {
  const m = new Map<string, number>();
  for (const x of living) {
    const iso = [...new Set(x.country_iso ?? [])].sort();
    for (let i = 0; i < iso.length; i++) for (let j = i + 1; j < iso.length; j++) {
      const k = `${iso[i]}-${iso[j]}`; m.set(k, (m.get(k) ?? 0) + 1);
    }
  }
  return m;
}

/** Events with a location that fell inside a polity while it existed, judged against the border map in force at the time. */
export function eventsInside(events: HistEvent[], snaps: Snapshot[], pol: Polity): HistEvent[] {
  return events.filter((e) => {
    if (e.lat === null || e.lon === null || e.from < pol.first - 50 || e.from > pol.last + 100) return false;
    const f = regionAt(snapshotFor(snaps, e.from), e.lat, e.lon);
    return f?.key === pol.key;
  }).sort((a, b) => a.from - b.from);
}

/** Area of a polity at a year, from its series (the latest map at or before the year); null when it is not on that map. */
export function areaAt(pol: Polity, snaps: Snapshot[], year: number): number | null {
  const s = snapshotFor(snaps, year);
  if (!s) return null;
  const row = pol.series.find((r) => r[0] === s.year);
  return row ? row[1] : null;
}
