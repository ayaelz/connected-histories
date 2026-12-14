/** The area whose history the "Here" lane tells: the present-day country around a point, sampled with grid points,
 *  and who held most of it (and the next largest part) on every border map. regionBox, samplePoints and holders are
 *  pure and tested. */
import { geoBounds, geoCentroid, geoContains, geoMercator, geoPath, geoArea } from "d3-geo";
import { PAL, PAL_START, drawPalestineOn, palestineCaption, palestineHit } from "./palestine.ts";
import { aheadWindow, changeDetail, changeTitle, changeWhen, changeWindow, changesInBox, nameAt, type Change } from "./changes.ts";
import { EARLIEST, PRESENT, formatYear, rulerColor, timeFrac, yearAtFrac } from "./model.ts";

export type Box = [number, number, number, number];
export type RegionData = {
  snaps: { year: number; features: any[] }[];
  geoOf: (f: any) => any;
  cs: any[]; csLast: number; csRule: (f: any, y: number) => string | null; rulerColors: Record<string, string>; land: any;
};

const PAL_VIEW: Box = [33.4, 29.3, 36.9, 33.7];

/** The area to show around a clicked point: the clicked territory's extent, padded, at least 8 x 6 degrees and at most
 *  60 x 40; the Israel and Palestinian territories detail view when the point lies inside it. */
export function regionBox(ll: [number, number], extent: Box | null): Box {
  const [x, y] = ll;
  if (x >= PAL.bbox[0] && x <= PAL.bbox[2] && y >= PAL.bbox[1] && y <= PAL.bbox[3]) return PAL_VIEW;
  let [w, s, e, n] = extent ?? [x - 4, y - 3, x + 4, y + 3];
  if (e < w) e += 360;                       // crosses the antimeridian
  const cx = (w + e) / 2, cy = (s + n) / 2;
  const dx = Math.min(60, Math.max(8, (e - w) * 1.35)), dy = Math.min(40, Math.max(6, (n - s) * 1.35));
  return [cx - dx / 2, Math.max(-85, cy - dy / 2), cx + dx / 2, Math.min(85, cy + dy / 2)];
}
export const boxOf = (geo: any): Box | null => {
  if (!geo || geoArea(geo) > 2 * Math.PI) return null;
  const [[w, s], [e, n]] = geoBounds(geo); return [w, s, e, n];
};
const boxGeo = (b: Box) => ({ type: "Polygon", coordinates: [[[b[0], b[1]], [b[0], b[3]], [b[2], b[3]], [b[2], b[1]], [b[0], b[1]]]] }) as any;
const overlaps = (a: Box, b: Box) => a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3];
const esc = (s: string) => s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]!));

export type Seg = { from: number; to: number; name: string | null; power: string | null; share: number; also: string | null };
export type Area = { name: string; pts: [number, number][]; present: boolean };

/** Points spread over a polygon on a regular grid (about 40 to 120), so a history covers the whole area rather than one
 *  point that may fall in a desert or a sea the old maps leave blank. */
export function samplePoints(geo: any, ll?: [number, number]): [number, number][] {
  const [[w, s], [e, n]] = geoBounds(geo);
  const east = e < w ? e + 360 : e;
  for (const k of [12, 24, 48]) {
    const pts: [number, number][] = [];
    for (let i = 0; i < k; i++) for (let j = 0; j < k; j++) {
      let x = w + ((i + 0.5) / k) * (east - w); const y = s + ((j + 0.5) / k) * (n - s);
      if (x > 180) x -= 360;
      if (geoContains(geo, [x, y])) pts.push([x, y]);
    }
    if (pts.length >= 30 || k === 48) { if (ll) pts.push(ll); return pts; }
  }
  return ll ? [ll] : [];
}

/** The area whose history is told: the present-day country around the point (CShapes, last year); a disc of about
 *  2 degrees at sea or where no country is recorded. */
