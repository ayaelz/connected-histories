/** Art movements and music genres (data/arts.json): which are drawn for a year, their lineage, and their panel.
 *  Pure apart from the HTML strings, so it is tested. */
import artsData from "../../data/arts.json" with { type: "json" };
import { formatYear } from "./model.ts";

export type Art = {
  id: string; name: string; kind: "art" | "music"; links: number; wikipedia: string | null;
  year: number | null; year_basis: string | null;
  place: { name: string; at: [number, number]; basis: string; also: string[] } | null;
  from: string[]; via: Record<string, string>; roots?: string[];
};
export const ARTS = (artsData as any).items as Art[];
export const ARTS_COUNTS = (artsData as any).counts as { items: number; drawn: number; art: number; music: number; links: number };
export const artById = new Map(ARTS.map((a) => [a.id, a]));
export const ART_COLOR = { art: "#1D9E75", music: "#0F6E56" } as const;  // one teal family: shape tells them apart
const children = new Map<string, string[]>();
for (const a of ARTS) for (const p of a.from) children.set(p, [...(children.get(p) ?? []), a.id]);

/** Years before the chosen one that count as "arising now": wide in early periods, narrow in the 20th century. */
export const artsWindow = (y: number) => (y < 1500 ? 150 : y < 1800 ? 60 : y < 1900 ? 30 : 15);

/** Items that began in (lo, hi] and have a place, most-documented first. */
export function artsIn(lo: number, hi: number): Art[] {
  return ARTS.filter((a) => a.year !== null && a.place && a.year > lo && a.year <= hi).sort((a, b) => b.links - a.links);
}

/** What an item grew out of and what grew out of it, two steps each way. A broad family that dozens of items belong to
 *  (popular music, folk music) is shown but not followed, or every genre would be in every lineage. */
export const HUB = 25;
export function lineage(id: string, depth = 2): { up: Set<string>; down: Set<string> } {
  const walk = (next: (x: string) => string[]) => {
    const seen = new Set<string>();
    let frontier = [id];
    for (let d = 0; d < depth; d++) {
      const nxt: string[] = [];
      for (const f of frontier) {
        if (f !== id && (children.get(f)?.length ?? 0) > HUB) continue;
        for (const x of next(f)) if (x !== id && !seen.has(x)) { seen.add(x); nxt.push(x); }
      }
      frontier = nxt;
    }
    return seen;
  };
  return { up: walk((x) => artById.get(x)?.from ?? []), down: walk((x) => children.get(x) ?? []) };
}
export const childrenOf = (id: string) => (children.get(id) ?? []).map((c) => artById.get(c)!).filter(Boolean);

const esc = (s: string) => s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]!));
export const kindLabel = (a: Art) => (a.kind === "art" ? "Art movement" : "Music genre");
export function artWhenWhere(a: Art): string {
  const when = a.year === null ? "no start year recorded" : `${formatYear(a.year)} (${a.year_basis})`;
  const where = a.place ? `${a.place.name} (${a.place.basis}${a.place.also.length ? `; also ${a.place.also.join(", ")}` : ""})` : "no place recorded";
  return `Began ${when}; ${where}.`;
}

const btn = (a: Art, extra = "") => `<button class="chip-btn" data-art="${a.id}" style="border-color:${ART_COLOR[a.kind]}">${esc(a.name)}${a.year !== null ? ` <span class="muted">${formatYear(a.year)}</span>` : ""}${extra}</button>`;

/** The side panel for one item. */
export function artHtml(id: string): string {
  const a = artById.get(id); if (!a) return "";
  const parents = a.from.map((p) => artById.get(p)!).filter(Boolean).sort((x, y) => (x.year ?? 9999) - (y.year ?? 9999));
  const kids = childrenOf(id).sort((x, y) => (x.year ?? 9999) - (y.year ?? 9999));
  return `<p class="eyebrow">${kindLabel(a)}</p><h2>${esc(a.name)}</h2>
    <p class="links">${[a.wikipedia ? `<a href="${a.wikipedia}" target="_blank" rel="noopener">Wikipedia</a>` : "", `<a href="https://www.wikidata.org/wiki/${a.id}" target="_blank" rel="noopener">Wikidata</a>`, `${a.links} Wikipedia editions`].filter(Boolean).join(" · ")}</p>
    <p class="lead">${esc(artWhenWhere(a))}</p>
    <h3>Grew out of <span class="count">${parents.length}</span></h3>
    ${parents.length ? `<div class="chips">${parents.map((p) => btn(p, ` <span class="muted">· ${esc(a.via[p.id] ?? "")}</span>`)).join("")}</div>` : `<p class="muted">No earlier movement or genre in the set is recorded.</p>`}
    ${a.roots?.length ? `<p class="muted">Also named as stylistic origins in its Wikipedia infobox: ${esc(a.roots.join(", "))}.</p>` : ""}
    <h3>Led to <span class="count">${kids.length}</span></h3>
    ${kids.length ? `<div class="chips">${kids.map((k) => btn(k)).join("")}</div>` : `<p class="muted">No later movement or genre in the set is recorded as growing out of it.</p>`}
    <p class="muted">On the map: lines run from what it grew out of to what grew out of it, two steps each way. Sources: Wikidata (inception, place, influenced by, subclass of) and Wikipedia infoboxes via DBpedia (stylistic origins, derivatives).</p>`;
}
