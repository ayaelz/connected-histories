/** Rule by powers outside COLDAT's 8 (data/imperial.json, from analysis/imperial.py): dependencies from the CShapes
 *  status and owner of each unit, and countries ICOW records as ruled by the Ottoman Empire, Russia and the Soviet
 *  Union, Japan or the United States, in the years the yearly borders put them inside that power. Pure, so it is tested. */
import data from "../../data/imperial.json" with { type: "json" };

export type Span = { kind: "dependency" | "within"; country: string; gw: number; ruler: number; ruler_name: string; status: string; start: number; end: number; source: string };
export type IcowRow = { country: string; gw: number; ruler: number; ruler_name: string; independence: number | null; colonial_ruler: boolean; notes: string };
const D = data as any;
export const SPANS = D.spans as Span[];
export const ICOW = D.icow as IcowRow[];
export const IMPERIAL_SOURCES = D.sources as { icow: string; cshapes: string };
export const IMPERIAL_COLOR: Record<string, string> = { "640": "#8e5c2c", "365": "#7b2d8e", "740": "#d6336c", "2": "#1b4f8a" };
export const OTHER_COLOR = "#5f6b73";
export const imperialColor = (ruler: number) => IMPERIAL_COLOR[String(ruler)] ?? OTHER_COLOR;
export const RULER_NAMES = D.rulers as Record<string, string>;

/** Spans in force in a year (start inclusive, end exclusive, as the yearly borders count them). */
export const spansAt = (y: number) => SPANS.filter((s) => s.start <= y + 0.5 && y + 0.5 < s.end);
const yr = (v: number) => Math.floor(v);
export const spanYears = (s: Span) => `${yr(s.start)} to ${s.end >= 2019.99 ? "2019 (latest borders)" : yr(s.kind === "within" ? s.end - 1 : s.end)}`;
export function spanText(s: Span): string {
  return s.kind === "dependency"
    ? `${s.country}: ${s.status} of ${s.ruler_name}, ${spanYears(s)} (CShapes)`
    : `${s.country}: inside the borders of ${s.ruler_name}, ${spanYears(s)} (ruler from ICOW, years from the CShapes borders)`;
}
/** ICOW's record for a country (by Gleditsch and Ward code), as plain lines: who ruled it and when that ended. */
export function icowLines(gw: number): string[] {
  return ICOW.filter((r) => r.gw === gw).map((r) => r.independence
    ? `Ruled by ${r.ruler_name} until ${r.independence} (ICOW, independence date)`
    : `ICOW names ${r.ruler_name} as an earlier ruler; it gives no dates for that rule`);
}
/** Territories under each ruler per year, for the time deck. */
export function imperialCounts(y0: number, y1: number, step = 2): { year: number; n: number }[] {
  const out: { year: number; n: number }[] = [];
  for (let y = y0; y <= y1; y += step) out.push({ year: y, n: spansAt(y).length });
  return out;
}