export function areaFor(d: RegionData, ll: [number, number]): Area {
  const cy = d.csLast + 0.5;
  const u = d.cs.find((f) => f.s <= cy && cy < f.e && geoContains(f.g, ll));
  if (u) return { name: nameAt(u.n, cy), pts: samplePoints(u.g, ll), present: true };
  const pts: [number, number][] = [ll];
  for (let r = 0.7; r <= 2.1; r += 0.7) for (let a = 0; a < 12; a++) pts.push([ll[0] + r * Math.cos((a * Math.PI) / 6), ll[1] + r * Math.sin((a * Math.PI) / 6)]);
  return { name: `the area around ${ll[1].toFixed(1)}°, ${ll[0].toFixed(1)}°`, pts, present: false };
}

const boundsCache = new WeakMap<object, [[number, number], [number, number]]>();
const boundsOf = (g: any) => { let b = boundsCache.get(g); if (!b) { b = geoBounds(g) as any; boundsCache.set(g, b!); } return b!; };
const inBounds = (b: [[number, number], [number, number]], p: [number, number]) =>
  p[1] >= b[0][1] && p[1] <= b[1][1] && (b[0][0] <= b[1][0] ? p[0] >= b[0][0] && p[0] <= b[1][0] : p[0] >= b[0][0] || p[0] <= b[1][0]);

/** The territories covering the sample points, largest share first. */
export function holders<T>(items: T[], geo: (t: T) => any, pts: [number, number][]): { item: T; share: number }[] {
  const counts = new Map<T, number>();
  for (const it of items) {
    const g = geo(it); const b = boundsOf(g);
    let c = 0;
    for (const p of pts) if (inBounds(b, p) && geoContains(g, p)) c++;
    if (c) counts.set(it, c);
  }
  return [...counts].map(([item, c]) => ({ item, share: c / pts.length })).sort((x, y) => y.share - x.share);
}

/** Who held most of the area on each border map before 1886 and each CShapes year from 1886. The share is of the
 *  whole area, so a kingdom along the Nile that held a tenth of present-day Egypt shows as 10%. */
export const SECOND_MIN = 0.05;  // a second holder is shown when it covers at least 5% of the area
export function bandFor(d: RegionData, area: Area): [Seg[], Seg[]] {
  const lanes: [Seg[], Seg[]] = [[], []];
  const push = (lane: Seg[], year: number, name: string | null, power: string | null, share: number) => {
    const prev = lane[lane.length - 1];
    if (prev && prev.name === name && prev.power === power) { prev.share = Math.max(prev.share, share); return; }
    if (prev) prev.to = year;
    lane.push({ from: year, to: PRESENT, name, power, share, also: null });
  };
  const put = (year: number, h: { name: string; power: string | null; share: number }[]) => {
    push(lanes[0], year, h[0]?.name ?? null, h[0]?.power ?? null, h[0]?.share ?? 0);
    const b = h[1] && h[1].share >= SECOND_MIN ? h[1] : null;
    push(lanes[1], year, b?.name ?? null, b?.power ?? null, b?.share ?? 0);
  };
  for (const s of d.snaps) {
    if (s.year >= 1886) break;
    put(s.year, holders(s.features, (f) => d.geoOf(f), area.pts).map((x) => ({ name: x.item.name, power: x.item.subjecto ?? null, share: x.share })));
  }
  const starts = [...new Set(d.cs.map((f) => Math.max(1886, Math.floor(f.s))))].filter((y) => y >= 1886).sort((a, b) => a - b);
  for (const y of starts) {
    const cy = y + 0.5;
    put(y, holders(d.cs.filter((f) => f.s <= cy && cy < f.e), (f) => f.g, area.pts).map((x) => {
      const r = d.csRule(x.item, y), n = nameAt(x.item.n, cy);
      return { name: n, power: r ? `ruled by ${r[0].toUpperCase() + r.slice(1)}` : n, share: x.share };
    }));
  }
  return lanes;
}

