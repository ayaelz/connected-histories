/** Detail for Mandatory Palestine, Israel and the Palestinian territories, year by year (data/palestine.json), drawn in the
 *  region view when it covers them. palestineAt is pure and tested. */
import { geoPath, geoContains } from "d3-geo";
import palData from "../../data/palestine.json" with { type: "json" };

export type PalLayer = { id: string; label: string; start: number; end: number; kind: string; source: string; note: string; g: any; km2: number };
export type PalLine = { status: string; start: number; end: number; g: any; km: number };
export type PalPoint = { id: string; name: string; founded: number; ended: number | null; lon: number; lat: number };

export const PAL = palData as unknown as {
  bbox: [number, number, number, number]; layers: PalLayer[]; barrier: PalLine[]; settlements: PalPoint[];
  west_bank_km2: number; sources: Record<string, string>;
};
export const PAL_START = Math.min(...PAL.layers.map((l) => l.start));

export const PAL_STYLE: Record<string, { fill: string; label: string }> = {
  mandate: { fill: "#c9c9c4", label: "British Mandate" },
  israel: { fill: "#dcd8cc", label: "Israel (1949 armistice lines)" },
  held: { fill: "#9fb7cf", label: "Held by Jordan (West Bank) or Egypt (Gaza)" },
  occupied: { fill: "#e9c46a", label: "Occupied by Israel since 1967" },
  ab: { fill: "#7aa36b", label: "Areas A and B: Palestinian civil control (Oslo II)" },
  c: { fill: "#e9c46a", label: "Area C: Israeli civil and security control" },
  annexed: { fill: "#d08c3c", label: "East Jerusalem, annexed by Israel (not recognized by the UN)" },
  nml: { fill: "#bdbdb6", label: "No man's land of the 1949 armistice" },
  built: { fill: "#c8553d", label: "Settlement built-up areas (2018)" },
};
const LINE_STYLE: Record<string, { dash: number[]; label: string }> = {
  built: { dash: [], label: "built" }, building: { dash: [3, 2], label: "under construction" }, planned: { dash: [1, 2], label: "planned" },
};

/** The layers, barrier sections and settlements in force in a year. A settlement counts from its founding year until it ended. */
export function palestineAt(year: number) {
  const layers = PAL.layers.filter((l) => l.start <= year && year < l.end);
  const barrier = PAL.barrier.filter((l) => l.start <= year && year < l.end);
  const settlements = PAL.settlements.filter((p) => p.founded <= year && (p.ended == null || year < p.ended));
  const removed = PAL.settlements.filter((p) => p.ended != null && p.ended <= year);
  return { layers, barrier, settlements, removed };
}

const esc = (s: string) => s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]!));

/** Caption: title, a legend of what is drawn in this year, and the counts behind it. */
export function palestineCaption(year: number): string {
  const y = Math.floor(year);
  const at = palestineAt(y + 0.5);
  const title = y < 1948 ? `Mandatory Palestine, ${y}` : `Israel and the Palestinian territories, ${y}`;
  const kinds = [...new Set(at.layers.map((l) => l.kind))].filter((k) => k !== "built");
  const rows = kinds.map((k) => `<li><span class="pal-sw" style="background:${PAL_STYLE[k].fill}"></span>${esc(PAL_STYLE[k].label)}</li>`);
  if (at.layers.some((l) => l.kind === "built")) rows.push(`<li><span class="pal-sw" style="background:${PAL_STYLE.built.fill}"></span>${esc(PAL_STYLE.built.label)}</li>`);
  if (at.settlements.length) rows.push(`<li><span class="pal-dot"></span>Settlements founded by ${y}: ${at.settlements.length} of ${PAL.settlements.length} recorded in Wikidata with a founding year</li>`);
  if (at.removed.length) rows.push(`<li><span class="pal-dot gone"></span>Settlements evacuated by ${y}: ${at.removed.length}</li>`);
  const facts: string[] = [];
  const c = at.layers.find((l) => l.id === "area_c");
  if (c) facts.push(`Area C: ${Math.round((1000 * c.km2) / PAL.west_bank_km2) / 10}% of the West Bank (Oslo areas as mapped in 2004)`);
  if (at.barrier.length) {
    rows.push(`<li><span class="pal-ln"></span>Barrier route, January 2018 (solid built, dashed under construction, dotted planned)</li>`);
    facts.push("Barrier: " + at.barrier.map((b) => `${b.km} km ${LINE_STYLE[b.status]?.label ?? b.status}`).join(", "));
  }
  return `<p class="pal-title">${esc(title)}</p><ul>${rows.join("")}</ul>${facts.map((f) => `<p class="pal-fact">${esc(f)}</p>`).join("")}`
    + `<p class="pal-src">Sources: CShapes 2.0; Natural Earth; OCHA oPt and Peace Now via HDX; Wikidata. </p>`;
}

/** Paint the inset's areas, barrier and settlements for a year with a given projection (used by the region view). */
export function drawPalestineOn(ctx: CanvasRenderingContext2D, proj: any, year: number) {
  const path = geoPath(proj, ctx);
  const at = palestineAt(year);
  for (const l of at.layers) {
    ctx.beginPath(); path(l.g);
    ctx.fillStyle = PAL_STYLE[l.kind]?.fill ?? "#ccc"; ctx.fill();
    if (l.kind !== "built") { ctx.strokeStyle = "#ffffff"; ctx.lineWidth = 0.6; ctx.stroke(); }
  }
  for (const b of at.barrier) {
    ctx.beginPath(); path(b.g);
    ctx.setLineDash(LINE_STYLE[b.status]?.dash ?? []); ctx.strokeStyle = "#1e1e24"; ctx.lineWidth = 1; ctx.stroke();
  }
  ctx.setLineDash([]);
  ctx.fillStyle = "#c8553d";
  for (const p of at.settlements) {
    const xy = proj([p.lon, p.lat]); if (!xy) continue;
    ctx.beginPath(); ctx.arc(xy[0], xy[1], 1.8, 0, 2 * Math.PI); ctx.fill();
  }
  ctx.strokeStyle = "#8a8a84"; ctx.lineWidth = 0.8;
  for (const p of at.removed) {
    const xy = proj([p.lon, p.lat]); if (!xy) continue;
    ctx.beginPath(); ctx.arc(xy[0], xy[1], 2, 0, 2 * Math.PI); ctx.stroke();
  }
}

/** The layer under an inset pixel, topmost first. */
export function palestineHit(proj: any, year: number, x: number, y: number): PalLayer | null {
  const ll = proj.invert([x, y]); if (!ll) return null;
  const at = palestineAt(year).layers.filter((l) => l.kind !== "built");
  for (let i = at.length - 1; i >= 0; i--) if (geoContains(at[i].g, ll)) return at[i];
  return null;
}
