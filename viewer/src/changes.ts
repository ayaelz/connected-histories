/** Border changes (data/changes.json, from analysis/changes.py): which ones fall in a stretch of time or in a region,
 *  and how to say them. Pure, so it is tested. */
import changesData from "../../data/changes.json" with { type: "json" };
import { formatYear } from "./model.ts";

export type ChangeEvent = { name: string; type: string; from: number; to: number | null; wikipedia?: string };
export type Change = {
  id: string; y0: number; y1: number; dated: boolean; kind: "split" | "merged" | "became" | "redrawn" | "independence";
  from: string[]; to: string[]; ruler?: string; at: [number, number]; km2: number; source: string; note?: string; events: ChangeEvent[];
};
export const CHANGES = (changesData as any).changes as Change[];
export const CS_FROM = 1886;

/** The stretch of time the markers cover for a year: the ten years before it once yearly borders exist (1886),
 *  and before that the time since the previous border map. */
export function changeWindow(year: number, mapYears: number[]): [number, number] {
  if (year >= CS_FROM) return [year - 10, year];
  let prev = mapYears[0];
  for (const y of mapYears) { if (y < year) prev = y; else break; }
  return [Math.min(prev, year - 1), year];
}

/** The stretch of time ahead whose changes are shown as coming: five years from 1886, the time to the next border map before. */
export function aheadWindow(year: number, mapYears: number[]): [number, number] {
  if (year >= CS_FROM) return [year, year + 5];
  const next = mapYears.find((y) => y > year) ?? year + 50;
  return [year, Math.min(next, CS_FROM)];
}

/** Changes completed in (lo, hi], largest first. */
export function changesIn(lo: number, hi: number): Change[] {
  return CHANGES.filter((c) => c.y1 > lo && c.y1 <= hi).sort((a, b) => b.km2 - a.km2);
}

/** Changes located inside a box [west, south, east, north], in order of time. */
export function changesInBox(b: [number, number, number, number]): Change[] {
  return CHANGES.filter((c) => c.at[0] >= b[0] && c.at[0] <= b[2] && c.at[1] >= b[1] && c.at[1] <= b[3]).sort((a, b2) => a.y1 - b2.y1);
}

/** CShapes names a unit by its present-day name with an older one in brackets ("Turkey (Ottoman Empire)"). Show the
 *  name that fits the year. */
const ERA: Record<string, (y: number) => string> = {
  "Russia (Soviet Union)": (y) => (y < 1922 ? "Russia" : y < 1992 ? "Soviet Union" : "Russia"),
  "Turkey (Ottoman Empire)": (y) => (y < 1923 ? "Ottoman Empire" : "Turkey"),
  "Germany (Prussia)": () => "Germany",
  "Yemen (Arab Republic of Yemen)": (y) => (y < 1990.4 ? "North Yemen" : "Yemen"),
  "Yemen, People's Republic of": () => "South Yemen",
  "Korea, People's Republic of": () => "North Korea",
  "Korea, Republic of": () => "South Korea",
  // CShapes names colonies by the present-day country; the best-known earlier names
  "Zambia": (y) => (y < 1964.8 ? "Northern Rhodesia" : "Zambia"),
  "Zimbabwe (Rhodesia)": (y) => (y < 1980.3 ? "Southern Rhodesia" : "Zimbabwe"),
  "Ghana": (y) => (y < 1957.2 ? "Gold Coast" : "Ghana"),
  "Burkina Faso (Upper Volta)": (y) => (y < 1984.6 ? "Upper Volta" : "Burkina Faso"),
  "Myanmar (Burma)": (y) => (y < 1989.5 ? "Burma" : "Myanmar"),
  "Sri Lanka (Ceylon)": (y) => (y < 1972.4 ? "Ceylon" : "Sri Lanka"),
};
export function nameAt(n: string, y: number): string {
  return ERA[n] ? ERA[n](y) : n.replace(/\s*\(.*\)\s*$/, "");
}

const ADJ: Record<string, string> = { Britain: "British", France: "French", Spain: "Spanish", Portugal: "Portuguese", Netherlands: "Dutch",
  Belgium: "Belgian", Germany: "German", Italy: "Italian" };
