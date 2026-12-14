/** Disputed territories, genocides and UN human rights scrutiny (data/rights.json, from analysis/rights.py):
 *  what is in force in a year. Pure, so it is tested. */
import { PRESENT } from "./model.ts";
import rightsData from "../../data/rights.json" with { type: "json" };

export type Dispute = { name: string; note: string; start: number; end: number | null; basis: string; source: string; g: any };
export type Genocide = { id: string; name: string; start: number; end: number; at: [number, number]; at_basis: string; links: number; wikipedia: string | null; ongoing: boolean };
export type Mandate = { country: string; label: string; start: number; end: number; ongoing: boolean; mandate: string; source: string; basis: string };
export type Investigation = { start: number; end: number; ongoing: boolean; countries: string[]; name: string; source: string; basis: string };
const R = rightsData as any;
export const DISPUTES = R.disputes as Dispute[];
export const GENOCIDES = R.genocides as Genocide[];
export const MANDATES = R.un.mandates as Mandate[];
export const INVESTIGATIONS = R.un.investigations as Investigation[];
export const RIGHTS_SOURCES = R.sources as Record<string, string>;
export const GENOCIDE_NOTE = "Classified as genocide (or a kind of genocide) in Wikidata; recognition of several of these events as genocide is disputed.";

export const disputesAt = (y: number) => DISPUTES.filter((d) => d.start <= y && (d.end === null || y < d.end));

/** Genocides going on at any time in [lo, hi], most-documented first. */
export const genocidesIn = (lo: number, hi: number) => GENOCIDES.filter((g) => g.start <= hi && g.end >= lo).sort((a, b) => b.links - a.links);

const span = (s: number, e: number, on: boolean) => on ? `since ${s}` : s === e ? `${s}` : `${s} to ${e}`;
/** Countries under UN human rights scrutiny in a year: a country mandate or an investigation in force that year. */
export function unAt(y: number): Map<string, string[]> {
  const out = new Map<string, string[]>();
  const add = (c: string, t: string) => out.set(c, [...(out.get(c) ?? []), t]);
  for (const m of MANDATES) if (m.start <= y && (m.ongoing || y <= m.end)) add(m.country, `${m.mandate} on ${m.label}, ${span(m.start, m.end, m.ongoing)}`);
  for (const i of INVESTIGATIONS) if (i.start <= y && (i.ongoing || y <= i.end)) for (const c of i.countries) add(c, `${i.name} (${span(i.start, i.end, i.ongoing)})`);
  return out;
}
export const UN_SERIES: [number, number][] = (() => {
  const out: [number, number][] = [];
  for (let y = 1963; y <= PRESENT; y++) out.push([y, unAt(y).size]);
  return out;
})();
