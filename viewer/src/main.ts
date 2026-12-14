/** A map of the world through time. Story mode walks through five chapters; explore mode starts from a territory, a point or a year.
 *  Logic that can be tested lives in model.ts. */
import { geoEqualEarth, geoGraticule10, geoPath, geoArea, geoCentroid, geoContains, geoInterpolate, type GeoPermissibleObjects } from "d3-geo";
import { zoom, zoomIdentity, type ZoomTransform } from "d3-zoom";
import { select } from "d3-selection";
import "d3-transition";
import { feature } from "topojson-client";
import type { Topology } from "topojson-specification";
import land from "world-atlas/land-110m.json";
import countriesTopo from "world-atlas/countries-110m.json";
import placesData from "../../data/places.json";
import bordersData from "../../data/borders.json";
import cshapesData from "../../data/cshapes.json";
import religionData from "../../data/religion.json";
import flowsData from "../../data/flows.json";
import eventsData from "../../data/events.json";
import politiesData from "../../data/polities.json";
import verifiedData from "./verified.generated.json";
import { renderEvaluation } from "./eval.ts";
import { areaFor, bandFor, type Area, type Seg, type Box } from "./region.ts";
import { PAL, PAL_START, drawPalestineOn, palestineCaption, palestineHit } from "./palestine.ts";
import { DISPUTES, GENOCIDE_NOTE, INVESTIGATIONS, UN_SERIES, disputesAt, genocidesIn, unAt, type Genocide } from "./rights.ts";
import { REGIME_LAST, REGIME_CATS, REGIME_COLOR, REGIME_SHORT, REGIME_SOURCE, ENTITIES as REGIME_ENTITIES, regimeOf, regimeCounts, shiftsIn, shiftsOf, shiftText, sameYearsText, type Shift } from "./regimes.ts";
import { spansAt, spanText, icowLines, imperialColor, imperialCounts, IMPERIAL_COLOR, OTHER_COLOR, RULER_NAMES, SPANS, type Span } from "./imperial.ts";
import { REL_COLOR, HOW_LABEL, SPREAD, SPREAD_ALL, SPREAD_META, SPREAD_ARTICLES, colonialAt, summarize, type Step } from "./spread.ts";
import { ARTS, ARTS_COUNTS, ART_COLOR, artById, artHtml, artWhenWhere, artsIn, artsWindow, kindLabel, lineage, type Art } from "./arts.ts";
import { CHANGES, changesInBox, changeDetail, changeTitle, changeWhen, changeWindow, changesIn, groupChanges, nameAt, type Change } from "./changes.ts";
import { meanwhileAt, CHAPTERS, annotationsAt, drawAnnotations, stepFor, captionHtml, stepLabel, type Annotation } from "./story.ts";
import {
  EARLIEST, PRECISION_LABEL, PRESENT, VERDICT_STYLE, aroundYear, areaAt, eventsInside, eventsNear, formatYear, linksFor,
  polityLabel, regionAt, rulerAt, rulerColor, search, sharedAcrossBorders, short, snapshotFor, timeFrac, timelineAt,
  traditionPairs, yearAtFrac,
} from "./model.ts";
import type { BorderFeature, HistEvent, Place, Polity, Snapshot, VerifiedConnection } from "./types.ts";

