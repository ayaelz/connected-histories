/** How religions spread: the agent's checked reading of Wikipedia (runs/religions.verified.json, embedded by build.mjs),
 *  with whether each place was under colonial rule in that year (COLDAT, through the CShapes units). Pure, so it is tested. */
import runData from "./religions.generated.json" with { type: "json" };

export type Step = { religion: string; place: string; year: number | null; how: string[]; how_not_in_quote: string[]; quote: string;
  source: string; at: { name: string; lon: number; lat: number; source: string } | null; verdict: string; reason: string };
const RUN = runData as any;
export const SPREAD_META = (RUN?.meta ?? null) as { provider: string; model: string; finished: string } | null;
export const SPREAD_ARTICLES = ((RUN?.religions ?? []) as any[]).flatMap((r) => (r.articles ?? []).map((a: any) => ({ religion: r.religion, ...a })));
/** Every step the agent returned, with its verdict. */
export const SPREAD_ALL: Step[] = ((RUN?.religions ?? []) as any[]).flatMap((r) => (r.steps ?? []).map((s: any) => ({ religion: r.religion, ...s })));
/** Supported steps, one per religion, place and year (the same step can come from two articles). */
export const SPREAD: Step[] = (() => {
  const seen = new Set<string>(), out: Step[] = [];
  for (const s of SPREAD_ALL) {
    if (s.verdict !== "supported") continue;
    const k = `${s.religion}|${s.place.toLowerCase()}|${s.year}`;
    if (seen.has(k)) continue;
    seen.add(k); out.push(s);
  }
  return out.sort((a, b) => (a.year ?? 1e9) - (b.year ?? 1e9));
})();
export const REL_COLOR: Record<string, string> = {
  "Christianity": "#3a6ea5", "Islam": "#2a9d8f", "Hinduism": "#e07a1f", "Buddhism": "#d4a017", "Judaism": "#6d597a",
  "Sikhism": "#c8553d", "Shinto": "#b5838d", "Chinese and syncretic religions": "#9c6644", "Bahá'í": "#7fa650",
  "Zoroastrianism": "#a8763e", "Jainism": "#e9c46a", "Animist religions": "#588157", "No religion": "#8d99ae", "Other": "#bcb8b1",
};
export const HOW_LABEL: Record<string, string> = { "trade": "trade", "conquest": "conquest", "missionaries": "missionaries",
  "colonial rule": "colonial rule", "migration": "migration", "rulers' conversion": "a ruler's conversion" };

type Unit = { s: number; e: number; rule: [string, number, number][]; g: any };
/** The colonial ruler of a point in a year, from the COLDAT years attached to the CShapes units, or null. From 1886 the
 *  unit in force that year is used; earlier, any unit at that point whose COLDAT years cover the year. */
export function colonialAt(lon: number, lat: number, year: number, units: Unit[], contains: (g: any, p: [number, number]) => boolean): string | null {
  const pool = year >= 1886 ? units.filter((u) => u.s <= year + 0.5 && year + 0.5 < u.e) : units;
  for (const u of pool) {
    const r = u.rule?.find((x) => x[1] <= year && year <= x[2]);
    if (r && contains(u.g, [lon, lat])) return r[0];
  }
  return null;
}
export type SpreadSummary = { steps: number; colonial: number; how: Record<string, number>; byReligion: Record<string, number> };
/** Counts over the steps up to a year: how many happened where a European power ruled at the time, and each "how". */
export function summarize(steps: Step[], upTo: number, ruler: (s: Step) => string | null): SpreadSummary {
  const out: SpreadSummary = { steps: 0, colonial: 0, how: {}, byReligion: {} };
  for (const s of steps) {
    if (s.year === null || s.year > upTo) continue;
    out.steps++;
    out.byReligion[s.religion] = (out.byReligion[s.religion] ?? 0) + 1;
    if (ruler(s)) out.colonial++;
    for (const h of s.how) out.how[h] = (out.how[h] ?? 0) + 1;
  }
  return out;
}