const list = (xs: string[]) => xs.length <= 1 ? xs.join("") : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`;

/** One line: what changed. */
export function changeTitle(c: Change, maxNames = 99): string {
  const y = c.y1 - 0.01;
  const short = (xs: string[], at = y) => { const n = xs.map((x) => nameAt(x, at)); return n.length > maxNames ? [...n.slice(0, maxNames), `${n.length - maxNames} more`] : n; };
  const stay = short(c.to.filter((n) => c.from.includes(n)));
  const fresh = short(c.to.filter((n) => !c.from.includes(n)));
  const gone = short(c.from.filter((n) => !c.to.includes(n)));
  c = { ...c, from: short(c.from), to: short(c.to, c.y1 + 0.01) };
  switch (c.kind) {
    case "independence": return `${c.to[0]}: ${ADJ[c.ruler ?? ""] ?? c.ruler} rule ends`;
    case "became": return `${c.from[0]} becomes ${c.to[0]}`;
    case "split": return stay.length ? `${list(fresh)} ${fresh.length > 1 ? "split" : "splits"} from ${stay[0]}` : `${c.from[0]} splits into ${list(c.to)}`;
    case "merged": return stay.length ? `${list(gone)} ${gone.length > 1 ? "become" : "becomes"} part of ${c.to[0]}` : `${list(c.from)} merge into ${c.to[0]}`;
    default: return `${list(c.from)} redrawn as ${list(c.to)}`;
  }
}

/** Changes of one kind out of the same territory in one stretch of time, as one marker (the Soviet Union's 15 states). */
export function groupChanges(cs: Change[]): Change[] {
  const groups = new Map<string, Change>();
  for (const c of cs) {
    const stay = c.to.filter((n) => c.from.includes(n));
    const key = c.kind === "split" && stay.length === 1 && c.from.length === 1 ? `s|${stay[0]}` : c.kind === "merged" && c.to.length === 1 ? `m|${c.to[0]}` : c.id;
    const g = groups.get(key);
    if (!g) { groups.set(key, { ...c, from: [...c.from], to: [...c.to], events: [...c.events] }); continue; }
    for (const n of c.from) if (!g.from.includes(n)) g.from.push(n);
    for (const n of c.to) if (!g.to.includes(n)) g.to.push(n);
    for (const e of c.events) if (!g.events.some((x) => x.name === e.name)) g.events.push(e);
    g.y0 = Math.min(g.y0, c.y0); g.km2 += c.km2;
    if (c.y1 > g.y1) { g.y1 = c.y1; }
    (g as any).first = Math.min((g as any).first ?? g.y1, c.y1);
  }
  // new and vanished states rank before the end of colonial rule over a whole country, which would otherwise fill the labels
  const weight = (c: Change) => c.km2 * (c.kind === "independence" ? 0.05 : 1);
  return [...groups.values()].map((g) => ({ ...g, events: g.events.slice(0, 4) })).sort((a, b) => weight(b) - weight(a));
}

/** When: a date for yearly borders and colonial rule, a span between two maps before 1886. */
export function changeWhen(c: Change): string {
  const first = (c as any).first as number | undefined;
  if (first !== undefined && Math.floor(first) !== Math.floor(c.y1)) return `${formatYear(Math.floor(first))}–${formatYear(Math.floor(c.y1))}`;
  if (c.dated || c.kind === "independence") return formatYear(Math.floor(c.y1));
  return `between the ${formatYear(c.y0)} and ${formatYear(c.y1)} maps`;
}

/** The detail under the title: sources, note, and the events recorded nearby in the same years (not causes). */
export function changeDetail(c: Change): string {
  const ev = c.events.map((e) => `${e.name} (${formatYear(e.from)}${e.to && e.to !== e.from ? `–${formatYear(e.to)}` : ""})`);
  return [
    `${changeWhen(c)} · ${c.source}.`,
    c.note ?? "",
    ev.length ? `In the same years, nearby (Wikidata): ${ev.join("; ")}.` : "",
  ].filter(Boolean).join(" ");
}
