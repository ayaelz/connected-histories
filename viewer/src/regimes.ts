/** Political regime by state (data/regimes.json, from analysis/regimes.py): V-Dem's Regimes of the World categories as
 *  Our World in Data publishes them, the years each state changed category, and the coups, revolutions and civil wars
 *  Wikidata records in the same country in the same years. Pure, so it is tested. */
import regimesData from "../../data/regimes.json" with { type: "json" };

export type SameYears = { id: string; name: string; kind: string; year: number; links: number };
export type Shift = { entity: string; year: number; from: number; to: number; same_years: SameYears[] };
type Entity = { first: number; last: number; runs: [number, number][]; at?: [number, number] };
const D = regimesData as any;
export const REGIME_CATS = D.categories as string[];
export const ENTITIES = D.entities as Record<string, Entity>;
export const UNITS = D.units as Record<string, string[]>;
export const SHIFTS = D.shifts as Shift[];
export const REGIME_SOURCE = D.source as string;
export const REGIME_EVENTS_SOURCE = D.events_source as string;
export const REGIME_WINDOW = D.window as number;
// autocracies in warm tones, democracies in cool ones, darker at the ends of the scale
export const REGIME_COLOR = ["#7a1f2b", "#d9895b", "#7fb3d5", "#1f4e79"];
/** The last year Our World in Data has ratings for; a state still rated then keeps that rating in later years. */
export const REGIME_LAST = Math.max(...Object.values(D.entities as Record<string, Entity>).map((e) => e.last));
export const REGIME_SHORT = ["closed autocracy", "electoral autocracy", "electoral democracy", "liberal democracy"];

/** An entity's category in a year, or null outside its years. */
export function categoryOf(ent: string, y: number): number | null {
  const e = ENTITIES[ent]; if (!e || y < e.first || (y > e.last && e.last < REGIME_LAST)) return null;
  let c: number | null = null;
  for (const [y0, k] of e.runs) { if (y0 > y) break; c = k; }
  return c;
}
/** The regime of a CShapes unit in a year: the first entity joined to it that has a value. */
export function regimeOf(unit: string, y: number): { entity: string; cat: number } | null {
  for (const ent of UNITS[unit] ?? []) { const c = categoryOf(ent, y); if (c !== null) return { entity: ent, cat: c }; }
  return null;
}
/** Shifts in (lo, hi], largest move on the scale first. */
export const shiftsIn = (lo: number, hi: number) => SHIFTS.filter((s) => s.year > lo && s.year <= hi)
  .sort((a, b) => Math.abs(b.to - b.from) - Math.abs(a.to - a.from));
export const shiftsOf = (ent: string) => SHIFTS.filter((s) => s.entity === ent);
export const shiftText = (s: Shift) => `${s.entity}: ${REGIME_SHORT[s.from]} to ${REGIME_SHORT[s.to]}, ${s.year}`;
export const sameYearsText = (s: Shift) => s.same_years.length
  ? `Same years in this country (Wikidata): ${s.same_years.map((e) => `${e.name} (${e.kind}, ${e.year})`).join("; ")}. Listed for the same years; the data does not say they caused the change.`
  : `No coup, revolution or civil war recorded in Wikidata for ${s.entity} in ${s.year - REGIME_WINDOW} to ${s.year}.`;
/** Count of drawn entities in each category per year, for the time deck. */
export function regimeCounts(y0: number, y1: number, step = 1): { year: number; n: number[] }[] {
  const out: { year: number; n: number[] }[] = [];
  for (let y = y0; y <= y1; y += step) {
    const n = [0, 0, 0, 0];
    for (const ent of Object.keys(ENTITIES)) { const c = categoryOf(ent, y); if (c !== null) n[c]++; }
    out.push({ year: y, n });
  }
  return out;
}
