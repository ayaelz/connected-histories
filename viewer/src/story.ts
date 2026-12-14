/** Story mode: five chapters, one idea each. Labels go on the map; the side panel holds the chapter's captions, which
 *  an AI agent wrote and the verifier checked sentence by sentence (runs/story.verified.json, embedded at build). */
import storyData from "../../data/story.json";
import storyRun from "./story.generated.json";
import { VERDICT_STYLE } from "./model.ts";

export type Annotation = { type: string; lon: number; lat: number; text: string; sub?: string; ruler?: string };
export type Meanwhile = { window: [number, number]; items: { kind: "state" | "event" | "thinker"; name: string; sub: string; lon: number; lat: number; year: number; id?: string }[]; none_recorded: string[] };
export type Chapter = { id: string; title: string; years: number[]; layers: string[]; borders?: "cshapes"; meanwhile?: Record<string, Meanwhile>; intro: string; sources: string[];
  annotations: Record<string, Annotation[]>; facts: any; articles: string[] };
export const CHAPTERS = (storyData as any).chapters as Chapter[];
const RUN = storyRun as any;
const esc = (s: unknown) => String(s ?? "").replace(/[&<>"]/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[ch]!);
const fy = (y: number) => (y < 0 ? `${-y} BCE` : y < 1000 ? `${y} CE` : `${y}`);
const span = (c: Chapter) => c.id === "slavetrade" ? `${c.years[0]}s – ${c.years[c.years.length - 1]}s` : `${fy(c.years[0])} – ${fy(c.years[c.years.length - 1])}`;

/** The chapter step in force for a year: the latest step at or before it (the first step before the chapter starts). */
export function stepFor(c: Chapter, year: number): number {
  let i = 0;
  c.years.forEach((y, j) => { if (y <= year) i = j; });
  return i;
}
export const stepLabel = (c: Chapter, i: number) => c.id === "slavetrade" ? `${c.years[i]}s` : fy(c.years[i]);
export const annotationsAt = (c: Chapter, i: number) => c.annotations[String(c.years[i])] ?? [];

function sentencesHtml(c: Chapter): string {
  const ch = RUN?.chapters?.find((x: any) => x.id === c.id);
  if (!ch) {
    return `<p class="st-none">The agent has not written this chapter yet. Run <code>python -m connected_histories narrate</code>, then <code>npm run build</code>.</p>`;
  }
  if (!ch.sentences.length) return `<p class="st-none">The agent's answer for this chapter could not be read${ch.error ? ` (${esc(ch.error)})` : ""}.</p>`;
  return `<ol class="st-sent">${ch.sentences.map((s: any, i: number) => {
    const st = (VERDICT_STYLE as any)[s.verdict] ?? { color: "#999", label: s.verdict };
    const ev = (s.evidence ?? []).map((e: any) => `<blockquote>${esc(e.quote)}<cite>${/^https?:/.test(e.source) ? `<a href="${esc(e.source)}" target="_blank" rel="noopener">${esc(e.source.replace(/^https?:\/\/(en\.)?/, ""))}</a>` : esc(e.source)}</cite></blockquote>`).join("");
    return `<li><button class="st-claim" aria-expanded="false" data-i="${i}"><span class="st-text">${esc(s.text)}</span>
      <span class="st-v" style="--vc:${st.color}">${esc(s.verdict)}</span></button>
      <div class="st-why" hidden><p>${esc(s.reason)}</p>${ev}<p class="st-kind">checked as: ${esc(s.kind)}</p></div></li>`;
  }).join("")}</ol>`;
}

const KIND_LABEL = { state: "State", event: "Event", thinker: "Thinker" } as const;
const KIND_NONE = { states: "states", events: "events", thinkers: "thinkers" } as Record<string, string>;
const yr = (y: number) => (y < 0 ? `${-y} BCE` : String(y));
export function meanwhileAt(c: Chapter, si: number): Meanwhile | null {
  return c.meanwhile?.[String(c.years[si])] ?? null;
}
/** What the other datasets show in the same years, away from this step's labels: the chapter is one thread in a
 *  world where other things were happening at the same time. */
function meanwhileHtml(c: Chapter, si: number): string {
  const m = meanwhileAt(c, si);
  if (!m) return "";
  const [w0, w1] = m.window;
  const when = w0 === w1 ? yr(w0) : `${yr(w0)}–${yr(w1)}`;
  return `<section class="st-mw"><h3>Meanwhile elsewhere, ${esc(when)}</h3>
    <p class="st-help">At least 3,000 km from this step's labels: the largest states, the events with the most Wikipedia editions, and the best-known thinkers. Click one to open it in Explore.</p>
    ${m.items.length ? `<ul>${m.items.map((x, i) => `<li><button class="st-mw-item" data-mw="${i}"><span class="mw-kind mw-${x.kind}">${KIND_LABEL[x.kind]}</span><span><b>${esc(x.name)}</b> <span class="muted">${esc(x.sub)}</span></span></button></li>`).join("")}</ul>` : ""}
    ${m.none_recorded.length ? `<p class="muted small">No ${m.none_recorded.map((k) => KIND_NONE[k] ?? k).join(" or ")} in the record for these years outside this area.</p>` : ""}
  </section>`;
}

/** Ideas chapter: the ideas of this century, filled in by main.ts, which holds the ideas data. */
function betweenCountriesHtml(c: Chapter, si: number): string {
  if (c.id !== "ideas") return "";
  return `<section class="st-between"><h3>Ideas, ${esc(`${yr(c.years[si])}–${yr(c.years[si] + 99)}`)}</h3>
    <p class="st-help">The ideas with the most thinkers active in these years (Wikidata tags). What began, spread or happened is the agent's reading of each idea's Wikipedia article, quote-checked. Click an idea to open it.</p>
    <div id="st-ideas"></div></section>`;
}

export function storyPanelHtml(ci: number, si: number, playing: boolean): string {
  const c = CHAPTERS[ci], anns = annotationsAt(c, si);
  const run = RUN?.meta ? `Written by ${esc(RUN.meta.model)} (${esc(RUN.meta.provider)}), ${esc(String(RUN.meta.finished).slice(0, 10))}.` : "";
  return `<nav class="st-chapters" aria-label="Chapters">${CHAPTERS.map((x, i) =>
      `<button class="st-ch${i === ci ? " on" : ""}" data-ch="${i}" aria-current="${i === ci}"><b>${i + 1}</b><span>${esc(x.title)}</span></button>`).join("")}</nav>
    <header class="st-head"><p class="eyebrow">Chapter ${ci + 1} of ${CHAPTERS.length} · ${span(c)}</p><h2>${esc(c.title)}</h2><p class="st-intro">${esc(c.intro)}</p></header>
    <div class="st-controls">
      <button id="st-prev" ${ci === 0 ? "disabled" : ""} aria-label="Previous chapter">‹</button>
      <button id="st-play" aria-pressed="${playing}">${playing ? "Pause" : "Play"}</button>
      <button id="st-next" ${ci === CHAPTERS.length - 1 ? "disabled" : ""} aria-label="Next chapter">›</button>
      <span class="st-step">${esc(stepLabel(c, si))}</span>
    </div>
    <div class="st-dots" role="group" aria-label="Steps">${c.years.map((y, i) => `<button class="st-dot${i === si ? " on" : ""}${i < si ? " past" : ""}" data-step="${i}" aria-label="${esc(stepLabel(c, i))}"></button>`).join("")}</div>
    ${c.id === "ideas" ? "" : `<section class="st-now"><h3>On the map, ${esc(stepLabel(c, si))}</h3>
      ${anns.length ? `<ul>${anns.slice(0, 8).map((a) => `<li><b>${esc(a.text)}</b>${a.sub ? ` · ${esc(a.sub)}` : ""}</li>`).join("")}${anns.length > 8 ? `<li class="muted">and ${anns.length - 8} more</li>` : ""}</ul>` : `<p class="muted">Nothing recorded at this step.</p>`}</section>`}
    ${betweenCountriesHtml(c, si)}
    ${meanwhileHtml(c, si)}
    <section class="st-agent"><h3>What the agent wrote</h3><p class="st-help">Each sentence was checked against the data. Click one to see why.</p>${sentencesHtml(c)}
      <p class="st-src">${run} Data: ${c.sources.map(esc).join(" · ")}.</p></section>`;
}

/** Labels on the map for the current step. Dots are placed first; labels follow in order and are skipped where they
 *  would cover a dot or another label. Capitals of the colonial powers sit close together in Europe, so their labels
 *  are stacked in a column over the Atlantic, each with a thin line to its capital. */
export function drawAnnotations(g: SVGGElement, anns: Annotation[], project: (p: [number, number]) => [number, number] | null, color: (a: Annotation) => string) {
  g.replaceChildren();
  const NS = "http://www.w3.org/2000/svg";
  const mk = (tag: string, attrs: Record<string, string | number>) => {
    const n = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, String(v));
    g.append(n); return n;
  };
  const placed = anns.map((a) => ({ a, xy: project([a.lon, a.lat]) })).filter((x) => x.xy) as { a: Annotation; xy: [number, number] }[];
  const boxes: number[][] = [];
  for (const { a, xy } of placed) {
    if (a.type === "territory") continue;
    mk("circle", { cx: xy[0], cy: xy[1], r: a.type === "independence" ? 4.5 : 3.5, class: `an-dot an-${a.type}`, fill: color(a) });
    boxes.push([xy[0] - 5, xy[1] - 5, xy[0] + 5, xy[1] + 5]);
  }
  const label = (x: number, y: number, a: Annotation, anchor: "start" | "middle" | "end") => {
    const t = mk("text", { x, y, class: "an-label", "text-anchor": anchor });
    const t1 = document.createElementNS(NS, "tspan"); t1.textContent = a.text; t.append(t1);
    if (a.sub) { const t2 = document.createElementNS(NS, "tspan"); t2.textContent = a.sub; t2.setAttribute("class", "an-sub"); t2.setAttribute("x", String(x)); t2.setAttribute("dy", "13"); t.append(t2); }
  };
  const capitals = placed.filter((p) => p.a.type === "capital");
  if (capitals.length) {
    const left = Math.min(...capitals.map((p) => p.xy[0])) - 70, top = Math.min(...capitals.map((p) => p.xy[1])) - 20;
    capitals.forEach(({ a, xy }, i) => {
      const y = top + i * 30;
      mk("line", { x1: left + 4, y1: y + 4, x2: xy[0], y2: xy[1], class: "an-leader", stroke: color(a) });
      label(left, y + 8, a, "end");
    });
  }
  for (const { a, xy } of placed) {
    if (a.type === "capital") continue;
    const dot = a.type !== "territory";
    const w = Math.max(a.text.length * 6.6, (a.sub ?? "").length * 5.6) + 6, h = a.sub ? 28 : 16;
    const x = xy[0] + (dot ? 7 : -w / 2), y = xy[1] - (dot ? 6 : h / 2);
    if (boxes.some((b) => x < b[2] && x + w > b[0] && y < b[3] && y + h > b[1])) continue;
    boxes.push([x, y, x + w, y + h]);
    label(dot ? x : xy[0], y + 12, a, dot ? "start" : "middle");
  }
}

/** The tour caption card on the map: where the tour is, the step's year, the first sentences the agent wrote for the
 *  chapter (checked), what happened elsewhere at the same time, and the step controls. The full checked list folds out. */
export function captionHtml(ci: number, si: number, playing: boolean): string {
  const c = CHAPTERS[ci], m = meanwhileAt(c, si);
  const ch = RUN?.chapters?.find((x: any) => x.id === c.id);
  const sents = (ch?.sentences ?? []) as any[];
  const ok = sents.filter((s) => s.verdict === "supported");
  // one or two checked sentences per step, in order, so the card stays short and changes as the tour moves
  const per = Math.max(1, Math.ceil(ok.length / Math.max(1, c.years.length)));
  const now = ok.slice(si * per, si * per + per);
  return `<div class="cap-head"><p class="eyebrow">Tour ${ci + 1} of ${CHAPTERS.length} · ${span(c)}</p><button class="cap-close" id="cap-close" aria-label="End the tour">×</button></div>
    <p class="cap-title">${esc(c.title)}</p>
    <p class="cap-year">${esc(stepLabel(c, si))}</p>
    <div class="cap-ctl">
      <button id="st-prev" aria-label="Previous step" ${si === 0 ? "disabled" : ""}>‹</button>
      <button id="st-play" aria-pressed="${playing}">${playing ? "Pause" : "Play"}</button>
      <button id="st-next" aria-label="Next step" ${si === c.years.length - 1 ? "disabled" : ""}>›</button>
    </div>
    <div class="cap-dots" role="group" aria-label="Steps">${c.years.map((y, i) => `<button class="${i === si ? "on" : i < si ? "past" : ""}" data-step="${i}" aria-label="${esc(stepLabel(c, i))}"></button>`).join("")}</div>
    ${si === 0 ? `<p class="cap-text">${esc(c.intro)}</p>` : ""}
    ${now.map((s) => `<p class="cap-text">${esc(s.text)} <span class="st-v" style="--vc:${(VERDICT_STYLE as any).supported?.color ?? "#2a9d8f"}">checked</span></p>`).join("")}
    ${m?.items.length ? `<p class="cap-mw"><b>Meanwhile, ${esc(m.window[0] === m.window[1] ? yr(m.window[0]) : `${yr(m.window[0])}–${yr(m.window[1])}`)}:</b> ${m.items.slice(0, 4).map((x, i) => `<button data-mw="${i}">${esc(x.name)}</button>`).join(", ")}</p>` : ""}
    <details><summary>Everything the agent wrote for this tour, with the checks (${sents.length})</summary>${sentencesHtml(c)}
      <p class="st-src">Data: ${c.sources.map(esc).join(" · ")}.</p></details>`;
}