// ---------------- data ----------------
const all = placesData as Place[];
const sites = all.filter((p) => p.kind === "world_heritage" && p.lat !== null);
const living = all.filter((p) => p.kind === "intangible");
const snaps = bordersData as Snapshot[];
const events = eventsData as HistEvent[];
const polities = new Map((politiesData as Polity[]).map((p) => [p.key, p]));
let links = verifiedData as VerifiedConnection[];
const byId = new Map(all.map((p) => [p.id, p]));
const keyOfName = new Map<string, string>();
for (const s of snaps) for (const f of s.features) keyOfName.set(f.name, f.key);
const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;
const esc = (s: string) => s.replace(/[&<>"]/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[ch]!);
const a = (href: string | null | undefined, label: string) =>
  href ? `<a href="${esc(href)}" target="_blank" rel="noopener">${esc(label)}</a>` : "";
const SVGNS = "http://www.w3.org/2000/svg";
const el = <K extends keyof SVGElementTagNameMap>(tag: K, attrs: Record<string, string | number> = {}, parent?: Element) => {
  const n = document.createElementNS(SVGNS, tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, String(v));
  parent?.append(n);
  return n;
};
/** Years either side of the chosen year that count as "around" it: wide in antiquity, narrow in the modern era. */
const windowFor = (y: number) => (y < 0 ? 100 : y < 1500 ? 50 : y < 1900 ? 25 : 10);
const fmtArea = (km2: number) => km2 >= 1e6 ? `${(km2 / 1e6).toFixed(1)} million km²` : `${Math.round(km2 / 1000).toLocaleString()} thousand km²`;

function toGeo(f: BorderFeature) {
  const coordinates = f.rings.map((flat) => {
    const ring: [number, number][] = [];
    for (let i = 0; i < flat.length; i += 2) ring.push([flat[i], flat[i + 1]]);
    return geoArea({ type: "Polygon", coordinates: [ring] }) > 2 * Math.PI ? [ring.reverse()] : [ring];
  });
  return { type: "MultiPolygon" as const, coordinates };
}
const geoCache = new Map<BorderFeature, ReturnType<typeof toGeo>>();
const geoOf = (f: BorderFeature) => geoCache.get(f) ?? (geoCache.set(f, toGeo(f)), geoCache.get(f)!);
const landGeo = feature(land as unknown as Topology, (land as any).objects.land) as unknown as GeoPermissibleObjects;
const countries = (feature(countriesTopo as unknown as Topology, (countriesTopo as any).objects.countries) as any).features as
  { id: string; properties: { name: string }; geometry: GeoPermissibleObjects }[];
const isoOf = (c: { id: string }) => String(c.id).padStart(3, "0");
const countryByIso = new Map(countries.map((c) => [isoOf(c), c]));
const centroidOf = new Map(countries.map((c) => [isoOf(c), geoCentroid(c as any) as [number, number]]));
const pairs = [...traditionPairs(living).entries()].filter(([k, n]) => n >= 2 && k.split("-").every((i) => centroidOf.has(i)));
const pairNames = new Map<string, string[]>();
for (const x of living) {
  const iso = [...new Set(x.country_iso ?? [])].sort();
  for (let i = 0; i < iso.length; i++) for (let j = i + 1; j < iso.length; j++) {
    const k = `${iso[i]}-${iso[j]}`; pairNames.set(k, [...(pairNames.get(k) ?? []), x.name]);
  }
}
const countryName = (iso: string) => countryByIso.get(iso)?.properties.name ?? iso;
const sharedOf = (iso: string) => living.filter((x) => (x.country_iso?.length ?? 0) > 1 && x.country_iso!.includes(iso));
const sharedCount = new Map<string, number>();
for (const x of living) if ((x.country_iso?.length ?? 0) > 1) for (const i of x.country_iso!) sharedCount.set(i, (sharedCount.get(i) ?? 0) + 1);
const laneEvents = [...events].filter((e) => e.kind === "event").sort((x, y) => y.links - x.links).slice(0, 70);

// ---------------- state ----------------
type Sel = { type: "here" } | { type: "art"; id: string } | { type: "polity"; key: string } | { type: "site"; place: Place } | { type: "living"; place: Place } | { type: "country"; iso: string } | null;
let sel: Sel = null;
let point: { lat: number; lon: number; label: string } | null = null;
let year = PRESENT;  // the map opens on the current year
let dragging = false;  // the timeline handle is being dragged
// UNESCO sites, shared traditions and the agent's site links are not drawn on the map; the site runs are evaluation data
const layers = { rulers: true, events: false, sites: false, traditions: false, agent: false, colonial: false, imperial: false, slavetrade: false, migration: false, changes: true, religion: false, regime: false, arts: false, disputes: false, genocides: false, un: false };
/** Story mode tells five chapters; explore mode leaves every layer to the reader. */
let mode: "story" | "explore" = "explore";
let chapter = 0, step = 0, storyPlaying = false, storyTimer = 0;
const EXPLORE_LAYERS = { ...layers };
let hoverFeature: BorderFeature | null = null;
let yearCardOpen = false;  // the time deck summarises the period; the list folds out on demand
let legendOpen = true;

// =====================================================================================
// Map
// =====================================================================================
const mapEl = $("map");
const canvas = $<HTMLCanvasElement>("map-canvas");
const ctx = canvas.getContext("2d")!;
const mSvg = $("map-svg") as unknown as SVGSVGElement;
const gTrad = el("g", { class: "trad" }, mSvg), gFlows = el("g", { class: "flows" }, mSvg), gArcs = el("g", {}, mSvg), gDots = el("g", {}, mSvg), gEvents = el("g", {}, mSvg), gLbl = el("g", {}, mSvg), gAnn = el("g", { class: "ann" }, mSvg), gMw = el("g", { class: "mw" }, mSvg), gChg = el("g", { class: "chg" }, mSvg), gArts = el("g", { class: "arts" }, mSvg), gGen = el("g", { class: "gen" }, mSvg), gSpread = el("g", { class: "spread" }, mSvg), gFlash = el("g", { class: "flash" }, mSvg);
const gTerr = el("g", { class: "terr" }, mSvg); mSvg.insertBefore(gTerr, gTrad);  // territory names sit under every mark
const projection = geoEqualEarth();
const SPHERE = { type: "Sphere" } as GeoPermissibleObjects, GRATICULE = geoGraticule10();
let MW = 0, MH = 0, baseScale = 1, baseT: [number, number] = [0, 0];
let transform: ZoomTransform = zoomIdentity;

function mapLayout() {
  const r = mapEl.getBoundingClientRect();
  MW = r.width; MH = r.height;
  const dpr = Math.min(devicePixelRatio, 2);
  canvas.width = MW * dpr; canvas.height = MH * dpr;
  canvas.style.width = MW + "px"; canvas.style.height = MH + "px";
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  mSvg.setAttribute("viewBox", `0 0 ${MW} ${MH}`);
  projection.fitExtent([[10, 10], [MW - 10, MH - 10]], { type: "Sphere" });
  baseScale = projection.scale(); baseT = projection.translate() as [number, number];
  applyTransform();
}
function applyTransform() {
  projection.scale(baseScale * transform.k).translate([baseT[0] * transform.k + transform.x, baseT[1] * transform.k + transform.y]);
  drawMap();
}
/** The polity that the current selection is about, if any. */
function selectedKey(): string | null {
  if (sel?.type === "polity") return sel.key;
  if (sel?.type === "site") { const r = rulerAt(sel.place, year); return r?.[1] ? keyOfName.get(r[1]) ?? r[1] : null; }
  return null;
}
// Yearly borders since 1886 (CShapes 2.0), used by the story chapters on independence and migration.
// A unit is colored by the European power COLDAT records over it in the chosen year; every other unit is a state.
const CS = cshapesData as any;
const CS_LAST = Math.floor(CS.last_year);
// Explore also uses the yearly borders from 1886, so a change shows in the year it happened (Israel, the West Bank and
// Gaza from May 1948) rather than at the next border map.
/** Base map colours are pulled toward the land colour, so the filters drawn on top (conflicts, art and music,
 *  migration) are the strongest colours on the map. */
function muted(hex: string, t = 0.45): string {
  const m = /^#?([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(hex); if (!m) return hex;
  const base = [0xe6, 0xe2, 0xd8];
  return "#" + [1, 2, 3].map((i, k) => Math.round(parseInt(m[i], 16) * (1 - t) + base[k] * t).toString(16).padStart(2, "0")).join("");
}
// ---------------- disputed territories, UN human rights scrutiny, genocides ----------------
const patternCache = new Map<string, CanvasPattern | null>();
function pattern(kind: "hatch" | "dots", color: string): CanvasPattern | null {
  const k = kind + color;
  if (!patternCache.has(k)) {
    const c = document.createElement("canvas"); c.width = c.height = 8;
    const g = c.getContext("2d")!; g.strokeStyle = color; g.fillStyle = color; g.lineWidth = 1.3;
    if (kind === "hatch") { g.beginPath(); g.moveTo(0, 8); g.lineTo(8, 0); g.moveTo(-2, 2); g.lineTo(2, -2); g.moveTo(6, 10); g.lineTo(10, 6); g.stroke(); }
    else { g.beginPath(); g.arc(4, 4, 1.2, 0, 2 * Math.PI); g.fill(); }
    patternCache.set(k, ctx.createPattern(c, "repeat"));
  }
  return patternCache.get(k)!;
}
const UN_COLOR = "#A32D2D", DISPUTE_COLOR = "#2C2C2A", GENOCIDE_COLOR = "#791F1F";
/** The CShapes units of a year, or each named unit's last outline where the name has no unit that year. */
function unitsNamed(names: Set<string>, y: number): any[] {
  const cy = Math.min(y, CS_LAST) + 0.5;
  const out: any[] = [];
  for (const n of names) {
    const u = CS.features.find((f: any) => f.n === n && f.s <= cy && cy < f.e) ?? [...CS.features].reverse().find((f: any) => f.n === n);
    if (u) out.push(u);
  }
  return out;
}
function drawRightsAreas(path: any) {
  const y = Math.round(year);
  if (layers.un && y >= 1963) {
    const un = unAt(y);
    for (const u of unitsNamed(new Set(un.keys()), y)) {
      ctx.beginPath(); path(u.g);
      ctx.fillStyle = pattern("hatch", UN_COLOR)!; ctx.globalAlpha = 0.75; ctx.fill(); ctx.globalAlpha = 1;
      ctx.strokeStyle = UN_COLOR; ctx.lineWidth = 1.4; ctx.stroke();
    }
  }
  if (layers.disputes) {
    for (const d of disputesAt(y)) {
      ctx.beginPath(); path(d.g);
      ctx.fillStyle = pattern("dots", DISPUTE_COLOR)!; ctx.fill();
      ctx.setLineDash([3, 2]); ctx.strokeStyle = DISPUTE_COLOR; ctx.lineWidth = 1.2; ctx.stroke(); ctx.setLineDash([]);
    }
  }
}
// Rule by powers outside COLDAT's 8 (data/imperial.json): a hatch in the ruler's colour over the dependency's unit, or
// over the country's shape at independence while the borders put it inside the ruler.
const firstUnit = new Map<number, any>();
for (const f of CS.features) if (!firstUnit.has(f.gw) || f.s < firstUnit.get(f.gw).s) firstUnit.set(f.gw, f);
const spanShape = (sp: Span) => sp.kind === "dependency" ? CS.features.find((f: any) => f.gw === sp.gw && Math.abs(f.s - sp.start) < 0.01) : firstUnit.get(sp.gw);
function drawImperial(path: any) {
  if (!layers.imperial || year < 1886) return;
  for (const sp of spansAt(Math.round(year))) {
    const u = spanShape(sp); if (!u) continue;
    const c = imperialColor(sp.ruler);
    ctx.beginPath(); path(u.g);
    ctx.fillStyle = pattern("hatch", c)!; ctx.globalAlpha = 0.85; ctx.fill(); ctx.globalAlpha = 1;
    ctx.strokeStyle = c; ctx.lineWidth = 1.2; ctx.stroke();
  }
}
function imperialText(ll: [number, number]): string {
  const hits = spansAt(Math.round(year)).filter((sp) => { const u = spanShape(sp); return u && geoContains(u.g, ll); });
  return hits.map(spanText).join("; ");
}
/** Genocides going on in the stretch of time before the year: a cross at the place Wikidata gives, the most documented named. */
function drawGenocides() {
  gGen.replaceChildren();
  if (!layers.genocides) return;
  const w = Math.max(1, windowFor(year));
  const shown = genocidesIn(year - w, year);
  const placed: number[][] = [];
  shown.forEach((g: Genocide, i) => {
    const xy = projection(g.at); if (!xy) return;
    const r = 4 + Math.min(5, Math.sqrt(g.links) / 3);
    const el0 = el("g", { class: "gen-m" }, gGen);
    el("path", { d: `M${xy[0] - r},${xy[1] - r} L${xy[0] + r},${xy[1] + r} M${xy[0] - r},${xy[1] + r} L${xy[0] + r},${xy[1] - r}`, class: "gen-x" }, el0);
    el("circle", { cx: xy[0], cy: xy[1], r: r + 3, class: "gen-hit" }, el0);
    if (i < Math.round(3 * transform.k)) {
      const text = `${g.name}, ${formatYear(g.start)}${g.ongoing ? "–" : g.end !== g.start ? `–${formatYear(g.end)}` : ""}`, tw = text.length * 6.1;
      const box = [xy[0] + r + 4, xy[1] - 8, xy[0] + r + 4 + tw, xy[1] + 4];
      if (box[2] < MW - 6 && !placed.some((p) => box[0] < p[2] && p[0] < box[2] && box[1] < p[3] && p[1] < box[3])) {
        placed.push(box); const t = el("text", { x: box[0], y: xy[1] + 4, class: "gen-lbl" }, el0); t.textContent = text;
      }
    }
    el0.addEventListener("pointerenter", () => tip(g.name, `${formatYear(g.start)}${g.ongoing ? " to today (ongoing in Wikidata)" : g.end !== g.start ? ` to ${formatYear(g.end)}` : ""}. Placed at its ${g.at_basis === "own coordinates" ? "own coordinates" : g.at_basis === "location" ? "location's coordinates" : "country's coordinates"} in Wikidata. ${GENOCIDE_NOTE}`));
    el0.addEventListener("pointerleave", () => tip());
    if (g.wikipedia) el0.addEventListener("click", (e) => { e.stopPropagation(); window.open(g.wikipedia!, "_blank", "noopener"); });
  });
}
/** Notes for the hover tip: a disputed area under the cursor, and UN scrutiny of the country. */
function rightsTip(ll: [number, number], unitName: string | null): { title: string; body: string } | null {
  const y = Math.round(year);
  if (layers.disputes) {
    const d = disputesAt(y).find((x) => geoContains(x.g, ll));
    if (d) return { title: `${d.name} (disputed)`, body: `${d.note}. Since ${formatYear(Math.floor(d.start))}: ${d.basis}${d.end ? `; until ${formatYear(Math.floor(d.end))}` : ""}. Outline: Natural Earth; year: ${d.source.replace("https://en.wikipedia.org/wiki/", "Wikipedia, ").replace(/_/g, " ")}.` };
  }
  if (layers.un && unitName) {
    const t = unAt(y).get(unitName);
    if (t) return { title: `${nameAt(unitName, y)}: UN human rights scrutiny, ${y}`, body: t.join("; ") + ". Source: UN Office at Geneva Library research guides." };
  }
  return null;
}
/** Whether any of a lon/lat box is on screen. */
function inView(b: Box): boolean {
  const a = projection([b[0], b[3]]), c = projection([b[2], b[1]]);
  if (!a || !c) return false;
  return Math.max(a[0], c[0]) > 0 && Math.min(a[0], c[0]) < MW && Math.max(a[1], c[1]) > 0 && Math.min(a[1], c[1]) < MH;
}
/** Territory names appear as you zoom in: none at world zoom, then the largest territories in view, more with each
 *  zoom step, skipped where they would overlap. */
const centroidCache = new WeakMap<object, { c: [number, number]; a: number }>();
function drawTerritoryLabels() {
  gTerr.replaceChildren();
  if (transform.k < 1.8 || !layers.rulers || mode === "story") return;
  const items: { name: string; geo: any }[] = usesCShapes()
    ? cshapesAt().map((f: any) => ({ name: nameAt(f.n, cshapesYear()), geo: f.g }))
    : (snapshotFor(snaps, year)?.features ?? []).map((f) => ({ name: f.name, geo: geoOf(f) }));
  const cand = items.map((it) => {
    let m = centroidCache.get(it.geo);
    if (!m) { m = { c: geoCentroid(it.geo) as [number, number], a: geoArea(it.geo) }; centroidCache.set(it.geo, m); }
    const xy = m.a < 2 * Math.PI ? projection(m.c) : null;
    return { ...it, xy, px: m.a * (projection.scale() ** 2) };
  }).filter((x) => x.xy && x.xy[0] > 10 && x.xy[0] < MW - 10 && x.xy[1] > 10 && x.xy[1] < MH - 10 && x.px > 900).sort((p, q) => q.px - p.px);
  const placed: number[][] = [], max = Math.round(10 * transform.k);
  for (const c of cand) {
    if (placed.length >= max) break;
    const label = c.name.length > 28 ? c.name.slice(0, 26) + "…" : c.name;
    const w = label.length * 6.4, b = [c.xy![0] - w / 2, c.xy![1] - 8, c.xy![0] + w / 2, c.xy![1] + 4];
    if (placed.some((p) => b[0] < p[2] && p[0] < b[2] && b[1] < p[3] && p[1] < b[3])) continue;
    placed.push(b);
    const t = el("text", { x: c.xy![0], y: c.xy![1], class: "terr-lbl", "text-anchor": "middle" }, gTerr); t.textContent = label;
  }
}
function usesCShapes() { return mode === "story" ? CHAPTERS[chapter].borders === "cshapes" : year >= 1886 && (layers.rulers || layers.religion || layers.regime); }
function cshapesYear() { return Math.min(year, CS_LAST) + 0.5; }
function cshapesAt(): any[] { const y = cshapesYear(); return CS.features.filter((f: any) => f.s <= y && y < f.e); }
function ruledBy(f: any): string | null {
  const y = Math.floor(cshapesYear());
  const r = f.rule.find((x: any) => x[1] <= y && y <= x[2]);
  return r ? r[0] : null;
}
// Religion by state, 1945-2010 (World Religion Project, data/religion.json), on the yearly borders
const REL = religionData as any;
const relYear = () => (year < REL.years[0] ? null : Math.min(REL.years[REL.years.length - 1], Math.floor(year / 5) * 5));
function religionOf(f: any): { top: string; share: number; shares: [string, number][] } | null {
  const y = relYear(); if (y === null || f.gw == null) return null;
  const sh = REL.states[String(f.gw)]?.[String(y)] as [string, number][] | undefined;
  return sh?.length ? { top: sh[0][0], share: sh[0][1], shares: sh } : null;
}
function religionText(f: any): string {
  const y = relYear(); if (y === null) return "";
  const r = religionOf(f);
  return r ? `Religion in ${y}: ${r.shares.slice(0, 4).map(([n, v]) => `${n} ${Math.round(v * 100)}%`).join(", ")} (World Religion Project)`
    : `No World Religion Project figures for this territory in ${y} (it covers independent states)`;
}
// Political system by state (V-Dem Regimes of the World via Our World in Data, data/regimes.json), on the yearly borders
function regimeText(f: any): string {
  const y = Math.floor(year), r = regimeOf(f.n, y);
  if (!r) return `No V-Dem regime figure for this territory in ${y}`;
  const last = shiftsOf(r.entity).filter((s) => s.year <= y).pop();
  return `Political system in ${y}: ${REGIME_SHORT[r.cat]}${r.entity !== nameAt(f.n, y) ? ` (${r.entity})` : ""}${last ? `, since ${last.year}` : ""} (V-Dem via Our World in Data)`;
}
function regimeHereLine(y: number): string {
  const r = here ? regimeOf(here.key, y) : null;
  if (!r) return "";
  const last = shiftsOf(r.entity).filter((s) => s.year <= y).pop();
  return `<p class="hc-reg"><span class="hc-sw" style="background:${REGIME_COLOR[r.cat]}"></span>${esc(REGIME_SHORT[r.cat][0].toUpperCase() + REGIME_SHORT[r.cat].slice(1))}${last ? ` since ${last.year}` : ""}</p>`;
}
const hereGw = () => (here ? CS.features.find((f: any) => f.n === here!.key)?.gw ?? null : null);
function imperialHereLine(y: number): string {
  const gw = hereGw(); if (gw === null) return "";
  const sp = spansAt(y).filter((s) => s.gw === gw);
  return sp.length ? `<p class="hc-reg"><span class="hc-sw" style="background:${imperialColor(sp[0].ruler)}"></span>${esc(sp.map(spanText).join("; "))}</p>` : "";
}
function imperialHistoryHtml(): string {
  const gw = hereGw(); if (gw === null) return "";
  const sp = SPANS.filter((s) => s.gw === gw), ic = icowLines(gw);
  if (!sp.length && !ic.length) return "";
  return `<h3>Rule by the Ottoman Empire, Russia and the Soviet Union, Japan, the United States and others</h3>
    <ul class="here-list">${sp.map((s) => `<li><button data-year="${Math.ceil(s.start)}"><span class="hc-sw" style="background:${imperialColor(s.ruler)}"></span>${esc(spanText(s))}</button></li>`).join("")}${ic.map((l) => `<li class="muted small">${esc(l)}</li>`).join("")}</ul>
    <p class="muted small">Dependencies: CShapes 2.0 status and owner. Rule inside an empire: ICOW Colonial History 1.1, with the years from the CShapes borders. Drawn from 1886, when the yearly borders start.</p>`;
}
function regimeHistoryHtml(): string {
  if (!here) return "";
  const r = regimeOf(here.key, Math.round(year)) ?? regimeOf(here.key, CS_LAST);
  if (!r) return "";
  const ent = r.entity;
  const sh = shiftsOf(ent);
  const rows = sh.map((s) => `<li><button data-year="${s.year}"><span class="muted">${s.year}</span> <span class="hc-sw" style="background:${REGIME_COLOR[s.from]}"></span>→<span class="hc-sw" style="background:${REGIME_COLOR[s.to]}"></span> <b>${esc(REGIME_SHORT[s.to])}</b> <span class="muted">from ${esc(REGIME_SHORT[s.from])}</span></button><p class="muted small">${esc(sameYearsText(s))}</p></li>`).join("");
  return `<h3>Political system: ${esc(ent)} <span class="count">${sh.length} changes</span></h3>
    <p class="muted small">V-Dem's Regimes of the World categories as Our World in Data publishes them, ${REGIME_ENTITIES[ent].first} to ${REGIME_ENTITIES[ent].last}. Under each change: coups, revolutions and civil wars Wikidata records in this country in that year or the two before.</p>
    <ul class="here-list">${rows || `<li class="muted">The series records the same category in every year.</li>`}</ul>`;
}
function flashShifts(from: number, to: number) {
  if (!layers.regime || mode !== "explore" || to <= from || to - from > 30) return;
  const passed = shiftsIn(from, to).filter((s) => REGIME_ENTITIES[s.entity]?.at).slice(0, 6);
  passed.forEach((s: Shift, i) => {
    const xy = projection(REGIME_ENTITIES[s.entity].at!); if (!xy) return;
    const g = el("g", { class: "flash-m" }, gFlash);
    el("circle", { cx: xy[0], cy: xy[1], r: 9, class: "flash-ring", style: `stroke:${REGIME_COLOR[s.to]}` }, g);
    if (i < 2) {
      const t = el("text", { x: xy[0], y: xy[1] + 22, class: "flash-lbl", "text-anchor": "middle", "data-w": 0 }, g);
      t.textContent = `${s.entity} → ${REGIME_SHORT[s.to]}, ${s.year}`;
    }
    setTimeout(() => g.remove(), 2600);
  });
  while (gFlash.childElementCount > 12) gFlash.firstElementChild!.remove();
}
let hoverUnit: any = null;
function drawCShapes(path: any) {
  const units = cshapesAt();
  for (const f of units) {
    const r = ruledBy(f);
    ctx.beginPath(); path(f.g);
    const rel = layers.religion ? religionOf(f) : null;
    const reg = layers.regime && mode === "explore" ? regimeOf(f.n, Math.floor(year)) : null;
    if (rel) {
      ctx.fillStyle = REL_COLOR[rel.top]; ctx.globalAlpha = (f === hoverUnit ? 0.95 : 0.25 + 0.6 * rel.share);
    } else if (reg) {
      ctx.fillStyle = REGIME_COLOR[reg.cat]; ctx.globalAlpha = f === hoverUnit ? 0.9 : 0.62;
    } else if (layers.regime && mode === "explore") {
      ctx.fillStyle = "#c9c9c4"; ctx.globalAlpha = 0.25;
    } else if (mode === "story") {
      ctx.fillStyle = r ? RULER_COLOR[r] : "#c9c9c4";
      ctx.globalAlpha = (f === hoverUnit ? 0.75 : r ? 0.55 : 0.28) * (layers.migration ? 0.7 : 1);
    } else {
      // Explore keeps the ruler colours of the border maps: a colony in its ruler's colour, a state in its own
      ctx.fillStyle = r ? RULER_COLOR[r] : muted(rulerColor(nameAt(f.n, cshapesYear())));
      ctx.globalAlpha = (f === hoverUnit ? 0.5 : r ? 0.4 : 0.26) * (layers.slavetrade || layers.migration || layers.arts ? 0.6 : 1);
    }
    ctx.fill();
  }
  ctx.globalAlpha = 1;
  ctx.beginPath(); for (const f of units) path(f.g);
  ctx.strokeStyle = "#ffffff"; ctx.lineWidth = 0.8; ctx.stroke();
}
function drawMap() {
  if (!MW) return;
  const path = geoPath(projection, ctx);
  ctx.clearRect(0, 0, MW, MH);
  // the globe's outline, an ocean tint and a 10-degree grid give the flat map its curvature; areas stay equal
  ctx.beginPath(); path(SPHERE); ctx.fillStyle = "#f4f6f8"; ctx.fill();
  ctx.beginPath(); path(GRATICULE); ctx.strokeStyle = "rgba(30,30,36,0.07)"; ctx.lineWidth = 0.6; ctx.stroke();
  ctx.beginPath(); path(SPHERE); ctx.strokeStyle = "rgba(30,30,36,0.18)"; ctx.lineWidth = 1; ctx.stroke();
  ctx.beginPath(); path(landGeo); ctx.fillStyle = "#ecebe7"; ctx.fill();
  const snap = snapshotFor(snaps, year);
  const key = selectedKey();
  if (usesCShapes()) drawCShapes(path);
  else if (layers.rulers && snap) {
    for (const f of snap.features) {
      ctx.beginPath(); path(geoOf(f) as GeoPermissibleObjects);
      ctx.fillStyle = muted(rulerColor(f.subjecto));
      const hot = key ? f.key === key : hoverFeature ? f.key === hoverFeature.key : false;
      ctx.globalAlpha = (hot ? 0.5 : key ? 0.08 : f.precision === 1 ? 0.17 : 0.24) * (layers.traditions ? 0.4 : 1) * (layers.slavetrade || layers.migration ? 0.6 : 1);
      ctx.fill();
    }
    ctx.globalAlpha = 1;
    ctx.beginPath(); for (const f of snap.features) path(geoOf(f) as GeoPermissibleObjects);
    ctx.strokeStyle = "#ffffff"; ctx.lineWidth = 1; ctx.stroke();
  }
  // zoomed in on Israel and the Palestinian territories, their year-by-year detail is drawn on the map itself
  if (transform.k >= 5 && year >= PAL_START && inView(PAL.bbox as Box)) drawPalestineOn(ctx, projection, year + 0.5);
  if (here && transform.k >= HERE_K) { ctx.beginPath(); path(here.geo); ctx.strokeStyle = "rgba(30,30,36,.55)"; ctx.lineWidth = 1.6; ctx.setLineDash([5, 3]); ctx.stroke(); ctx.setLineDash([]); }
  drawRightsAreas(path); drawImperial(path);
  drawTerritoryLabels();
  if (key && layers.rulers) drawPolityStory(key, path);
  gTrad.replaceChildren();
  if (layers.traditions) drawTraditions(path);
  if (sel?.type === "living" && sel.place.country_iso?.length) {
    for (const iso of sel.place.country_iso) {
      const c = countryByIso.get(iso); if (!c) continue;
      ctx.beginPath(); path(c.geometry); ctx.fillStyle = "rgba(0,114,178,0.18)"; ctx.fill(); ctx.strokeStyle = "#0072B2"; ctx.lineWidth = 1.5; ctx.stroke();
    }
  }
  if (point) {
    const xy = projection([point.lon, point.lat]);
    if (xy) { ctx.beginPath(); ctx.arc(xy[0], xy[1], 5, 0, 2 * Math.PI); ctx.fillStyle = "#1e1e24"; ctx.fill(); ctx.strokeStyle = "#fff"; ctx.lineWidth = 2; ctx.stroke(); }
  }
  drawFlows(path); drawDots(); drawEvents(); drawChanges(); drawArts(); drawSpread(); drawGenocides(); drawAgentArcs(); drawYearCard(); drawLegend(); drawKeyPanel();
  drawMeanwhile(); drawHereCard();
  if (mode === "story") drawAnnotations(gAnn as SVGGElement, annotationsAt(CHAPTERS[chapter], step), (p) => projection(p) as [number, number] | null, annColor);
  else gAnn.replaceChildren();
}
const annColor = (a: Annotation) => a.type === "capital" && a.ruler ? (RULER_COLOR[a.ruler] ?? "#1e1e24")
  : a.type === "flow" ? "#5b2a2a" : a.type === "corridor" ? "#0f6e6e" : a.type === "independence" ? "#c8553d" : "#1e1e24";
/** A territory's life on the map: its outline in every border map (darker nearer the chosen year),
 *  its extent now, and the territories that came before and after it, named where they stood. */
let hoverNeighbor: { key: string; year: number; relation: string } | null = null;
/** The maps the before and after lists come from: the one just before a territory first appears, and the one just
 *  after its last major extent. */
function neighborYears(pol: any): { before: number | null; after: number | null; first: number; lastMajor: number } {
  const lastMajor = pol.last_major ?? pol.last;
  const i0 = snaps.findIndex((s) => s.year === pol.first), i1 = snaps.findIndex((s) => s.year === lastMajor);
  return { before: i0 > 0 ? snaps[i0 - 1].year : null, after: i1 >= 0 && i1 + 1 < snaps.length ? snaps[i1 + 1].year : null, first: pol.first, lastMajor };
}
function drawPolityStory(key: string, path: ReturnType<typeof geoPath>) {
  const pol = polities.get(key);
  if (!pol) return;
  const color = rulerColor(snaps.flatMap((s) => s.features).find((f) => f.key === key)?.subjecto ?? key);
  for (const s of snaps) {
    if (s.year < pol.first || s.year > pol.last) continue;
    const fs = s.features.filter((f) => f.key === key);
    if (!fs.length) continue;
    // the map in force now is drawn firmly; the others are faint, so growth and loss read without clutter
    const now = s === snapshotFor(snaps, year);
    ctx.beginPath(); for (const f of fs) path(geoOf(f) as GeoPermissibleObjects);
    ctx.strokeStyle = color; ctx.globalAlpha = now ? 0.95 : 0.16; ctx.lineWidth = now ? 2 : 0.8;
    ctx.setLineDash(now ? [] : [3, 3]); ctx.stroke(); ctx.setLineDash([]);
  }
  ctx.globalAlpha = 1;
  // Before and after are listed in the panel. Hovering one there outlines it here, where it stood on its map, with a
  // two-line label: which territory, and how it relates to the selected one on which map.
  const text = (t: string, x: number, y: number, font: string, color: string) => {
    ctx.font = font; ctx.textAlign = "center";
    ctx.lineWidth = 4; ctx.strokeStyle = "rgba(255,255,255,0.92)"; ctx.strokeText(t, x, y);
    ctx.fillStyle = color; ctx.fillText(t, x, y);
  };
  const neighbor = (k: string, y: number, relation: string) => {
    const snapY = snaps.find((s) => s.year === y);
    const fs = snapY?.features.filter((f) => f.key === k) ?? [];
    if (fs.length) {
      ctx.beginPath(); for (const f of fs) path(geoOf(f) as GeoPermissibleObjects);
      ctx.fillStyle = "rgba(30,30,36,0.14)"; ctx.fill();
      ctx.strokeStyle = "#1e1e24"; ctx.lineWidth = 1.6; ctx.stroke();
    }
    const c = polities.get(k)?.centroids[String(y)];
    const xy = c && projection(c);
    if (!xy) return;
    text(k, xy[0], xy[1] - 2, "600 12px Inter, system-ui, sans-serif", "#33333b");
    text(`${relation} ${key}, ${formatYear(y)} map`, xy[0], xy[1] + 12, "italic 11px Inter, system-ui, sans-serif", "#66666f");
  };
  if (hoverNeighbor) neighbor(hoverNeighbor.key, hoverNeighbor.year, hoverNeighbor.relation);
  // the selected territory is always named, on the map in force or, outside its span, on its nearest map
  const inSpan = areaAt(pol, snaps, year);
  const ny = inSpan ? snapshotFor(snaps, year)?.year : (year < pol.first ? pol.first : (pol.last_major ?? pol.last));
  const c = pol.centroids[String(ny)];
  const xy = c && projection(c);
  if (xy && !hoverNeighbor) { // while a before or after territory is hovered, its label is the one shown
    text(key.toUpperCase(), xy[0], xy[1], "600 15px Oswald, sans-serif", "#1e1e24");
    if (!inSpan) text(`on the maps ${formatYear(pol.first)} – ${formatYear(pol.last)}`, xy[0], xy[1] + 14, "italic 11px Inter, system-ui, sans-serif", "#66666f");
  }
}
/** Shared living heritage as lines between today's countries, thicker for more shared elements.
 *  Drawn in SVG so every line and dot can be hovered for the traditions behind it. */
function drawTraditions(path: ReturnType<typeof geoPath>) {
  const focus = sel?.type === "country" ? sel.iso : null;
  if (focus) {
    const c = countryByIso.get(focus);
    if (c) { ctx.beginPath(); path(c.geometry); ctx.strokeStyle = "#0072B2"; ctx.lineWidth = 2; ctx.stroke(); }
  }
  for (const [k, n] of pairs) {
    const [i, j] = k.split("-");
    if (focus ? i !== focus && j !== focus : n < 3) continue; // overview: only pairs sharing 3 or more
    const A = projection(centroidOf.get(i)!), B = projection(centroidOf.get(j)!);
    if (!A || !B) continue;
    const mx = (A[0] + B[0]) / 2, my = (A[1] + B[1]) / 2, dx = B[0] - A[0], dy = B[1] - A[1];
    const line = el("path", { d: `M${A[0]},${A[1]} Q${mx - dy * 0.15},${my + dx * 0.15} ${B[0]},${B[1]}`,
      class: `t-line${focus ? " focus" : ""}`, "stroke-width": Math.sqrt(n) * (focus ? 1.5 : 1) }, gTrad);
    const names = pairNames.get(k) ?? [];
    line.addEventListener("pointerenter", () => tip(`${countryName(i)} and ${countryName(j)}`, `${n} shared: ${names.slice(0, 6).join(", ")}${names.length > 6 ? ", …" : ""}`));
    line.addEventListener("pointerleave", () => tip());
  }
  const partners = focus ? new Map(pairs.filter(([k]) => k.split("-").includes(focus)).map(([k, n]) => [k.split("-").find((x) => x !== focus)!, n])) : null;
  for (const [iso, n] of sharedCount) {
    if (partners && iso !== focus && !partners.has(iso)) continue;
    const xy = centroidOf.get(iso) && projection(centroidOf.get(iso)!);
    if (!xy) continue;
    const g = el("g", { class: `t-node${iso === focus ? " focus" : ""}`, tabindex: 0, role: "button", "aria-label": `${countryName(iso)}: ${n} shared traditions` }, gTrad);
    el("circle", { cx: xy[0], cy: xy[1], r: 3 + Math.sqrt(n) * 1.4 }, g);
    // with a country in focus, each partner is labelled with how many traditions it shares with it
    if (partners && iso !== focus) {
      const t = el("text", { x: xy[0], y: xy[1] - 8 - Math.sqrt(n), class: "t-count", "text-anchor": "middle" }, g);
      t.textContent = `${countryName(iso)} · ${partners.get(iso)}`;
    }
    if (iso === focus || (!partners && n >= 12)) { const t = el("text", { x: xy[0], y: xy[1] + 16 + Math.sqrt(n), class: "t-name", "text-anchor": "middle" }, g); t.textContent = countryName(iso); }
    const list = sharedOf(iso).map((x) => x.name);
    g.addEventListener("pointerenter", () => tip(countryName(iso), `${n} traditions shared with other countries: ${list.slice(0, 8).join(", ")}${list.length > 8 ? ", …" : ""}. Click for all of them.`));
    g.addEventListener("pointerleave", () => tip());
    const open = () => {
      sel = { type: "country", iso }; point = null; tip(); refresh();
      const ps = pairs.filter(([k]) => k.split("-").includes(iso)).flatMap(([k]) => k.split("-"));
      fitTo([...new Set([iso, ...ps])].map((i) => centroidOf.get(i)).filter(Boolean) as [number, number][]);
    };
    g.addEventListener("click", (e) => { e.stopPropagation(); open(); });
    g.addEventListener("keydown", (e) => { if ((e as KeyboardEvent).key === "Enter") open(); });
  }
}
const dots = new Map<string, SVGCircleElement>();
for (const p of sites) dots.set(p.id, el("circle", { "data-id": p.id, class: "dot" }, gDots));
function drawDots() {
  gDots.style.display = layers.sites ? "" : "none";
  gDots.style.pointerEvents = layers.traditions ? "none" : ""; // tradition dots and lines take the pointer
  if (!layers.sites) return;
  const r = Math.min(4, 1.8 + Math.log2(transform.k) * 0.6);
  const key = selectedKey();
  for (const p of sites) {
    const c = dots.get(p.id)!;
    const xy = projection([p.lon!, p.lat!]);
    if (!xy) { c.setAttribute("display", "none"); continue; }
    c.removeAttribute("display");
    const ruler = rulerAt(p, year);
    const inKey = !key || (ruler?.[1] && (keyOfName.get(ruler[1]) ?? ruler[1]) === key);
    const inLiving = sel?.type !== "living" || p.countries.some((x) => (sel as any).place.countries.includes(x));
    c.setAttribute("cx", String(xy[0])); c.setAttribute("cy", String(xy[1]));
    c.setAttribute("r", String(sel?.type === "site" && sel.place.id === p.id ? r + 3 : r));
    c.setAttribute("fill", ruler ? rulerColor(ruler[2]) : "#bdbdbd");
    c.setAttribute("class", sel?.type === "site" && sel.place.id === p.id ? "dot anchor" : "dot");
    c.setAttribute("opacity", inKey && inLiving ? (layers.traditions ? "0.3" : "1") : "0.2");
  }
}
/** Events on the map. Explore: near the chosen year, sized by importance, fading with distance in time.
 *  Story: every event that began in the step's years, wherever it was, so the chapter is seen among what else
 *  happened; the meanwhile items already have their own markers. Hovering an event in the year card rings it here. */
let hotEvent: string | null = null;
function drawEvents() {
  gEvents.replaceChildren();
  const story = mode === "story";
  if (!story && !layers.events) return;
  let near: HistEvent[], w = windowFor(year), w0 = year - w, w1 = year + w;
  if (story) {
    const m = meanwhileAt(CHAPTERS[chapter], step);
    [w0, w1] = m ? m.window : [year, year + 9];
    const skip = new Set((m?.items ?? []).filter((x) => x.kind === "event").map((x) => x.id));
    near = events.filter((e) => e.kind === "event" && e.lat !== null && e.from >= w0 && e.from <= w1 && !skip.has(e.id))
      .sort((x, y) => y.links - x.links).slice(0, 14);
  } else {
    near = events.filter((e) => e.kind === "event" && e.lat !== null && Math.abs(e.from - year) <= w)
      .sort((x, y) => y.links - x.links).slice(0, 18);
  }
  const hot = hotEvent ? events.find((e) => e.id === hotEvent && e.lat !== null) : undefined;
  if (hot && !near.includes(hot)) near.push(hot);
  near.forEach((e, i) => {
    const xy = projection([e.lon!, e.lat!]);
    if (!xy) return;
    const isHot = e.id === hotEvent;
    const s = (story ? 2.5 + Math.sqrt(e.links) * 0.45 : 3 + Math.sqrt(e.links) * 0.6) + (isHot ? 2 : 0);
    const fade = story ? 1 : 1 - Math.abs(e.from - year) / (w + 1);
    const key = selectedKey();
    const outside = !story && key && regionAt(snapshotFor(snaps, e.from), e.lat!, e.lon!)?.key !== key;
    const g = el("g", { class: `ev${isHot ? " hot" : ""}`, opacity: isHot ? 1 : (story ? 0.8 : (0.35 + 0.65 * fade) * (outside ? 0.3 : 1)), "data-ev": e.id }, gEvents);
    el("path", { d: `M${xy[0]},${xy[1] - s} l${s},${s} l${-s},${s} l${-s},${-s} z`, class: "ev-mark" }, g);
    if (isHot || (i < Math.round(3 * transform.k))) { const t = el("text", { x: xy[0] + s + 4, y: xy[1] + 4, class: "ev-lbl" }, g); t.textContent = `${e.name}, ${formatYear(e.from)}`; }
    g.addEventListener("pointerenter", () => tip(e.name, `${e.type ?? "event"} · ${formatYear(e.from)}${e.to && e.to !== e.from ? ` – ${formatYear(e.to)}` : ""} (Wikidata)`));
    g.addEventListener("pointerleave", () => tip());
  });
}
// Border changes in the stretch of time before the year: a ring where each happened, the largest named.
// Brighter while the timeline is dragged, so moving through time shows what changed and where.
const MAP_YEARS = snaps.map((s) => s.year);
function drawChanges() {
  gChg.replaceChildren();
  if (!layers.changes) return;
  const [lo, hi] = changeWindow(year, MAP_YEARS);
  const placed: number[][] = [];
  const shown = groupChanges(changesIn(lo, hi)).slice(0, Math.round(16 * transform.k));  // more rings as you zoom in
  shown.forEach((c, i) => {
    const xy = projection(c.at); if (!xy) return;
    const age = (hi - c.y1) / Math.max(1, hi - lo);
    const r = 4 + Math.min(16, Math.sqrt(c.km2) / 90);
    const g = el("g", { class: `chg-m${dragging ? " live" : ""}`, opacity: String(1 - 0.6 * age) }, gChg);
    el("circle", { cx: xy[0], cy: xy[1], r, class: `chg-ring k-${c.kind}` }, g);
    el("circle", { cx: xy[0], cy: xy[1], r: 2, class: "chg-dot" }, g);
    if (i < Math.round(3 * transform.k) && (c.dated || c.kind !== "redrawn" || transform.k >= 3)) {
      // the eight largest are named; a label flips left near the right edge and is skipped where it would overlap another
      const text = `${changeTitle(c, transform.k >= 3 ? 3 : 1)}, ${changeWhen(c)}`;
      const tw = text.length * 6.1, left = xy[0] + r + 4 + tw > MW - 8;
      const x0 = left ? xy[0] - r - 4 - tw : xy[0] + r + 4, box = [x0, xy[1] - 9, x0 + tw, xy[1] + 5];
      if (x0 >= 6 && x0 + tw <= MW - 6 && !placed.some((p) => box[0] < p[2] && p[0] < box[2] && box[1] < p[3] && p[1] < box[3])) {
        placed.push(box);
        const t = el("text", { x: left ? xy[0] - r - 4 : xy[0] + r + 4, y: xy[1] + 4, class: "chg-lbl", "text-anchor": left ? "end" : "start" }, g);
        t.textContent = text;
      }
    }
    g.addEventListener("pointerenter", () => tip(changeTitle(c), changeDetail(c)));
    g.addEventListener("pointerleave", () => tip());
    g.addEventListener("click", (e) => { e.stopPropagation(); openRegion(c.at as [number, number], c); });
  });
}
// Art movements and music genres: those that began in the stretch of time before the year, at their place of origin,
// with lines from what each grew out of. A selected item shows its whole lineage across time.
function artsRange(): [number, number] {
  return [year - artsWindow(year), year];
}
// ---------------- how religions spread ----------------
// The agent's checked reading of Wikipedia articles on each religion's spread; whether the place was under a European
// power in that year comes from COLDAT through the CShapes units, worked out here, not by the agent.
const rulerCache = new Map<Step, string | null>();
function stepRuler(s: Step): string | null {
  if (!s.at || s.year === null) return null;
  if (!rulerCache.has(s)) rulerCache.set(s, colonialAt(s.at.lon, s.at.lat, s.year, CS.features, geoContains));
  return rulerCache.get(s)!;
}
const RULER_ADJ: Record<string, string> = { britain: "British", france: "French", spain: "Spanish", portugal: "Portuguese", netherlands: "Dutch", belgium: "Belgian", germany: "German", italy: "Italian" };
function stepText(s: Step): string {
  const r = stepRuler(s);
  return [s.how.length ? `How, as the quote says: ${s.how.map((h) => HOW_LABEL[h] ?? h).join(", ")}.` : "The quote does not say how.",
    r ? `Under ${RULER_ADJ[r] ?? r} rule at the time (COLDAT).` : "",
    `From Wikipedia, quote checked: “${s.quote}”`].filter(Boolean).join(" ");
}
function drawSpread() {
  gSpread.replaceChildren();
  if (!layers.religion || mode !== "explore") return;
  const y = Math.round(year), recent = SPREAD.filter((s) => s.at && s.year !== null && s.year <= y && s.year > y - 100);
  for (const s of SPREAD) {
    if (!s.at || s.year === null || s.year > y) continue;
    const xy = projection([s.at.lon, s.at.lat]); if (!xy) continue;
    const isNew = s.year > y - 100;
    const c = el("circle", { cx: xy[0], cy: xy[1], r: isNew ? 4.5 : 2.4, class: "spr-m", fill: REL_COLOR[s.religion] ?? "#888", "fill-opacity": isNew ? 0.95 : 0.45,
      stroke: stepRuler(s) ? "#2C2C2A" : "#fff", "stroke-width": stepRuler(s) ? 1.4 : 0.8 }, gSpread);
    c.addEventListener("pointerenter", () => tip(`${s.religion} in ${s.place}, ${formatYear(s.year!)}`, stepText(s)));
    c.addEventListener("pointerleave", () => tip());
  }
  // the latest few are named
  recent.slice(-Math.max(3, Math.round(2 * transform.k))).forEach((s) => {
    const xy = projection([s.at!.lon, s.at!.lat]); if (!xy) return;
    const t = el("text", { x: xy[0] + 7, y: xy[1] + 4, class: "ev-lbl" }, gSpread); t.textContent = `${s.religion}: ${s.place}, ${formatYear(s.year!)}`;
  });
}
let keyOpen = true;
function drawKeyPanel() {
  const box = $("keypanel");
  const show = mode === "explore" && (layers.religion || layers.regime);
  box.hidden = !show; if (!show) return;
  const y = Math.round(year);
  let html = "";
  if (layers.religion) {
    const ry = relYear();
    const tops = new Map<string, number>();
    if (ry !== null && usesCShapes()) for (const f of cshapesAt()) { const r = religionOf(f); if (r) tops.set(r.top, (tops.get(r.top) ?? 0) + 1); }
    const spreadRel = [...new Set(SPREAD.map((s) => s.religion))];
    const names = [...new Set([...[...tops.keys()].sort((a, b) => tops.get(b)! - tops.get(a)!), ...spreadRel])];
    html += `<p class="kp-h">Religion</p><ul class="kp-list">${names.map((n) => `<li><span class="kp-sw" style="background:${REL_COLOR[n] ?? "#888"}"></span>${esc(n)}${tops.has(n) ? ` <span class="muted">${tops.get(n)} ${tops.get(n) === 1 ? "state" : "states"}</span>` : ""}</li>`).join("")}</ul>`;
    html += ry === null ? `<p class="kp-note">Country shares start in 1945 (World Religion Project).</p>` : `<p class="kp-note">Fill: largest religion per state, ${ry}${y > 2010 ? " (latest)" : ""}.</p>`;
    if (!SPREAD_META) html += `<p class="kp-note">Spread steps appear once the agent has read the spread articles: run <code>python -m connected_histories religions</code>, then <code>npm run build</code>.</p>`;
    else {
      const sm = summarize(SPREAD.filter((s) => s.at), y, stepRuler);
      const how = Object.entries(sm.how).sort((a, b) => b[1] - a[1]).map(([h, n]) => `${HOW_LABEL[h] ?? h} ${n}`).join(", ");
      html += `<p class="kp-h2">How they spread, to ${formatYear(y)}</p>
        <p class="kp-note">${sm.steps} dated steps on the map (dots; the last 100 years larger). ${sm.colonial} took place where a European power ruled at the time (COLDAT; dark ring).${how ? ` The quotes name: ${how}.` : ""}</p>
        <p class="kp-note muted">Each step is a sentence from Wikipedia that the checks found word for word. "Trade" means the quoted sentence names trade; the project has no trade-route data. COLDAT covers 8 European powers only.</p>`;
    }
  }
  if (layers.regime) {
    const n = [0, 0, 0, 0];
    if (usesCShapes()) for (const f of cshapesAt()) { const r = regimeOf(f.n, Math.floor(year)); if (r) n[r.cat]++; }
    html += `<p class="kp-h">Political system${y >= 1886 ? `, ${y}` : ""}</p><ul class="kp-list">${REGIME_CATS.map((c, k) => `<li><span class="kp-sw" style="background:${REGIME_COLOR[k]}"></span>${esc(c)}${y >= 1886 ? ` <span class="muted">${n[k]}</span>` : ""}</li>`).join("")}</ul>
      <p class="kp-note">${y < 1886 ? "Drawn from 1886, on the yearly borders. " : ""}${y > REGIME_LAST ? `Ratings of ${REGIME_LAST}, the latest published. ` : ""}${y > CS_LAST + 1 ? `Borders of ${CS_LAST}, the latest in CShapes. ` : ""}V-Dem's Regimes of the World, via Our World in Data. Rings mark changes as you drag; click a country for its changes and what happened in the same years.</p>`;
  }
  box.classList.toggle("closed", !keyOpen);
  box.innerHTML = `<button class="lg-toggle" aria-expanded="${keyOpen}">Key ${keyOpen ? "▾" : "▸"}</button>${keyOpen ? html : ""}`;
}
$("keypanel").addEventListener("click", (e) => { if ((e.target as HTMLElement).closest(".lg-toggle")) { keyOpen = !keyOpen; drawKeyPanel(); } });
function drawArts() {
  gArts.replaceChildren();
  if (!layers.arts) return;
  if (!mSvg.querySelector("#art-arrow")) {
    const defs = mSvg.querySelector("defs") ?? (() => { const d = el("defs", {}, mSvg); mSvg.prepend(d); return d; })();
    const m = el("marker", { id: "art-arrow", viewBox: "0 0 10 10", refX: 9, refY: 5, markerWidth: 6, markerHeight: 6, markerUnits: "userSpaceOnUse", orient: "auto-start-reverse" }, defs);
    el("path", { d: "M0,0 L10,5 L0,10 z", fill: "#555" }, m);
  }
  const focus = sel?.type === "art" ? sel.id : null;
  let shown: Art[];
  if (focus) { const L = lineage(focus); shown = [focus, ...L.up, ...L.down].map((i) => artById.get(i)!).filter((a) => a?.place && a.year !== null); }
  else { const [lo, hi] = artsRange(); shown = artsIn(lo, hi).slice(0, 60); }
  const ids = new Set(shown.map((a) => a.id));
  // items sharing a place (a country's point) are spread on a small spiral so each can be hovered
  const pos = new Map<string, [number, number]>(), used = new Map<string, number>();
  for (const a of shown) {
    const xy = projection(a.place!.at); if (!xy) continue;
    const k = a.place!.at.join(","), n = used.get(k) ?? 0; used.set(k, n + 1);
    const ang = n * 2.4, rad = n ? 7 + 3.2 * Math.sqrt(n) : 0;
    pos.set(a.id, [xy[0] + rad * Math.cos(ang), xy[1] + rad * Math.sin(ang)]);
  }
  for (const a of shown) for (const p of a.from) {
    if (!ids.has(p)) continue;
    const A = pos.get(p), B = pos.get(a.id); if (!A || !B) continue;
    const mx = (A[0] + B[0]) / 2, my = (A[1] + B[1]) / 2, dx = B[0] - A[0], dy = B[1] - A[1];
    el("path", { d: `M${A[0]},${A[1]} Q${mx - dy * 0.2},${my + dx * 0.2} ${B[0]},${B[1]}`, class: "art-link", stroke: ART_COLOR[a.kind], "marker-end": "url(#art-arrow)" }, gArts);
  }
  const placed: number[][] = [];
  shown.forEach((a, i) => {
    const xy = pos.get(a.id); if (!xy) return;
    const r = 2.5 + Math.min(6, Math.sqrt(a.links) / 2.2) + (a.id === focus ? 2 : 0);
    const g = el("g", { class: `art-m${a.id === focus ? " on" : ""}`, "data-art": a.id }, gArts);
    if (a.kind === "art") el("rect", { x: xy[0] - r, y: xy[1] - r, width: 2 * r, height: 2 * r, fill: ART_COLOR.art, class: "art-mark" }, g);
    else el("circle", { cx: xy[0], cy: xy[1], r, fill: ART_COLOR.music, class: "art-mark" }, g);
    if (i < Math.round(5 * transform.k) || a.id === focus) {
      const text = `${a.name}, ${formatYear(a.year!)}`, tw = text.length * 6, box = [xy[0] + r + 3, xy[1] - 8, xy[0] + r + 3 + tw, xy[1] + 4];
      if (a.id === focus || !placed.some((p) => box[0] < p[2] && p[0] < box[2] && box[1] < p[3] && p[1] < box[3])) {
        placed.push(box); const t = el("text", { x: xy[0] + r + 3, y: xy[1] + 4, class: "art-lbl" }, g); t.textContent = text;
      }
    }
    g.addEventListener("pointerenter", () => tip(`${a.name} · ${kindLabel(a)}`, `${artWhenWhere(a)}${a.from.length ? ` Grew out of: ${a.from.map((p) => artById.get(p)?.name).filter(Boolean).slice(0, 5).join(", ")}.` : ""} Click for its lineage.`));
    g.addEventListener("pointerleave", () => tip());
    g.addEventListener("click", (e) => { e.stopPropagation(); if (mode !== "story") selectArt(a.id); });
  });
}
function selectArt(id: string) {
  sel = { type: "art", id }; point = null;
  if (!layers.arts) { layers.arts = true; const cb = document.querySelector<HTMLInputElement>("#layers input[value='arts']"); if (cb) cb.checked = true; }
  const a = artById.get(id);
  if (a?.year != null && (year < a.year || year > a.year + 60)) setYear(a.year);
  refresh();
}
/** As the timeline passes a border change (dragging or playing forward), the change shows on the map at that moment:
 *  the new territories' outlines light up and a label names what happened, then fade. A jump of more than a century
 *  shows nothing, so a click far along the timeline does not flood the map. */
function flashChanges(from: number, to: number) {
  if (!layers.changes || to <= from || to - from > 100) return;
  const passed = groupChanges(changesIn(from, to)).slice(0, Math.max(3, Math.round(3 * transform.k)));
  passed.forEach((c, i) => {
    const xy = projection(c.at); if (!xy) return;
    const g = el("g", { class: "flash-m" }, gFlash);
    // the units that start with the change and carry one of its new names (CShapes); a ring where there are none
    const units = c.dated ? CS.features.filter((f: any) => Math.abs(f.s - c.y1) < 0.02 && c.to.includes(f.n)) : [];
    if (units.length) for (const u of units) { const d = geoPath(projection)(u.g); if (d) el("path", { d, class: "flash-area" }, g); }
    else el("circle", { cx: xy[0], cy: xy[1], r: 4 + Math.min(18, Math.sqrt(c.km2) / 80), class: "flash-ring" }, g);
    // only the two largest changes of each step are named, and only the latest few stay, so a fast drag stays readable
    if (i < 2) {
      gFlash.querySelectorAll(".flash-lbl").forEach((l, k, all) => { if (k < all.length - 3) l.remove(); });
      const text = `${changeWhen(c)}: ${changeTitle(c, 3)}`, tw = text.length * 6.6;
      const taken = Array.from(gFlash.querySelectorAll(".flash-lbl") as NodeListOf<SVGTextElement>).map((l) => [Number(l.getAttribute("x")) - Number(l.dataset.w) / 2, Number(l.getAttribute("y")) - 13, Number(l.getAttribute("x")) + Number(l.dataset.w) / 2, Number(l.getAttribute("y")) + 3]);
      let ly = xy[1] - 10;  // move up a line until it clears the labels already showing
      for (let k = 0; k < 4 && taken.some((b) => xy[0] - tw / 2 < b[2] && b[0] < xy[0] + tw / 2 && ly - 13 < b[3] && b[1] < ly + 3); k++) ly -= 16;
      const t = el("text", { x: xy[0], y: ly, class: "flash-lbl", "text-anchor": "middle", "data-w": tw }, g);
      t.textContent = text;
    }
    setTimeout(() => g.remove(), 2600);
  });
  while (gFlash.childElementCount > 10) gFlash.firstElementChild!.remove();
}
function arcBetween(p: Place, q: Place) {
  const i = geoInterpolate([p.lon!, p.lat!], [q.lon!, q.lat!]);
  const A = projection(i(0)), B = projection(i(1));
  if (!A || !B) return null;
  const mx = (A[0] + B[0]) / 2, my = (A[1] + B[1]) / 2, dx = B[0] - A[0], dy = B[1] - A[1];
  return { d: `M${A[0]},${A[1]} Q${mx - dy * 0.18},${my + dx * 0.18} ${B[0]},${B[1]}`, A, B };
}
/** Agent links are always drawn when their layer is on. A selection only highlights the links it touches:
 *  a site's own links, or links with an end inside the selected territory. Nothing is hidden by selecting. */
function drawAgentArcs() {
  gArcs.replaceChildren(); gLbl.replaceChildren();
  const label = (p: Place, cls: string, dy: number) => {
    const xy = projection([p.lon!, p.lat!]); if (!xy) return;
    const t = el("text", { x: xy[0], y: xy[1] + dy, class: cls, "text-anchor": "middle" }, gLbl); t.textContent = short(p.name);
  };
  if (sel?.type === "site") label(sel.place, "map-lbl", -12);
  if (!layers.agent) return;
  const key = selectedKey();
  const inKey = (p: Place) => { const r = rulerAt(p, year); return !!r?.[1] && (keyOfName.get(r[1]) ?? r[1]) === key; };
  const touches = (p: Place, q: Place) => sel?.type === "site" ? sel.place.id === p.id || sel.place.id === q.id
    : sel?.type === "polity" ? inKey(p) || inKey(q) : true;
  const starts = new Set<string>();
  for (const l of links) {
    const p = byId.get(l.source_id), q = byId.get(l.target_id);
    if (p?.lat == null || q?.lat == null) continue;
    const arc = arcBetween(p, q); if (!arc) continue;
    const hot = touches(p, q);
    const path = el("path", { d: arc.d, class: `agent-arc ${l.verdict}${hot ? "" : " dim"}`, stroke: VERDICT_STYLE[l.verdict].color }, gArcs);
    path.addEventListener("pointerenter", () => tip(l.theme, `${short(p.name)} – ${short(q.name)} · ${VERDICT_STYLE[l.verdict].label.toLowerCase()} · click to open`));
    path.addEventListener("pointerleave", () => tip());
    path.addEventListener("click", (e) => { e.stopPropagation(); selectSite(p); });
    if (hot) { starts.add(p.id); if (sel?.type === "site") label(sel.place.id === p.id ? q : p, "map-lbl minor", 15); }
  }
  if (sel?.type !== "site") for (const id of starts) {
    const p = byId.get(id)!, xy = projection([p.lon!, p.lat!]); if (!xy) continue;
    el("circle", { cx: xy[0], cy: xy[1], r: 7, class: "ring anchor" }, gLbl);
    label(p, "map-lbl", -12);
  }
}
// =====================================================================================
// Flows: colonial rule (COLDAT), the transatlantic slave trade (SlaveVoyages), migration since 1990 (UN DESA).
// Each is drawn only for years its source covers. Lines bend to the left of their direction; an arrowhead marks the end.
// =====================================================================================
const FL = flowsData as any;
const RULER_COLOR: Record<string, string> = { britain: "#c8553d", france: "#3a6ea5", spain: "#d4a017", portugal: "#2a9d8f",
  netherlands: "#e07a1f", belgium: "#6d597a", germany: "#4a4a4a", italy: "#7fa650" };
const fmtN = (n: number) => n >= 1e6 ? `${(n / 1e6).toFixed(1)} million` : n.toLocaleString("en-US");
function flowArc(a: [number, number], b: [number, number], bend = 0.2) {
  const A = projection(a), B = projection(b);
  if (!A || !B) return null;
  const mx = (A[0] + B[0]) / 2, my = (A[1] + B[1]) / 2, dx = B[0] - A[0], dy = B[1] - A[1];
  return `M${A[0]},${A[1]} Q${mx - dy * bend},${my + dx * bend} ${B[0]},${B[1]}`;
}
let mwHot = -1;
function drawMeanwhile() {
  gMw.replaceChildren();
  if (mode !== "story") return;
  const m = meanwhileAt(CHAPTERS[chapter], step);
  if (!m) return;
  m.items.forEach((x, i) => {
    const xy = projection([x.lon, x.lat]); if (!xy) return;
    const hot = i === mwHot;
    const shape = x.kind === "event"
      ? el("path", { d: `M${xy[0]},${xy[1] - 6} l6,6 l-6,6 l-6,-6 z`, class: `mw-mark mw-${x.kind}${hot ? " hot" : ""}` }, gMw)
      : x.kind === "state" ? el("rect", { x: xy[0] - 5, y: xy[1] - 5, width: 10, height: 10, rx: 2, class: `mw-mark mw-${x.kind}${hot ? " hot" : ""}` }, gMw)
      : el("circle", { cx: xy[0], cy: xy[1], r: 5, class: `mw-mark mw-${x.kind}${hot ? " hot" : ""}` }, gMw);
    shape.addEventListener("pointerenter", () => tip(`Meanwhile: ${x.name}`, x.sub));
    shape.addEventListener("pointerleave", () => tip());
    if (hot) { const t = el("text", { x: xy[0] + 9, y: xy[1] + 4, class: "mw-label" }, gMw); t.textContent = x.name; }
  });
}
function followMeanwhile(i: number) {
  const m = meanwhileAt(CHAPTERS[chapter], step);
  const x = m?.items[i]; if (!x) return;
  setMode("explore");
  const on = (k: keyof typeof layers) => { (layers as any)[k] = true; const cb = document.querySelector<HTMLInputElement>(`#layers input[value='${k}']`); if (cb) cb.checked = true; };
  if (x.kind === "state") { on("rulers"); setYear(x.year); selectPolity(x.name); }
  else { on("events"); sel = null; point = null; setYear(x.year); refresh(); }
}

const yrs = (y: number | null) => y === null ? "?" : y < 0 ? `${-y} BCE` : String(y);
function migrationYear(y: number): number | null {
  const ys = (FL.migration.years as number[]).filter((v) => v <= y);
  return y >= FL.migration.years[0] ? ys[ys.length - 1] : null;
}
function drawFlows(_path: ReturnType<typeof geoPath>) {
  gFlows.replaceChildren();
  if (!mSvg.querySelector("defs")) {
    const defs = el("defs", {}, mSvg); mSvg.prepend(defs);
    for (const [id, c] of Object.entries({ ...RULER_COLOR, slave: "#5b2a2a", mig: "#185FA5" })) {
      const m = el("marker", { id: `ah-${id}`, viewBox: "0 0 10 10", refX: 9, refY: 5, markerWidth: 7, markerHeight: 7, markerUnits: "userSpaceOnUse", orient: "auto-start-reverse" }, defs);
      el("path", { d: "M0,0 L10,5 L0,10 z", fill: c }, m);
    }
  }
  if (layers.colonial) {
    for (const l of FL.colonial.links) {
      if (year < l.start || year > l.end) continue;
      const r = FL.colonial.rulers[l.ruler];
      const d = flowArc([r.lon, r.lat], [l.lon, l.lat], 0.15); if (!d) continue;
      const p = el("path", { d, class: "fl colonial", stroke: RULER_COLOR[l.ruler], "marker-end": `url(#ah-${l.ruler})` }, gFlows);
      p.addEventListener("pointerenter", () => tip(`${l.country}: ruled from ${r.capital}`,
        `${r.name}, ${l.start}–${l.end} (COLDAT, the years all its sources agree on; their average is ${l.start_mean ?? "?"}–${l.end_mean ?? "?"})`));
      p.addEventListener("pointerleave", () => tip());
    }
  }
  if (layers.slavetrade) {
    const dec = Math.floor(year / 10) * 10, R = FL.slave_trade.regions;
    for (const f of FL.slave_trade.flows) {
      if (f.decade !== dec || f.from === f.to) continue;
      const a = R[f.from], b = R[f.to];
      const d = flowArc([a.lon, a.lat], [b.lon, b.lat], 0.12); if (!d) continue;
      const p = el("path", { d, class: "fl slave", "stroke-width": Math.max(0.6, Math.sqrt(f.arrived) / 22), "marker-end": "url(#ah-slave)" }, gFlows);
      p.addEventListener("pointerenter", () => tip(`${a.name} to ${b.name}, ${dec}s`,
        `${f.arrived.toLocaleString("en-US")} enslaved people recorded as arriving, on ${f.voyages} documented voyages (SlaveVoyages). A lower bound.`));
      p.addEventListener("pointerleave", () => tip());
    }
  }
  if (layers.migration) {
    const my = migrationYear(year);
    if (my != null) for (const c of FL.migration.corridors) {
      if (c.year !== my) continue;
      const d = flowArc([c.from_lon, c.from_lat], [c.to_lon, c.to_lat], 0.2); if (!d) continue;
      const p = el("path", { d, class: "fl mig", "stroke-width": Math.max(0.6, Math.sqrt(c.stock) / 450), "marker-end": "url(#ah-mig)" }, gFlows);
      p.addEventListener("pointerenter", () => tip(`${c.from_name} to ${c.to_name}, ${my}`,
        `${fmtN(c.stock)} people born in ${c.from_name} living in ${c.to_name} (UN DESA International Migrant Stock 2024)`));
      p.addEventListener("pointerleave", () => tip());
    }
  }
}
function flowLegendRows(): string[] {
  const rows: string[] = [];
  const dec = Math.floor(year / 10) * 10, cov = FL.slave_trade.coverage, my = migrationYear(year);
  if (layers.colonial) {
    const active = new Set(FL.colonial.links.filter((l: any) => year >= l.start && year <= l.end).map((l: any) => l.ruler));
    rows.push(`<li><span class="lg-line" style="border-color:#c8553d"></span><span>Colonial rule, capital to colony (COLDAT): ${active.size ? [...active].map((k: any) => `<b style="color:${RULER_COLOR[k]}">${FL.colonial.rulers[k].name}</b>`).join(", ") : "8 European powers, none active this year"}</span></li>`);
  }
  if (layers.slavetrade) rows.push(`<li><span class="lg-line" style="border-color:#5b2a2a"></span><span>Slave trade, ${year >= cov.first_year && year <= cov.last_year ? `${dec}s` : `${cov.first_year}–${cov.last_year}`}: people arriving on documented voyages; thicker = more</span></li>`);
  if (layers.migration) rows.push(`<li><span class="lg-line" style="border-color:#185FA5"></span><span>Migration: ${FL.migration.top_per_year} largest corridors${my ? `, ${my}` : ` (from ${FL.migration.years[0]})`}; thicker = more people</span></li>`);
  return rows;
}

function drawLegend() {
  // one short line per active filter; how each is made is in the help dialog (?)
  const rows: string[] = [];
  const row = (sym: string, text: string) => rows.push(`<li>${sym}<span>${text}</span></li>`);
  if (layers.rulers) row(`<span class="lg-swatch"></span>`, usesCShapes() ? `States on 1 July ${Math.min(year, CS_LAST)} (CShapes${year > CS_LAST + 1 ? ", the latest borders" : ""}); a colony in its ruler's colour` : `States on the border map of ${formatYear(snapshotFor(snaps, year)?.year ?? year)}`);
  if (layers.changes) row(`<span class="lg-ring"></span>`, "Border changes of the last years; each lights up on the map as the timeline passes it");
  if (layers.events) row(`<span class="lg-diamond"></span>`, "Wars, battles and treaties around this year");
  if (layers.religion) { const y = relYear(); row(`<span class="lg-swatch" style="background:#993556;opacity:.6"></span>`, y === null ? "Religion: country figures from 1945" : `Largest religion per state, ${y}${year > 2010 ? " (latest)" : ""}; hover for shares`); }
  if (layers.imperial) row(`<span class="lg-swatch" style="background:linear-gradient(90deg,${[...Object.values(IMPERIAL_COLOR), OTHER_COLOR].join(",")})"></span>`, year < 1886 ? "Imperial or Soviet rule: drawn from 1886 on the yearly borders" : "Imperial or Soviet rule (ICOW, CShapes): Ottoman brown, Russian and Soviet purple, Japanese pink, US navy, others grey");
  if (layers.regime) row(`<span class="lg-swatch" style="background:linear-gradient(90deg,${REGIME_COLOR.join(",")})"></span>`, year < 1886 ? "Political system: drawn from 1886 on the yearly borders" : `Political system in ${Math.round(year)} (V-Dem via Our World in Data${year > REGIME_LAST ? `, ${REGIME_LAST} ratings, the latest` : ""}); rings mark changes`);
  if (layers.arts) row(`<span class="lg-dot" style="background:${ART_COLOR.music}"></span>`, sel?.type === "art" ? `Lineage of <b>${esc(artById.get(sel.id)!.name)}</b>` : "Music genres (circles) and art movements (squares) where they began");
  if (layers.disputes) row(`<span class="lg-swatch" style="background:radial-gradient(#2C2C2A 1px, transparent 1.3px) 0 0/5px 5px;border:1px dashed #2C2C2A"></span>`, "Disputed or breakaway areas in force (Natural Earth; start years from Wikipedia)");
  if (layers.un) row(`<span class="lg-swatch" style="background:repeating-linear-gradient(135deg,#A32D2D 0 1.3px,transparent 1.3px 5px);border:1px solid #A32D2D"></span>`, year < 1963 ? "UN human rights scrutiny: from 1963" : "Under a UN human rights country mandate or investigation this year");
  if (layers.genocides) row(`<span class="lg-x">✕</span>`, "Genocides as classified in Wikidata, in these years (recognition of several is disputed)");
  rows.push(...flowLegendRows());
  if (mode === "story" && meanwhileAt(CHAPTERS[chapter], step)?.items.length) row(`<span class="lg-swatch" style="background:#fff;border:1.3px solid #55555f"></span>`, "Meanwhile elsewhere (named in the tour card)");
  $("legend").classList.toggle("closed", !legendOpen);
  $("legend").innerHTML = `<button class="lg-toggle" aria-expanded="${legendOpen}">Legend ${legendOpen ? "▾" : "▸"}</button>` + (rows.length ? `<ul>${rows.join("")}</ul>` : `<p class="muted small">All filters off</p>`);
}
$("legend").addEventListener("click", (e) => {
  if (!(e.target as HTMLElement).closest(".lg-toggle")) return;
  legendOpen = !legendOpen; drawLegend();
});
$("yearcard").addEventListener("pointerover", (e) => {
  const li = (e.target as HTMLElement).closest?.("[data-ev]") as HTMLElement | null;
  const id = li?.dataset.ev ?? null;
  if (id !== hotEvent) { hotEvent = id; if (id && !layers.events) { layers.events = true; const cb = document.querySelector<HTMLInputElement>("#layers input[value='events']"); if (cb) cb.checked = true; } drawEvents(); }
});
$("yearcard").addEventListener("pointerleave", () => { if (hotEvent) { hotEvent = null; drawEvents(); } });
function drawYearCard() {
  $("yearcard").hidden = mode === "story";
  if (mode === "story") return;
  $("yearcard").classList.toggle("closed", !yearCardOpen);
  const w = windowFor(year), r = aroundYear(events, year, w, 2), snap = snapshotFor(snaps, year);
  const list = (title: string, xs: HistEvent[], f: (e: HistEvent) => string) => xs.length
    ? `<div><h4>${title}</h4><ul>${xs.map((e) => `<li${e.kind === "event" && e.lat !== null ? ` class="yc-ev" data-ev="${e.id}" tabindex="0"` : ""}>${esc(e.name)} <span>${f(e)}</span></li>`).join("")}</ul></div>` : "";
  $("yearcard").innerHTML = `<button class="yc-toggle" aria-label="${yearCardOpen ? "Hide" : "Show"} what happened around this year">${yearCardOpen ? "–" : "+"}</button><p class="yc-year">${formatYear(year)}</p>
    <p class="yc-sub">${usesCShapes() ? `borders on 1 July ${Math.min(year, CS_LAST)} (CShapes)` : snap ? `borders as mapped in ${formatYear(snap.year)}` : "before the first border map"} · within ${w} years</p>
    <div class="yc-cols">${list("Fell", r.fell, (e) => formatYear(e.to))}${list("Rose", r.rose, (e) => formatYear(e.from))}${list("Happened", r.happened, (e) => formatYear(e.from))}</div>`;
}

// ---------------- map interaction ----------------
const zoomer = zoom<SVGSVGElement, unknown>().scaleExtent([1, 40]).on("zoom", (e) => { transform = e.transform; applyTransform(); })
  .on("end", () => updateHereFromView());
select(mSvg).call(zoomer).on("dblclick.zoom", null);
function fitTo(lonlats: [number, number][]) {
  if (!lonlats.length) return;
  const k0 = transform.k, x0 = transform.x, y0 = transform.y;
  const base = lonlats.map((ll) => projection(ll)).filter(Boolean).map((xy) => [(xy![0] - x0) / k0, (xy![1] - y0) / k0]);
  if (!base.length) return;
  const xs = base.map((p) => p[0]), ys = base.map((p) => p[1]);
  const [minX, maxX, minY, maxY] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  const k = Math.max(1, Math.min(24, 0.7 * Math.min(MW / Math.max(80, maxX - minX), MH / Math.max(80, maxY - minY))));
  const t = zoomIdentity.translate(MW / 2 - (k * (minX + maxX)) / 2, MH / 2 - (k * (minY + maxY)) / 2).scale(k);
  const s = select(mSvg);
  fitting = true;
  (reducedMotion ? s : (s.transition().duration(700) as any)).call(zoomer.transform, t);
}
const lonlatAt = (e: MouseEvent) => {
  const r = mSvg.getBoundingClientRect();
  const ll = projection.invert!([e.clientX - r.left, e.clientY - r.top]);
  return ll && !Number.isNaN(ll[0]) ? ll : null;
};
let down = [0, 0], hoverRaf = 0;
mSvg.addEventListener("pointerdown", (e) => { down = [e.clientX, e.clientY]; });
mSvg.addEventListener("pointermove", (e) => {
  if ((e.target as Element).closest?.(".dot, .ev, .t-node, .t-line, .chg-m, .art-m, .spr-m, .here-card, .gen-m")) return;
  cancelAnimationFrame(hoverRaf);
  hoverRaf = requestAnimationFrame(() => {
    const ll = lonlatAt(e);
    // zoomed in on Israel and the Palestinian territories, the detail layer under the cursor gives its own note
    if (ll && transform.k >= 5 && year >= PAL_START) {
      const r = mSvg.getBoundingClientRect();
      const l = palestineHit(projection, year + 0.5, e.clientX - r.left, e.clientY - r.top);
      if (l) { tip(l.label, [l.note, `Source: ${l.source}`].filter(Boolean).join(" ")); return; }
    }
    if (ll && (layers.disputes || layers.un)) {
      const cy = Math.min(Math.round(year), CS_LAST) + 0.5;
      const under = CS.features.find((f: any) => f.s <= cy && cy < f.e && geoContains(f.g, ll as [number, number]));
      const rt = rightsTip(ll as [number, number], under?.n ?? null);
      if (rt) { tip(rt.title, rt.body); return; }
    }
    if (usesCShapes()) {
      const u = ll ? cshapesAt().find((f: any) => geoContains(f.g, ll as [number, number])) ?? null : null;
      if (u !== hoverUnit) {
        hoverUnit = u; drawMap();
        const un = u ? nameAt(u.n, cshapesYear()) : "";
        const imp = layers.imperial && ll ? imperialText(ll as [number, number]) : "";
        const rel = [u && layers.religion ? religionText(u) : u && layers.regime ? regimeText(u) : "", imp].filter(Boolean).join(". ");
        if (u?.note) tip(un, `${u.note} Borders in ${Math.min(year, CS_LAST)} (CShapes 2.0; this outline from Natural Earth).${rel ? " " + rel : ""}`);
        else if (u) { const r = ruledBy(u); tip(un, (r ? `ruled by ${FL.colonial.rulers[r].name} in ${Math.min(year, CS_LAST)} (COLDAT)` : `borders in ${Math.min(year, CS_LAST)} (CShapes 2.0)`) + (rel ? ". " + rel : "") + (mode === "explore" ? (transform.k < HERE_K ? " · click to zoom in" : " · click for its details") : "")); }
        else tip();
      }
      return;
    }
    const f = ll && layers.rulers ? regionAt(snapshotFor(snaps, year), ll[1], ll[0]) : null;
    if (f !== hoverFeature) {
      hoverFeature = f;
      if (!sel || sel.type === "living" || sel.type === "country") drawMap();
      if (f) { const pol = polities.get(f.key); tip(polityLabel(f.name, f.subjecto), pol ? `on the maps ${formatYear(pol.first)} – ${formatYear(pol.last)} · click for its story` : ""); }
      else tip();
    }
  });
});
mSvg.addEventListener("pointerleave", () => { hoverFeature = null; hoverUnit = null; tip(); if (!sel) drawMap(); });
mSvg.addEventListener("click", (e) => {
  if (Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 4) return;
  if ((e.target as Element).closest?.(".dot, .ev, .t-node, .t-line, .chg-m, .mw-m, .art-m, .spr-m, .here-card, .gen-m")) return;
  // first click zooms to the country; once zoomed in, a click opens the territory's details in the drawer
  if (mode === "story" || transform.k < HERE_K) {
    const ll = lonlatAt(e); if (ll) openRegion(ll as [number, number]);
    return;
  }
  const id = (e.target as Element).getAttribute?.("data-id");
  if (id) return selectSite(byId.get(id)!);
  const ll = lonlatAt(e);
  if (!ll) return;
  if (layers.traditions) {
    const c = countries.find((c) => geoContains(c as any, ll));
    if (c) { sel = { type: "country", iso: isoOf(c) }; point = null; refresh(); return; }
  }
  const f = regionAt(snapshotFor(snaps, year), ll[1], ll[0]);
  point = { lat: ll[1], lon: ll[0], label: `${ll[1].toFixed(1)}°, ${ll[0].toFixed(1)}°` };
  sel = f ? { type: "polity", key: f.key } : null;
  setHere(ll as [number, number]);
  refresh();
});

// ---------------- "Here": the present-day country you are zoomed into, through the whole timeline ----------------
// Its history is a lane in the time deck (who held most of its land, and the next largest part, on every border map),
// a card on the map gives the year's holder and the changes around it, and the drawer holds the full list.
const HERE_K = 2.5;
const RD = {
  snaps, geoOf, cs: CS.features, csLast: CS_LAST, land: landGeo, rulerColors: RULER_COLOR,
  csRule: (f: any, y: number) => { const r = f.rule.find((x: any) => x[1] <= y && y <= x[2]); return r ? r[0] : null; },
};
type Here = { key: string; area: Area; lanes: [Seg[], Seg[]]; box: Box; changes: Change[]; geo: any };
let here: Here | null = null, fitting = false;
function countryAt(ll: [number, number]): any | null {
  const cy = CS_LAST + 0.5;
  return CS.features.find((f: any) => f.s <= cy && cy < f.e && geoContains(f.g, ll)) ?? null;
}
function setHere(ll: [number, number]) {
  const u = countryAt(ll);
  if (!u) { if (here) { here = null; drawTimeline(); drawMap(); } return; }
  if (here?.key === u.n) return;
  const area = areaFor(RD, ll);
  const xs = area.pts.map((p) => p[0]), ys = area.pts.map((p) => p[1]);
  const box: Box = [Math.min(...xs) - 0.5, Math.min(...ys) - 0.5, Math.max(...xs) + 0.5, Math.max(...ys) + 0.5];
  here = { key: u.n, area, lanes: bandFor(RD, area), box, changes: changesInBox(box), geo: u.g };
  drawTimeline(); drawMap();
  if (sel?.type === "here") showPanel();
}
function updateHereFromView() {
  if (fitting) { fitting = false; return; }      // a zoom to a clicked country keeps that country
  if (transform.k < HERE_K) { if (here) { here = null; if (sel?.type === "here") { sel = null; showPanel(); } drawTimeline(); drawMap(); } return; }
  const ll = projection.invert!([MW / 2, MH / 2]);
  if (ll) setHere(ll as [number, number]);
}
/** Zoom to the present-day country around a point (or the clicked territory at sea), and tell its history. */
function openRegion(ll: [number, number], c?: Change) {
  if (c) setYear(Math.ceil(c.y1));
  const u = countryAt(ll);
  setHere(ll);
  if (here && u) {
    const [w, s0, e0, n] = here.box;
    fitTo([[w, s0], [e0, n], [w, n], [e0, s0]]);
  } else fitTo([[ll[0] - 6, ll[1] - 4], [ll[0] + 6, ll[1] + 4]]);
}
const segAt = (lane: Seg[], y: number) => lane.find((s) => s.from <= y && y < s.to && s.name) ?? null;
const hereName = () => (here ? (here.area.present ? `present-day ${here.area.name}` : here.area.name) : "");
function hereCardHtml(): string {
  if (!here) return "";
  const y = Math.round(year), a0 = segAt(here.lanes[0], y), a1 = segAt(here.lanes[1], y);
  const prev = [...here.changes].reverse().find((c) => c.y1 <= y + 0.999), next = here.changes.find((c) => c.y1 > y + 0.999);
  const btn = (c: Change) => `<button data-y="${Math.ceil(c.y1)}">${esc(changeTitle(c, 2))}, ${esc(changeWhen(c))}</button>`;
  return `<p class="hc-eyebrow">Here · ${esc(formatYear(y))}</p><p class="hc-title">${esc(here.area.name)}</p>
    <p>${a0 ? `Most of its land: <b>${esc(a0.name!)}</b>${a0.power && a0.power !== a0.name ? ` (${esc(a0.power)})` : ""}, ${Math.round(a0.share * 100)}%` : "No territory recorded on this map"}${a1 ? `; next ${esc(a1.name!)} ${Math.round(a1.share * 100)}%` : ""}</p>
    ${layers.regime ? regimeHereLine(y) : ""}
    ${layers.imperial ? imperialHereLine(y) : ""}
    ${layers.un && unAt(y).get(here.key) ? `<p class="hc-un">UN human rights scrutiny: ${esc(unAt(y).get(here.key)!.join("; "))}</p>` : ""}
    ${prev ? `<p class="hc-row"><span>Latest change</span> ${btn(prev)}</p>` : ""}${next ? `<p class="hc-row"><span>Next change</span> ${btn(next)}</p>` : ""}
    <button class="hc-more">Its whole history</button>`;
}
function drawHereCard() {
  const card = $("herecard");
  if (!here || transform.k < HERE_K) { card.hidden = true; return; }
  card.hidden = false; card.innerHTML = hereCardHtml();
  // beside the country's east edge, kept inside the map
  const xy = projection([here.box[2], (here.box[1] + here.box[3]) / 2]);
  const w = card.offsetWidth || 260, h = card.offsetHeight || 140;
  const legendH = legendOpen ? ($("legend").offsetHeight || 0) + 16 : 40;  // keep clear of the legend in the corner
  const x = Math.max(8, Math.min(MW - w - 8, (xy?.[0] ?? MW - w) + 12)), yy = Math.max(8, Math.min(MH - h - legendH, (xy?.[1] ?? 40) - h / 2));
  card.style.left = `${x}px`; card.style.top = `${yy}px`;
}
$("herecard").addEventListener("click", (e) => {
  const t = e.target as HTMLElement;
  const b = t.closest<HTMLElement>("[data-y]"); if (b) { setYear(Number(b.dataset.y)); return; }
  if (t.closest(".hc-more")) { sel = { type: "here" }; showPanel(); }
});
function hereHtml(): string {
  if (!here) return "";
  const rows = here.lanes[0].filter((s) => s.name).map((s) => `<li><button data-year="${s.from}"><span class="muted">${esc(formatYear(s.from))}–${esc(formatYear(Math.min(PRESENT, s.to)))}</span> <b>${esc(s.name!)}</b>${s.power && s.power !== s.name ? ` <span class="muted">(${esc(s.power)})</span>` : ""} <span class="muted">· up to ${Math.round(s.share * 100)}%</span></button></li>`).join("");
  const ch = here.changes.map((c) => `<li><button data-year="${Math.ceil(c.y1)}"><span class="muted">${esc(changeWhen(c))}</span> <b>${esc(changeTitle(c))}</b></button><p class="muted small">${esc(changeDetail(c).replace(`${changeWhen(c)} · `, "Source: "))}</p></li>`).join("");
  const pal = year >= PAL_START && here.box[0] < PAL.bbox[2] && PAL.bbox[0] < here.box[2] && here.box[1] < PAL.bbox[3] && PAL.bbox[1] < here.box[3];
  return `<p class="eyebrow">Here</p><h2>${esc(here.area.name)}</h2>
    <p class="lead">Who held most of ${esc(hereName())} on each border map (historical-basemaps before 1886, CShapes from 1886), with the largest share of its land each held. The time deck shows the same as a lane: top row the largest holder, bottom row the next.</p>
    <h3>Holders <span class="count">${here.lanes[0].filter((s) => s.name).length}</span></h3><ul class="here-list">${rows}</ul>
    ${pal ? `<h3>Israel and the Palestinian territories, ${esc(formatYear(Math.round(year)))}</h3><div class="pal-cap">${palestineCaption(Math.round(year))}</div><p class="muted small">Zoom in further to see these layers on the map.</p>` : ""}
    ${regimeHistoryHtml()}
    ${imperialHistoryHtml()}
    <h3>Border changes here <span class="count">${here.changes.length}</span></h3><ul class="here-list">${ch || `<li class="muted">The border data records none of at least 20,000 km² (5,000 km² from 1886) here.</li>`}</ul>`;
}
gDots.addEventListener("pointerover", (e) => {
  const id = (e.target as Element).getAttribute?.("data-id"); if (!id) return;
  const p = byId.get(id)!, r = rulerAt(p, year);
  tip(p.name, `${p.countries.join(", ")}${r ? ` · in ${formatYear(year)}: ${polityLabel(r[1], r[2])}` : ""} · click to open`);
});
gDots.addEventListener("pointerout", () => tip());
let mouse = [0, 0];
document.addEventListener("pointermove", (e) => { mouse = [e.clientX, e.clientY]; const t = $("tip"); if (!t.hidden) placeTip(t); });
function placeTip(t: HTMLElement) {
  const r = mapEl.getBoundingClientRect();
  const x = Math.min(mouse[0] - r.left + 14, r.width - t.offsetWidth - 8), y = Math.min(mouse[1] - r.top + 14, r.height - t.offsetHeight - 8);
  t.style.left = `${Math.max(8, x)}px`; t.style.top = `${Math.max(8, y)}px`;
}
function tip(title?: string, body?: string) {
  const t = $("tip");
  if (!title) { t.hidden = true; return; }
  t.hidden = false; t.innerHTML = `<strong>${esc(title)}</strong><span>${esc(body ?? "")}</span>`;
  placeTip(t);
}
$("yearcard").addEventListener("click", (e) => {
  if (!(e.target as Element).closest(".yc-toggle")) return;
  yearCardOpen = !yearCardOpen; $("yearcard").classList.toggle("closed", !yearCardOpen); drawYearCard();
});
$("layers").addEventListener("change", (e) => {
  const t = e.target as HTMLInputElement;
  (layers as any)[t.value] = t.checked;
  // religion and political system both colour the states: one at a time
  const other = t.value === "religion" ? "regime" : t.value === "regime" ? "religion" : null;
  if (other && t.checked && (layers as any)[other]) { (layers as any)[other] = false; const cb = document.querySelector<HTMLInputElement>(`#layers input[value='${other}']`); if (cb) cb.checked = false; }
  if (t.value === "traditions" && !t.checked && sel?.type === "country") sel = null;
  refresh(); drawTimeline();
});

// =====================================================================================
// Strip: who ruled the chosen point, and the timeline with its events lane
// =====================================================================================
const TL_PAD = 26;
function drawStrip() {
  const box = $("strip");
  if (!point || here) { box.hidden = true; return; }  // the Here lane in the deck tells this now
  box.hidden = false;
  const w = box.clientWidth - TL_PAD * 2;
  const x = (y: number) => TL_PAD + timeFrac(y) * w;
  const t = timelineAt(snaps, point.lat, point.lon);
  const rects = t.map((r, i) => {
    const x0 = x(r.year), x1 = x(t[i + 1]?.year ?? PRESENT);
    if (!r.name) return "";
    const wide = x1 - x0 > 70;
    return `<rect x="${x0}" y="16" width="${Math.max(0.8, x1 - x0)}" height="16" fill="${rulerColor(r.power)}" data-year="${r.year}" data-name="${esc(polityLabel(r.name, r.power))}"><title>${formatYear(r.year)}: ${esc(polityLabel(r.name, r.power))}</title></rect>
      ${wide ? `<text x="${x0 + 4}" y="28" class="st-in">${esc(r.name.slice(0, Math.floor((x1 - x0) / 6.3)))}</text>` : ""}`;
  }).join("");
  box.querySelector("svg")!.innerHTML = `<text x="${TL_PAD}" y="11" class="st-lbl">WHO RULED ${esc(point.label.toUpperCase())}</text>
    <rect x="${TL_PAD}" y="16" width="${w}" height="16" class="st-base"/>${rects}
    <line x1="${x(year)}" x2="${x(year)}" y1="12" y2="36" class="st-now"/>`;
}
$("strip").addEventListener("click", (e) => {
  const yr = (e.target as Element).getAttribute?.("data-year");
  const r = $("strip").getBoundingClientRect();
  setYear(yr ? Number(yr) : yearAtFrac((e.clientX - r.left - TL_PAD) / ($("strip").clientWidth - TL_PAD * 2)));
});
const tl = $("timeline");
// ---------------- time deck: one lane per active filter, over the same time axis as the map ----------------
const TL_LEFT = 150, TL_RIGHT = 26;
const COLONIES: [number, number][] = (() => {
  // territories under colonial rule each year (COLDAT, by present-day country), every five years
  const spans = new Map<string, [number, number][]>();
  for (const f of CS.features as any[]) for (const [, s0, e0] of f.rule ?? []) { const l = spans.get(f.n) ?? []; l.push([s0, e0]); spans.set(f.n, l); }
  const out: [number, number][] = [];
  for (let y = 1450; y <= 2020; y += 5) out.push([y, [...spans.values()].filter((l) => l.some(([s0, e0]) => s0 <= y && y <= e0)).length]);
  return out;
})();
const DECK_EVENTS = [...events].filter((e) => e.kind === "event").sort((x, y) => y.links - x.links).slice(0, 220);
const GENOCIDES_ALL = genocidesIn(-5000, 3000);
type Lane = { key: string; label: string; color: string; svg: (x: (y: number) => number, top: number, h: number) => string };
const area = (pts: [number, number][], x: (y: number) => number, top: number, h: number, color: string, title: string) => {
  const max = Math.max(1, ...pts.map((p) => p[1]));
  const d = `M${x(pts[0][0])},${top + h} ` + pts.map(([y, v]) => `L${x(y)},${top + h - (v / max) * h}`).join(" ") + ` L${x(pts[pts.length - 1][0])},${top + h} Z`;
  return `<path d="${d}" fill="${color}" opacity=".35"><title>${esc(title)}</title></path>`;
};
const REGIME_COUNTS = regimeCounts(1789, PRESENT, 2);
const IMPERIAL_COUNTS = imperialCounts(1886, 2019, 1);
const LANES: Lane[] = [
  { key: "changes", label: "Border changes", color: "#444441", svg: (x, t, h) => CHANGES.map((c) =>
    `<line class="deck-mark" data-chg="${c.id}" x1="${x(c.y1)}" x2="${x(c.y1)}" y1="${t + h}" y2="${t + h - Math.min(h, 3 + Math.sqrt(c.km2) / 200)}" stroke="#444441" stroke-width="1.2" opacity=".7"><title>${esc(changeTitle(c))}, ${esc(changeWhen(c))}</title></line>`).join("") },
  { key: "events", label: "Conflicts and treaties", color: "#D85A30", svg: (x, t, h) => DECK_EVENTS.map((e) =>
    `<line class="deck-mark" x1="${x(e.from)}" x2="${x(e.from)}" y1="${t + h}" y2="${t + h - Math.min(h, 3 + e.links / 12)}" stroke="#D85A30" stroke-width="1.3"><title>${esc(e.name)} (${formatYear(e.from)})</title></line>`).join("") },
  { key: "colonial", label: "Colonial rule", color: "#BA7517", svg: (x, t, h) => area(COLONIES, x, t, h, "#BA7517", "Present-day countries under colonial rule (COLDAT), peak " + Math.max(...COLONIES.map((p) => p[1]))) },
  { key: "slavetrade", label: "Slave trade", color: "#712B13", svg: (x, t, h) => {
    const dt = FL.slave_trade.decade_totals as Record<string, number>, max = Math.max(...Object.values(dt));
    return Object.entries(dt).map(([d, v]) => `<rect x="${x(+d)}" y="${t + h - (v / max) * h}" width="${Math.max(1, x(+d + 10) - x(+d) - 0.5)}" height="${(v / max) * h}" fill="#712B13" opacity=".7"><title>${d}s: ${v.toLocaleString("en-US")} people embarked (SlaveVoyages)</title></rect>`).join("");
  } },
  { key: "migration", label: "Migration", color: "#185FA5", svg: (x, t, h) => {
    const wt = FL.migration.world_total as Record<string, number>, max = Math.max(...Object.values(wt));
    return Object.entries(wt).map(([y, v]) => `<rect x="${x(+y) - 2}" y="${t + h - (v / max) * h}" width="4" height="${(v / max) * h}" fill="#185FA5"><title>${y}: ${(v / 1e6).toFixed(0)} million people living outside their country of birth (UN DESA)</title></rect>`).join("");
  } },
  { key: "religion", label: "Religion", color: "#993556", svg: (x, t, h) =>
    `<rect x="${x(1945)}" y="${t + 2}" width="${x(2010) - x(1945)}" height="${h - 4}" fill="#993556" opacity=".3"><title>Religion by country, 1945 to 2010 (World Religion Project)</title></rect>`
    + SPREAD.filter((s) => s.year !== null).map((s) => `<line class="deck-mark" x1="${x(s.year!)}" x2="${x(s.year!)}" y1="${t + 2}" y2="${t + h - 2}" stroke="${REL_COLOR[s.religion] ?? "#888"}" stroke-width="1.2"><title>${esc(s.religion)} in ${esc(s.place)}, ${formatYear(s.year!)} (Wikipedia, quote checked)</title></line>`).join("") },
  { key: "imperial", label: "Imperial or Soviet rule", color: "#7b2d8e", svg: (x, t, h) => {
    const cs = IMPERIAL_COUNTS, mx = Math.max(1, ...cs.map((c) => c.n));
    return `<path d="M${cs.map((c) => `${x(c.year)},${t + h - (c.n / mx) * h}`).join(" L")} L${x(cs.at(-1)!.year)},${t + h} L${x(cs[0].year)},${t + h} Z" fill="#7b2d8e" opacity=".35"><title>Territories under the Ottoman Empire, Russia and the Soviet Union, Japan, the United States and other powers outside COLDAT, per year (most: ${mx})</title></path>`;
  } },
  { key: "regime", label: "Political system", color: "#1f4e79", svg: (x, t, h) => {
    // stacked shares of the states V-Dem rates each year, autocracies at the bottom
    const cs = REGIME_COUNTS, out: string[] = [];
    for (let k = 0; k < 4; k++) {
      const lo = (c: { n: number[] }) => c.n.slice(0, k).reduce((a, b) => a + b, 0) / Math.max(1, c.n.reduce((a, b) => a + b, 0));
      const hi = (c: { n: number[] }) => c.n.slice(0, k + 1).reduce((a, b) => a + b, 0) / Math.max(1, c.n.reduce((a, b) => a + b, 0));
      const top = cs.map((c) => `${x(c.year)},${t + h - hi(c) * h}`).join(" L"), bot = [...cs].reverse().map((c) => `${x(c.year)},${t + h - lo(c) * h}`).join(" L");
      out.push(`<path d="M${top} L${bot} Z" fill="${REGIME_COLOR[k]}" opacity=".75"><title>${esc(REGIME_CATS[k])}: share of the states V-Dem rates each year</title></path>`);
    }
    return out.join("");
  } },
  { key: "disputes", label: "Disputed territories", color: "#2C2C2A", svg: (x, t, h) => {
    const pts: [number, number][] = []; for (let y = 1870; y <= PRESENT; y += 2) pts.push([y, disputesAt(y).length]);
    return area(pts, x, t, h, "#2C2C2A", "Disputed or breakaway areas in force (Natural Earth areas, start years from Wikipedia)")
      + DISPUTES.map((d) => `<line class="deck-mark" x1="${x(d.start)}" x2="${x(d.start)}" y1="${t}" y2="${t + h}" stroke="#2C2C2A" stroke-width="1.2"><title>${esc(d.name)}: from ${formatYear(Math.floor(d.start))}. ${esc(d.note)}</title></line>`).join("");
  } },
  { key: "genocides", label: "Genocides", color: "#791F1F", svg: (x, t, h) => {
    const gs = [...GENOCIDES_ALL].sort((a, b) => a.start - b.start);
    return gs.map((g, i) => { const y0 = t + 2 + (i % 3) * 5; return `<rect class="deck-mark" x="${x(g.start)}" y="${y0}" width="${Math.max(2, x(g.end) - x(g.start))}" height="4" fill="#791F1F"><title>${esc(g.name)}, ${formatYear(g.start)}${g.ongoing ? " to today" : g.end !== g.start ? `–${formatYear(g.end)}` : ""} (Wikidata; recognition of several is disputed)</title></rect>`; }).join("");
  } },
  { key: "un", label: "UN rights scrutiny", color: "#A32D2D", svg: (x, t, h) => area(UN_SERIES, x, t, h, "#A32D2D", "Countries under a UN human rights country mandate or investigation each year (UNOG Library), peak " + Math.max(...UN_SERIES.map((p) => p[1])))
    + INVESTIGATIONS.map((i) => `<line class="deck-mark" x1="${x(i.start)}" x2="${Math.max(x(i.end), x(i.start) + 1)}" y1="${t + 2}" y2="${t + 2}" stroke="#A32D2D" stroke-width="2"><title>${i.ongoing ? `since ${i.start}` : i.start === i.end ? i.start : `${i.start} to ${i.end}`}: ${esc(i.name)}</title></line>`).join("") },
  { key: "arts", label: "Art and music", color: "#0F6E56", svg: (x, t, h) => ARTS.filter((a) => a.year !== null && a.place).map((a) =>
    `<line class="deck-mark" data-art="${a.id}" x1="${x(a.year!)}" x2="${x(a.year!)}" y1="${t + h}" y2="${t + h - Math.min(h, 3 + Math.sqrt(a.links) * 1.3)}" stroke="${ART_COLOR[a.kind]}" stroke-width="1.2"><title>${esc(a.name)} (${esc(kindLabel(a).toLowerCase())}), ${formatYear(a.year!)}</title></line>`).join("") },
];
/** The Here lane: who held most of the country you are zoomed into (top row) and the next largest part (bottom row). */
function hereLaneSvg(x: (y: number) => number, t: number, w: number): string {
  if (!here) return "";
  const col = (s: Seg) => { const r = (s.power ?? "").replace(/^ruled by /, "").toLowerCase(); return s.from >= 1886 && RULER_COLOR[r] ? RULER_COLOR[r] : rulerColor(s.power ?? s.name); };
  const row = (lane: Seg[], y0: number, h: number) => lane.filter((s) => s.name).map((s) => {
    const x0 = x(s.from), x1 = x(Math.min(PRESENT, s.to));
    return `<rect class="deck-mark" data-year="${s.from}" x="${x0}" y="${y0}" width="${Math.max(1, x1 - x0 - 0.5)}" height="${h}" fill="${col(s)}" opacity="${(0.45 + 0.5 * Math.min(1, s.share * 1.5)).toFixed(2)}"><title>${esc(s.name!)}${s.power && s.power !== s.name ? ` (${esc(s.power)})` : ""}: ${esc(formatYear(s.from))} to ${esc(formatYear(Math.min(PRESENT, s.to)))}, up to ${Math.round(s.share * 100)}% of ${esc(hereName())}</title></rect>`
      + (x1 - x0 > s.name!.length * 5.4 && h > 10 ? `<text x="${x0 + 3}" y="${y0 + h - 3}" class="deck-here-txt">${esc(s.name!)}</text>` : "");
  }).join("");
  const name = `Here: ${here.area.name}`;
  return `<g class="deck-here"><text x="${TL_LEFT - 12}" y="${t + 13}" text-anchor="end" class="deck-lane-lbl here" data-lane="here"><title>Open its whole history</title>${esc(name.length > 22 ? name.slice(0, 21) + "…" : name)}</text>
    <rect x="${TL_LEFT}" y="${t}" width="${w}" height="21" class="deck-lane-bg"/>${row(here.lanes[0], t, 13)}${row(here.lanes[1], t + 15, 6)}</g>`;
}
function drawTimeline() {
  const W = tl.clientWidth, w = W - TL_LEFT - TL_RIGHT;
  if (w <= 0) return;
  const x = (y: number) => TL_LEFT + timeFrac(y) * w;
  const snap = snapshotFor(snaps, year);
  const all = [-3000, -2000, -1000, -500, 1, 500, 1000, 1200, 1400, 1500, 1600, 1700, 1800, 1850, 1900, 1925, 1950, 1975, 2000];
  const lab: number[] = [];
  const lw = (y: number) => (y < 0 ? 52 : 30);  // "2000 BCE" needs more room than "1950"
  for (const y of all) if (!lab.length || x(y) - x(lab[lab.length - 1]) >= (lw(y) + lw(lab[lab.length - 1])) / 2 + 10) lab.push(y);
  const on = LANES.filter((l) => (layers as any)[l.key]);
  const LH = 18, GAP = 4;
  const hereH = here ? 26 : 0, top = 4 + hereH;
  const lanesH = on.length * (LH + GAP) + hereH;
  const axisY = top + lanesH + 8;
  const [w0, w1] = changeWindow(year, MAP_YEARS);
  const svg = tl.querySelector("svg")!;
  svg.setAttribute("height", String(axisY + 26));
  svg.innerHTML = `
    <rect x="${x(w0)}" y="0" width="${Math.max(2, x(w1) - x(w0))}" height="${axisY}" class="deck-window"><title>The stretch of time the map shows now</title></rect>
    ${here ? hereLaneSvg(x, 4, w) : ""}
    ${on.map((l, i) => { const t = top + i * (LH + GAP); return `<g class="deck-lane">
      <text x="${TL_LEFT - 12}" y="${t + LH - 5}" text-anchor="end" class="deck-lane-lbl" data-lane="${l.key}"><title>Turn this filter off</title>${esc(l.label)}</text>
      <circle cx="${TL_LEFT - 6}" cy="${t + LH / 2}" r="3" fill="${l.color}"/>
      <rect x="${TL_LEFT}" y="${t}" width="${w}" height="${LH}" class="deck-lane-bg"/>${l.svg(x, t, LH)}</g>`; }).join("")}
    <rect x="${x(1886)}" y="${axisY - 4}" width="${x(PRESENT) - x(1886)}" height="8" class="tl-yearly"><title>Yearly borders from 1886 (CShapes 2.0)</title></rect>
    <line x1="${TL_LEFT}" x2="${TL_LEFT + w}" y1="${axisY}" y2="${axisY}" class="axis"/>
    ${snaps.map((s) => `<circle cx="${x(s.year)}" cy="${axisY}" r="${s === snap ? 4 : 2.2}" class="snap${s === snap ? " cur" : ""}"><title>Border map ${formatYear(s.year)}</title></circle>`).join("")}
    ${lab.map((y) => `<line x1="${x(y)}" x2="${x(y)}" y1="${axisY + 2}" y2="${axisY + 6}" class="tl-tick"/><text x="${x(y)}" y="${axisY + 18}" class="tl-lbl">${y === 1 ? "1 CE" : formatYear(y)}</text>`).join("")}
    <text x="${TL_LEFT - 12}" y="${axisY + 4}" text-anchor="end" class="deck-year">${esc(formatYear(Math.round(year)))}</text>
    <g transform="translate(${x(year)},0)" class="handle"><line y1="0" y2="${axisY + 6}"/></g>`;
}
const yearAt = (clientX: number) => { const r = tl.getBoundingClientRect(); return yearAtFrac(Math.max(0, Math.min(1, (clientX - r.left - TL_LEFT) / (tl.clientWidth - TL_LEFT - TL_RIGHT)))); };
tl.addEventListener("pointerdown", (e) => {
  const t = e.target as Element;
  const lane = t.closest?.("[data-lane]")?.getAttribute("data-lane");
  if (lane === "here") { sel = { type: "here" }; showPanel(); return; }
  if (lane) {  // a lane's label turns its filter off
    (layers as any)[lane] = false; syncChips(); refresh(); drawTimeline(); return;
  }
  const r = tl.getBoundingClientRect(); if (e.clientX - r.left < TL_LEFT - 4) return;
  dragging = true; tl.setPointerCapture(e.pointerId); setYear(yearAt(e.clientX));
});
tl.addEventListener("click", (e) => {
  const t = e.target as Element;
  const art = t.closest?.("[data-art]")?.getAttribute("data-art");
  if (art) { selectArt(art); return; }
  const chg = t.closest?.("[data-chg]")?.getAttribute("data-chg");
  if (chg) { const c = CHANGES.find((x) => x.id === chg); if (c) openRegion(c.at as [number, number], c); }
});
tl.addEventListener("pointermove", (e) => { if (dragging) setYear(yearAt(e.clientX)); });
tl.addEventListener("pointerup", () => { dragging = false; drawChanges(); });
tl.addEventListener("keydown", (e) => {
  const i = snaps.indexOf(snapshotFor(snaps, year) ?? snaps[0]);
  if (e.key === "ArrowRight") setYear(snaps[Math.min(snaps.length - 1, i + 1)].year);
  else if (e.key === "ArrowLeft") setYear(snaps[Math.max(0, i - 1)].year);
  else return;
  e.preventDefault();
});
let playing = false, last = 0;
$("play").addEventListener("click", () => {
  if (mode === "story") { storyPlaying ? (stopStory(), showStory()) : playStory(); return; }
  playing = !playing; $("play").textContent = playing ? "Pause" : "Play"; $("play").setAttribute("aria-pressed", String(playing));
  if (playing && year >= PRESENT) setYear(EARLIEST);
  last = performance.now(); if (playing) requestAnimationFrame(tick);
});
/** Seconds each border map stays on screen during playback. Every map gets the same time, however many years it spans. */
const SECONDS_PER_MAP: Record<string, number> = { slow: 6, normal: 3.5, fast: 1.5 };
function tick(now: number) {
  if (!playing) return;
  const secs = SECONDS_PER_MAP[($("speed") as HTMLSelectElement).value] ?? 3.5;
  const i = snaps.indexOf(snapshotFor(snaps, year) ?? snaps[0]);
  const from = snaps[i].year, to = i + 1 < snaps.length ? snaps[i + 1].year : PRESENT;
  const yearsPerMs = Math.max(1, to - from) / (secs * 1000);
  setYear(Math.min(PRESENT, year + (now - last) * yearsPerMs)); last = now;
  if (year >= PRESENT) { playing = false; $("play").textContent = "Play"; $("play").setAttribute("aria-pressed", "false"); return; }
  requestAnimationFrame(tick);
}
let lastSnap: number | null = null;
function setYear(y: number) {
  const before = year;
  year = Math.max(EARLIEST, Math.min(PRESENT, y));
  if (Math.abs(year - before) > 100) gFlash.replaceChildren();  // a jump clears the rings of the years left behind
  flashChanges(before, year); flashShifts(before, year);
  tl.setAttribute("aria-valuenow", String(year)); tl.setAttribute("aria-valuetext", formatYear(year));
  drawTimeline(); drawStrip(); drawMap();
  if (mode === "story") {
    const i = stepFor(CHAPTERS[chapter], year);
    if (i !== step) { step = i; drawMap(); showStory(); }
    return;
  }
  const s = snapshotFor(snaps, year)?.year ?? null;
  if (s !== lastSnap) { lastSnap = s; showPanel(); } else updateChartCursor();
}

// =====================================================================================
// Story mode
// =====================================================================================
function setChapter(i: number, play = false, keepYear = true) {
  stopStory();
  chapter = Math.max(0, Math.min(CHAPTERS.length - 1, i)); step = 0;
  const c = CHAPTERS[chapter];
  for (const k of Object.keys(layers)) (layers as any)[k] = c.layers.includes(k) || (k === "rulers") || k === "changes";
  syncChips();
  sel = null; point = null; showPanel();
  // one timeline: a chapter that covers the year you are in opens at that year, so switching thread keeps the moment
  const span = c.years.length > 1 ? c.years[c.years.length - 1] - c.years[c.years.length - 2] : 100;
  if (keepYear && year >= c.years[0] && year < c.years[c.years.length - 1] + span) step = stepFor(c, year);
  year = c.years[step]; setYear(year); drawMap(); showStory();
  if (play) playStory();
}
function setStep(i: number) {
  const c = CHAPTERS[chapter];
  step = Math.max(0, Math.min(c.years.length - 1, i));
  year = c.years[step]; drawTimeline(); drawMap(); showStory();
}
function stopStory() { storyPlaying = false; clearTimeout(storyTimer); }
function playStory() {
  const c = CHAPTERS[chapter];
  if (step >= c.years.length - 1) setStep(0);
  storyPlaying = true; showStory();
  const secs = SECONDS_PER_MAP[($("speed") as HTMLSelectElement).value] ?? 3.5;
  const next = () => {
    if (!storyPlaying) return;
    if (step >= CHAPTERS[chapter].years.length - 1) {
      // the story runs on: the next chapter picks up at the same year when it covers it, else at its start
      if (chapter >= CHAPTERS.length - 1) { stopStory(); showStory(); return; }
      setChapter(chapter + 1, false, true); storyPlaying = true; showStory();
    } else setStep(step + 1);
    storyTimer = window.setTimeout(next, (reducedMotion ? 2 : 1) * secs * 1000);
  };
  storyTimer = window.setTimeout(next, secs * 1000);
}
function showStory() {
  const cap = $("caption");
  cap.hidden = mode !== "story";
  if (mode === "story") cap.innerHTML = captionHtml(chapter, step, storyPlaying);
}
$("caption").addEventListener("click", (e) => {
  if ((e.target as HTMLElement).closest("#cap-close")) { setMode("explore"); return; }
  if (mode !== "story") return;
  const t = e.target as HTMLElement;
  const ch = t.closest("[data-ch]") as HTMLElement | null, st = t.closest("[data-step]") as HTMLElement | null;
  const claim = t.closest(".st-claim") as HTMLElement | null;
  const mw = t.closest("[data-mw]") as HTMLElement | null;
  if (mw) return followMeanwhile(Number(mw.dataset.mw));
  if (ch) setChapter(Number(ch.dataset.ch));
  else if (st) { stopStory(); setStep(Number(st.dataset.step)); }
  else if (t.closest("#st-prev")) { stopStory(); setStep(step - 1); }
  else if (t.closest("#st-next")) { stopStory(); setStep(step + 1); }
  else if (t.closest("#st-play")) { storyPlaying ? (stopStory(), showStory()) : playStory(); }
  else if (claim) {
    const why = claim.nextElementSibling as HTMLElement, open = claim.getAttribute("aria-expanded") === "true";
    claim.setAttribute("aria-expanded", String(!open)); why.hidden = open;
  }
});
$("caption").addEventListener("pointerover", (e) => {
  if (mode !== "story") return;
  const mw = (e.target as HTMLElement).closest?.("[data-mw]") as HTMLElement | null;
  const i = mw ? Number(mw.dataset.mw) : -1;
  if (i !== mwHot) { mwHot = i; drawMeanwhile(); }
});
function syncChips() {
  $("layers").querySelectorAll("input").forEach((i) => ((i as HTMLInputElement).checked = !!(layers as any)[(i as HTMLInputElement).value]));
}
/** Explore is the map itself; a tour is a guided run over the same map. Ending a tour keeps the year you reached and
 *  brings back the filters you had. */
function setMode(m: "story" | "explore", tour = chapter) {
  stopStory(); playing = false; $("play").textContent = "Play";
  if (mode === "explore") Object.assign(EXPLORE_LAYERS, layers);
  mode = m;
  document.body.dataset.mode = m;
  $("tab-story").setAttribute("aria-selected", String(m === "story"));
  $("tab-map").setAttribute("aria-selected", String(m === "explore"));
  if (m === "story") setChapter(tour, false, false);
  else {
    Object.assign(layers, EXPLORE_LAYERS); syncChips();
    sel = null; point = null; showStory(); drawMap(); drawTimeline(); showPanel();
  }
}
// Tours menu: the five chapters as guided runs over the one map
const tourMenu = $("tour-menu");
tourMenu.innerHTML = CHAPTERS.map((c, i) => `<button role="menuitem" data-tour="${i}"><b>${i + 1}</b><span>${esc(c.title)}</span><span class="muted">${esc(stepLabel(c, 0))} – ${esc(stepLabel(c, c.years.length - 1))}</span></button>`).join("");
tourMenu.addEventListener("click", (e) => {
  const b = (e.target as HTMLElement).closest<HTMLElement>("[data-tour]"); if (!b) return;
  tourMenu.hidden = true; $("tab-story").setAttribute("aria-expanded", "false");
  showTab("story", Number(b.dataset.tour));
});
document.addEventListener("click", (e) => {
  if (!tourMenu.hidden && !(e.target as HTMLElement).closest("#tour-menu, #tab-story")) { tourMenu.hidden = true; $("tab-story").setAttribute("aria-expanded", "false"); }
});

// =====================================================================================
// Panel
// =====================================================================================
function areaChart(pol: Polity, width: number) {
  const H = 90, pad = 4;
  const x0 = pol.first, x1 = Math.max(pol.last, pol.first + 1);
  const max = Math.max(...pol.series.map((r) => r[1]));
  const X = (y: number) => pad + ((y - x0) / (x1 - x0)) * (width - pad * 2);
  const Y = (v: number) => H - 14 - (v / max) * (H - 30);
  const color = rulerColor(snaps.flatMap((s) => s.features).find((f) => f.key === pol.key)?.subjecto ?? pol.key);
  const pts = pol.series.map(([y, v]) => [X(y), Y(v)]);
  const line = pts.map((p, i) => `${i ? "L" : "M"}${p[0]},${p[1]}`).join("");
  const area = `${line} L${pts[pts.length - 1][0]},${H - 14} L${pts[0][0]},${H - 14} Z`;
  const peak = pol.series.reduce((m, r) => (r[1] > m[1] ? r : m));
  return `<svg class="achart" viewBox="0 0 ${width} ${H}" width="100%" data-x0="${x0}" data-x1="${x1}" data-w="${width}">
    <path d="${area}" fill="${color}" opacity="0.25"/><path d="${line}" fill="none" stroke="${color}" stroke-width="2"/>
    ${pol.series.map(([y, v]) => `<circle cx="${X(y)}" cy="${Y(v)}" r="3.5" fill="${color}" data-year="${y}"><title>${formatYear(y)}: ${fmtArea(v)}</title></circle>`).join("")}
    <text x="${X(peak[0])}" y="${Y(peak[1]) - 7}" class="ac-peak" text-anchor="${X(peak[0]) < width * 0.25 ? "start" : X(peak[0]) > width * 0.75 ? "end" : "middle"}">peak ${fmtArea(peak[1])}, ${formatYear(peak[0])}</text>
    <text x="${pad}" y="${H - 2}" class="ac-ax">${formatYear(x0)}</text><text x="${width - pad}" y="${H - 2}" class="ac-ax" text-anchor="end">${formatYear(x1)}</text>
    <line class="ac-now" x1="${X(Math.min(x1, Math.max(x0, year)))}" x2="${X(Math.min(x1, Math.max(x0, year)))}" y1="4" y2="${H - 14}" ${year < x0 || year > x1 ? 'opacity="0"' : ""}/></svg>`;
}
function updateChartCursor() {
  document.querySelectorAll<SVGLineElement>(".achart .ac-now").forEach((l) => {
    const svg = l.ownerSVGElement as SVGSVGElement, x0 = Number(svg.dataset.x0), x1 = Number(svg.dataset.x1), w = Number(svg.dataset.w);
    const v = String(4 + ((Math.min(x1, Math.max(x0, year)) - x0) / (x1 - x0)) * (w - 8));
    l.setAttribute("x1", v); l.setAttribute("x2", v); l.setAttribute("opacity", year < x0 || year > x1 ? "0" : "1");
  });
}
const panelW = () => Math.max(240, $("panel").clientWidth - 48);
function polityChips(xs: { key: string; share: number }[], year: number | null = null, relation = "") {
  return xs.length ? xs.map((b) => `<button class="chip" data-polity="${esc(b.key)}"${year !== null ? ` data-nyear="${year}" data-rel="${relation}"` : ""}>${esc(b.key)} <span class="muted">${Math.round(b.share * 100)}%</span></button>`).join("")
    : `<span class="muted small">none mapped</span>`;
}
function eventsList(xs: HistEvent[], limit = 10) {
  if (!xs.length) return `<p class="muted small">None recorded.</p>`;
  return `<ol class="evlist">${xs.slice(0, limit).map((e) => `<li data-year="${e.from}"><span>${formatYear(e.from)}</span>${esc(e.name)} <em>${esc(e.type ?? "")}</em> ${a(e.wikipedia, "↗")}</li>`).join("")}</ol>
    ${xs.length > limit ? `<p class="muted small">and ${xs.length - limit} more</p>` : ""}`;
}
// Notes for territories the border sources draw inside another state and the build cuts out (scripts/build_data.py)
const TERRITORY_NOTES: Record<string, string> = Object.fromEntries((cshapesData as any).features.filter((f: any) => f.note).map((f: any) => [f.n, f.note]));
function polityHtml(key: string, compact = false) {
  const pol = polities.get(key);
  if (!pol) return `<p class="muted small">No border-map history for ${esc(key)}.</p>`;
  const ev = eventsInside(events, snaps, pol);
  const now = areaAt(pol, snaps, year);
  return `${compact ? `<h3>${esc(key)}</h3>` : ""}
    <p class="sub">On the maps ${formatYear(pol.first)} – ${formatYear(pol.last)}${now ? ` · in ${formatYear(year)}: ${fmtArea(now)}` : ` · not on the ${formatYear(snapshotFor(snaps, year)?.year ?? year)} map`}</p>
    ${pol.names.length > 1 ? `<p class="muted small">Mapped as ${pol.names.map(esc).join(", ")}.</p>` : ""}
    ${TERRITORY_NOTES[key] ? `<p class="small">${esc(TERRITORY_NOTES[key])} The source map draws this land inside Israel; it is cut out here from the Natural Earth outline.</p>` : ""}
    ${areaChart(pol, panelW())}
    <p class="muted small">Area on each map. Click a dot to set the year.</p>
    ${(() => { const ny = neighborYears(pol); return `<div class="flow"><div><h4>Came before${ny.before !== null ? ` · ${formatYear(ny.before)} map` : ""}</h4>${polityChips(pol.before, ny.before, "came before")}</div><div><h4>Came after${ny.after !== null ? ` · ${formatYear(ny.after)} map` : ""}</h4>${polityChips(pol.after, ny.after, "came after")}</div></div>
    <p class="muted small"><b>Came before:</b> territories on the ${ny.before !== null ? formatYear(ny.before) : "previous"} map that covered the land ${esc(key)} holds when it first appears (${formatYear(ny.first)} map), with the share of that land each covered. <b>Came after:</b> the same on the ${ny.after !== null ? formatYear(ny.after) : "next"} map, for its last major extent (${formatYear(ny.lastMajor)} map). Hover a name to outline it on the map; click it to open it.</p>`; })()}

    ${compact ? "" : `<h3>Events inside it <span class="count">${ev.length}</span></h3>${eventsList(ev, 12)}`}`;
}
function sharedLivingHtml(cs: string[]) {
  const xs = sharedAcrossBorders(living, cs);
  if (!xs.length) return `<p class="muted small">None listed.</p>`;
  return `<ul class="shared">${xs.slice(0, 8).map((x) => `<li><button data-id="${x.id}"><span class="sh-name">${esc(x.name)}</span>
    <span class="muted small">with ${x.countries.length - 1} other countr${x.countries.length > 2 ? "ies" : "y"}: ${esc(x.countries.filter((c) => !cs.includes(c)).slice(0, 5).join(", "))}${x.countries.length > 6 ? "…" : ""}</span></button></li>`).join("")}</ul>`;
}
function connectionsHtml(p: Place) {
  const ls = linksFor(p.id, links);
  if (!ls.length) return `<p class="muted small">None yet. Run the agent for this site: <code>run ${esc(p.id)}</code></p>`;
  return ls.map((l) => {
    const other = byId.get(l.source_id === p.id ? l.target_id : l.source_id);
    const st = VERDICT_STYLE[l.verdict];
    return `<details class="conn"><summary><span class="pill" style="--c:${st.color}">${st.label}</span> <b>${esc(l.theme)}</b> <span class="muted">· ${esc(short(other?.name ?? "?"))}</span></summary>
      <p>${esc(l.summary)}</p><ul>${l.results.map((r) => `<li><span class="pill sm" style="--c:${VERDICT_STYLE[r.verdict].color}">${r.verdict}</span> ${esc(r.claim.text)}
      <div class="muted small">${esc(r.reason)}</div>${r.evidence.map((e) => `<blockquote>${esc(e.quote.slice(0, 260))} ${a(e.source.startsWith("http") ? e.source : null, "source")}</blockquote>`).join("")}</li>`).join("")}</ul></details>`;
  }).join("");
}

function showPanel() {
  const open = !!(sel || point);
  $("panel").hidden = !open;
  if (!open) return;
  renderPanel();
  if (sel || point) {
    const head = document.createElement("div");
    head.className = "panel-head";
    head.innerHTML = `<button class="close" aria-label="Close and show the whole map">×</button>`;
    $("panel").prepend(head);
  }
}
function renderPanel() {
  const pnl = $("panel");
  if (sel?.type === "art") { pnl.innerHTML = artHtml(sel.id); return; }
  if (sel?.type === "here") { pnl.innerHTML = hereHtml(); return; }
  if (sel?.type === "polity") {
    pnl.innerHTML = `<p class="eyebrow">Territory${point ? ` · clicked at ${esc(point.label)}` : ""}</p><h2>${esc(sel.key)}</h2>${polityHtml(sel.key)}`;
    return;
  }
  if (sel?.type === "site") {
    const p = sel.place, r = rulerAt(p, year), key = r?.[1] ? keyOfName.get(r[1]) ?? r[1] : null;
    pnl.innerHTML = `<p class="eyebrow">World Heritage · ${esc(p.category ?? "")}${p.inscribed_year ? ` · inscribed ${p.inscribed_year}` : ""}</p>
      <h2>${esc(short(p.name))}</h2>${short(p.name) !== p.name ? `<p class="sub">${esc(p.name)}</p>` : ""}
      <p class="links">${esc(p.countries.join(", "))} · ${[a(p.unesco_url, "UNESCO"), a(p.wikipedia, "Wikipedia"), a(p.wikidata && `https://www.wikidata.org/wiki/${p.wikidata}`, "Wikidata")].filter(Boolean).join(" · ")}</p>
      <p class="lead">${r ? `In <b>${formatYear(year)}</b> it lay in <b>${esc(polityLabel(r[1], r[2]))}</b>. The strip under the map shows every ruler since 3000 BCE.` : `No mapped polity held it in ${formatYear(year)}.`}</p>
      ${key ? polityHtml(key, true) : ""}
      <h3>Agent connections <span class="count">${linksFor(p.id, links).length}</span></h3>${connectionsHtml(p)}
      <h3>Living heritage shared across borders</h3>${sharedLivingHtml(p.countries)}
      <h3>Events within 400 km</h3>${eventsList(eventsNear(events, p), 8)}`;
    return;
  }
  if (sel?.type === "living") {
    const p = sel.place;
    pnl.innerHTML = `<p class="eyebrow">Living heritage · ${esc(p.list ?? "")}</p><h2>${esc(p.name)}</h2>
      <p class="sub">${p.inscribed_year ? `inscribed ${p.inscribed_year}` : ""}</p>
      <p class="links">${[a(p.unesco_url, "UNESCO"), a(p.wikipedia, "Wikipedia"), a(p.wikidata && `https://www.wikidata.org/wiki/${p.wikidata}`, "Wikidata")].filter(Boolean).join(" · ")}</p>
      <h3>Shared by ${p.countries.length} countr${p.countries.length === 1 ? "y" : "ies"}</h3><div class="chips">${p.countries.map((c) => `<span class="chip">${esc(c)}</span>`).join("")}</div>
      <p class="muted small">Shaded on the map. Countries come from Wikidata and do not always match the states that submitted the nomination.</p>`;
    return;
  }
  if (sel?.type === "country") {
    const iso = sel.iso;
    const mine = living.filter((x) => x.country_iso?.includes(iso));
    const shared = sharedOf(iso).sort((x, y) => (y.country_iso?.length ?? 0) - (x.country_iso?.length ?? 0));
    const partners = pairs.filter(([k]) => k.split("-").includes(iso))
      .map(([k, n]) => ({ iso: k.split("-").find((i) => i !== iso)!, n, names: pairNames.get(k) ?? [] })).sort((x, y) => y.n - x.n);
    pnl.innerHTML = `<p class="eyebrow">Shared traditions</p><h2>${esc(countryName(iso))}</h2>
      <p class="sub">${mine.length} living heritage elements on the UNESCO lists, ${shared.length} of them shared with other countries</p>
      <h3>Its shared traditions <span class="count">${shared.length}</span></h3>
      <ul class="shared">${shared.map((x) => `<li><button data-id="${x.id}"><span class="sh-name">${esc(x.name)}</span>
        <span class="muted small">with ${esc(x.countries.filter((c) => c !== countryName(iso)).slice(0, 6).join(", "))}${x.countries.length > 7 ? ", …" : ""}</span></button></li>`).join("")}</ul>
      <h3>Shares the most with</h3>
      <ol class="partners">${partners.slice(0, 12).map((p) => `<li><b>${esc(countryName(p.iso))}</b> <span class="muted">${p.n}</span><div class="muted small">${esc(p.names.slice(0, 5).join(", "))}${p.names.length > 5 ? ", …" : ""}</div></li>`).join("")}</ol>
      <p class="muted small">Countries come from Wikidata and do not always match the states that submitted the nomination. Lines on the map join countries that share at least two traditions; hover a line to see which.</p>`;
    return;
  }
  const r = aroundYear(events, year, windowFor(year), 6);
  pnl.innerHTML = `<p class="eyebrow">Explore</p>
    <h2>The world through time</h2>
    <p class="lead">Every colored patch is a territory in a historical border map. Hover one to see what it was; click it to see its outline across the maps and the territories that came before and after it.</p>
    <p class="small muted">Turn on layers above the map, drag the timeline, or start from a territory:</p>
    <div class="chips">${["Rome", "Byzantine Empire", "Ottoman Empire", "Abbasid Caliphate", "Mongol Empire", "Inca Empire", "Mughal Empire"].filter((k) => polities.has(k))
      .map((k) => `<button class="chip strong" data-polity="${esc(k)}">${esc(k)}</button>`).join("")}</div>
    <h3>Around ${formatYear(year)}</h3>
    ${r.fell.length ? `<p class="small"><b>Fell:</b> ${r.fell.map((e) => `${esc(e.name)} (${formatYear(e.to)})`).join(", ")}</p>` : ""}
    ${r.rose.length ? `<p class="small"><b>Rose:</b> ${r.rose.map((e) => `${esc(e.name)} (${formatYear(e.from)})`).join(", ")}</p>` : ""}
    ${eventsList(r.happened, 6)}`;
}
const panel = $("panel");
panel.addEventListener("click", (e) => {
  if (mode === "story") return;
  const t = e.target as Element;
  if (t.closest("a")) return;
  if (t.closest("button.close")) { sel = null; point = null; refresh(); return; }
  const ar = t.closest("[data-art]")?.getAttribute("data-art");
  if (ar) return selectArt(ar);
  const pk = t.closest("[data-polity]")?.getAttribute("data-polity");
  if (pk) return selectPolity(pk, true);
  const yr = t.closest("[data-year]")?.getAttribute("data-year");
  if (yr) return setYear(Number(yr));
  const id = t.closest("[data-id]")?.getAttribute("data-id");
  if (id) { const p = byId.get(id)!; p.kind === "intangible" ? selectLiving(p) : selectSite(p); }
});

// hovering a before or after name outlines that territory on its map
panel.addEventListener("pointerover", (e) => {
  const b = (e.target as Element).closest?.("[data-nyear]");
  const next = b ? { key: b.getAttribute("data-polity")!, year: Number(b.getAttribute("data-nyear")), relation: b.getAttribute("data-rel")! } : null;
  if (next?.key === hoverNeighbor?.key && next?.year === hoverNeighbor?.year) return;
  hoverNeighbor = next; drawMap();
});
panel.addEventListener("pointerleave", () => { if (hoverNeighbor) { hoverNeighbor = null; drawMap(); } });

// ---------------- selection ----------------
function refresh() { drawMap(); drawStrip(); showPanel(); $("panel").scrollTop = 0; }
function selectPolity(key: string, jump = false) {
  hoverNeighbor = null;
  const pol = polities.get(key);
  sel = { type: "polity", key }; point = null;
  if (pol && jump && (year < pol.first || year > pol.last)) {
    // jump to its largest extent so the story opens at its height
    year = pol.series.reduce((m, r) => (r[1] > m[1] ? r : m))[0];
  }
  setYear(year); refresh();
  if (pol) fitTo(Object.values(pol.centroids));
}
function selectSite(p: Place) {
  sel = { type: "site", place: p }; point = { lat: p.lat!, lon: p.lon!, label: short(p.name) };
  refresh(); fitTo([[p.lon!, p.lat!], ...linksFor(p.id, links).map((l) => byId.get(l.source_id === p.id ? l.target_id : l.source_id)).filter((q) => q?.lat != null).map((q) => [q!.lon!, q!.lat!] as [number, number])]);
}
function selectLiving(p: Place) {
  sel = { type: "living", place: p }; point = null; refresh();
  fitTo((p.country_iso ?? []).map((i) => centroidOf.get(i)).filter(Boolean) as [number, number][]);
}

// ---------------- search, files, help ----------------
const q = $<HTMLInputElement>("q"), results = $("results");
q.addEventListener("input", () => {
  const n = q.value.trim().toLowerCase();
  const pols = n.length < 2 ? [] : [...polities.values()].filter((p) => p.key.toLowerCase().includes(n) || p.names.some((x) => x.toLowerCase().includes(n)))
    .sort((x, y) => Math.max(...y.series.map((r) => r[1])) - Math.max(...x.series.map((r) => r[1]))).slice(0, 8);
  const arts = n.length < 2 ? [] : [...artById.values()].filter((x) => x.name.toLowerCase().includes(n)).sort((x, y) => y.links - x.links).slice(0, 4);
  results.innerHTML = pols.map((p) => `<li><button data-polity="${esc(p.key)}">${esc(p.key)} <span class="muted">territory · ${formatYear(p.first)} – ${formatYear(p.last)}</span></button></li>`).join("")
    + arts.map((x) => `<li><button data-art="${x.id}">${esc(x.name)} <span class="muted">${kindLabel(x).toLowerCase()}${x.year !== null ? ` · ${formatYear(x.year)}` : ""}</span></button></li>`).join("");
});
results.addEventListener("click", (e) => {
  const b = (e.target as HTMLElement).closest("button");
  if (!b) return;
  results.innerHTML = ""; q.value = "";
  if (b.dataset.polity) return selectPolity(b.dataset.polity, true);
  if (b.dataset.art) { if (mode === "story") setMode("explore"); return selectArt(b.dataset.art); }
});
const updateCount = () => {};
document.addEventListener("keydown", (e) => {
  if (e.key !== "Escape" || $<HTMLDialogElement>("help").open) return;
  if (mode === "story") { stopStory(); showStory(); return; }
  sel = null; point = null; refresh();
});
const help = $<HTMLDialogElement>("help");
$("help-btn").addEventListener("click", () => help.showModal());
$("help-close").addEventListener("click", () => help.close());

// ---------------- tabs: the map, and the evaluation of the verifier ----------------
let dataRendered = false;
function showTab(which: "story" | "map" | "data", tour = chapter) {
  $("dataview").hidden = which !== "data";
  (document.querySelector("main.layout") as HTMLElement).hidden = which === "data";
  $("tab-data").setAttribute("aria-selected", String(which === "data"));
  if (which === "data") {
    $("tab-story").setAttribute("aria-selected", "false"); $("tab-map").setAttribute("aria-selected", "false"); stopStory();
    if (!dataRendered) { renderEvaluation($("dataview"), links, (id) => byId.get(id)?.name ?? id); dataRendered = true; }
    return;
  }
  mapLayout(); drawTimeline(); drawStrip();
  setMode(which === "story" ? "story" : "explore", tour);
}
$("tab-story").addEventListener("click", () => {
  const open = tourMenu.hidden; tourMenu.hidden = !open; $("tab-story").setAttribute("aria-expanded", String(open));
});
$("tab-map").addEventListener("click", () => showTab("map"));
$("tab-data").addEventListener("click", () => showTab("data"));

let lastW = 0;
new ResizeObserver(() => {
  if (Math.abs(mapEl.clientWidth - lastW) > 1) { lastW = mapEl.clientWidth; transform = zoomIdentity; select(mSvg).call(zoomer.transform, zoomIdentity); }
  mapLayout(); drawTimeline(); drawStrip();
}).observe(mapEl);
new ResizeObserver(() => drawTimeline()).observe(tl);  // the timeline spans the page, so it resizes on its own
updateCount(); document.body.dataset.mode = mode; syncChips(); setYear(year); showPanel(); showStory();
