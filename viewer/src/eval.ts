/** "Evaluation" tab: how the verifier performs on test cases with known answers, what it found in the agent's runs,
 *  and how its verdicts and evidence compare across UNESCO regions. Counts of recorded results only. */
import evalsData from "./evals.generated.json";
import storyRun from "./story.generated.json";
import { SPREAD_ALL, SPREAD_META, SPREAD_ARTICLES } from "./spread.ts";
import { CHAPTERS } from "./story.ts";
import ctxData from "../../data/eval_context.json";
import { VERDICT_STYLE } from "./model.ts";
import type { VerifiedConnection } from "./types.ts";

type Verdict = "supported" | "uncertain" | "unsupported" | "contradicted";
const V: Verdict[] = ["supported", "uncertain", "unsupported", "contradicted"];
const EV = evalsData as any;
const CTX = ctxData as any;
const esc = (s: unknown) => String(s ?? "").replace(/[&<>"]/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[ch]!);
const pct = (a: number, b: number) => (b ? `${Math.round((100 * a) / b)}%` : "–");
const src = (t: string) => `<p class="d-src">${t}</p>`;
const chip = (v: string) => `<span class="v-chip" style="background:${VERDICT_STYLE[v as Verdict]?.color ?? "#999"}">${esc(v)}</span>`;
const count = <T,>(xs: T[], f: (x: T) => string) => xs.reduce((m, x) => ((m[f(x)] = (m[f(x)] ?? 0) + 1), m), {} as Record<string, number>);

/** One bar split by verdict, with counts on hover. */
function verdictBar(c: Record<string, number>, total: number) {
  if (!total) return `<span class="muted small">none</span>`;
  return `<span class="v-bar">${V.filter((v) => c[v]).map((v) => `<i style="flex:${c[v]};background:${VERDICT_STYLE[v].color}" title="${v}: ${c[v]} of ${total}"></i>`).join("")}</span>`;
}
const verdictLegend = () => `<div class="d-legend">${V.map((v) => `<span><i style="background:${VERDICT_STYLE[v].color}"></i>${v}</span>`).join("")}</div>`;

function caseTable(set: "structured" | "relation" | "story") {
  // results come from the newest file that holds this set: the live run, then the offline run, then the older file
  const rep = [EV.live, EV.offline, EV.structured].find((r) => (r?.rows ?? []).some((x: any) => x.set === set));
  const rows = (rep?.rows ?? []).filter((r: any) => r.set === set);
  if (!rows.length) return { html: `<p class="muted">No results for this set yet. Run <code>python -m connected_histories eval${set === "relation" ? " --live" : ""}</code>.</p>`, rows };
  const casesById = Object.fromEntries(EV.cases.map((c: any) => [c.id, c]));
  const match = rows.filter((r: any) => r.expected === r.got).length;
  const falsePass = rows.filter((r: any) => r.got === "supported" && r.expected !== "supported").length;
  const missedTrue = rows.filter((r: any) => r.expected === "supported" && r.got !== "supported").length;
  const expSupported = rows.filter((r: any) => r.expected === "supported").length;
  const expNot = rows.length - expSupported;
  const grid = `<table class="d-table conf"><thead><tr><th>expected ↓ · got →</th>${V.map((v) => `<th class="n">${v}</th>`).join("")}</tr></thead><tbody>
    ${V.filter((e) => rows.some((r: any) => r.expected === e)).map((e) => `<tr><th>${e}</th>${V.map((g) => {
      const n = rows.filter((r: any) => r.expected === e && r.got === g).length;
      return `<td class="n${n && e === g ? " hit" : n ? " miss" : ""}">${n || ""}</td>`;
    }).join("")}</tr>`).join("")}</tbody></table>`;
  const summary = `<ul class="d-kv">
    <li><b>${match} of ${rows.length}</b> verdicts match the expected answer</li>
    <li><b>${falsePass} of ${expNot}</b> claims that should not pass were passed as supported</li>
    <li><b>${missedTrue} of ${expSupported}</b> true claims were not passed as supported</li></ul>`;
  const list = set !== "structured" ? `<div class="d-scroll"><table class="d-table"><thead><tr><th>Case</th><th>Claim</th><th>Expected</th><th>Got</th><th>Reason given</th></tr></thead><tbody>
    ${rows.map((r: any) => `<tr><td>${esc(r.id)}</td><td>${esc(casesById[r.id]?.claim?.text)}</td><td>${chip(r.expected)}</td><td>${chip(r.got)}</td><td>${esc(r.reason || "–")}</td></tr>`).join("")}</tbody></table></div>` : "";
  return { html: summary + grid + list, rows };
}

function runSection(links: VerifiedConnection[], nameOf: (id: string) => string) {
  if (!links.length) return `<p class="muted">No agent runs are embedded yet. Runs in <code>runs/</code> appear here after <code>npm run build</code>.</p>`;
  const claims = links.flatMap((l) => (l.results ?? []).map((r) => ({ ...r, link: l })));
  const kinds = [...new Set(claims.map((c) => c.claim.kind))].sort();
  const byKind = kinds.map((k) => {
    const cs = claims.filter((c) => c.claim.kind === k);
    return `<tr><td>${esc(k)}</td><td class="n">${cs.length}</td>${V.map((v) => `<td class="n">${cs.filter((c) => c.verdict === v).length || ""}</td>`).join("")}<td>${verdictBar(count(cs, (c) => c.verdict), cs.length)}</td></tr>`;
  }).join("");
  const anchors = [...new Set(links.map((l) => l.source_id))];
  const byAnchor = anchors.map((a) => {
    const ls = links.filter((l) => l.source_id === a);
    return `<tr><td>${esc(nameOf(a))}</td><td>${esc(CTX.region_of[a] ?? "–")}</td><td class="n">${ls.length}</td><td>${verdictBar(count(ls, (l) => l.verdict), ls.length)}</td></tr>`;
  }).join("");
  const flagged = claims.filter((c) => c.verdict === "contradicted").slice(0, 8);
  const shown = (v: unknown) => (v == null ? "" : typeof v === "object" ? JSON.stringify(v) : String(v));
  const example = (c: any) => `<li>${chip(c.verdict)} <b>${esc(c.claim.text)}</b><br><span class="muted">${esc(nameOf(c.link.source_id))} – ${esc(nameOf(c.link.target_id))} · ${esc(c.claim.kind)}${c.claim.value != null && c.claim.kind !== "relation" ? ` · claimed: ${esc(shown(c.claim.value))}` : ""}</span><br><span>${esc(c.reason)}</span></li>`;
  return `<p>${anchors.length} starting site${anchors.length === 1 ? "" : "s"}, ${links.length} proposed connections, ${claims.length} claims. A connection takes the verdict of its weakest claim.</p>
    <div class="d-scroll"><table class="d-table"><thead><tr><th>Starting site</th><th>UNESCO region</th><th class="n">Connections</th><th>Connection verdicts</th></tr></thead><tbody>${byAnchor}</tbody></table></div>
    <h4>Claims by kind</h4>
    <div class="d-scroll"><table class="d-table"><thead><tr><th>Kind</th><th class="n">Claims</th>${V.map((v) => `<th class="n">${v}</th>`).join("")}<th></th></tr></thead><tbody>${byKind}</tbody></table></div>
    ${verdictLegend()}
    ${flagged.length ? `<h4>Claims the checks contradicted</h4><ul class="d-examples">${flagged.map(example).join("")}</ul>` : ""}`;
}

function regionSection(links: VerifiedConnection[]) {
  const runAnchors = [...new Set(links.map((l) => l.source_id))];
  const covered = new Set(runAnchors.map((a) => CTX.region_of[a]).filter(Boolean));
  if (covered.size < 2) return `<p class="muted">This comparison needs runs from at least two UNESCO regions. The evaluation sample has ${CTX.run_sample.per_region} sites from each of the five regions (<code>evals/run_sample.json</code>); ${runAnchors.length} run${runAnchors.length === 1 ? " is" : "s are"} embedded so far.</p>`;
  const rows = CTX.regions.map((g: string) => {
    const ls = links.filter((l) => CTX.region_of[l.source_id] === g);
    const rel = ls.flatMap((l) => l.results).filter((r) => r.claim.kind === "relation");
    const noText = rel.filter((r) => /no source text retrieved/.test(r.reason)).length;
    const sites = new Set(ls.map((l) => l.source_id)).size;
    return `<tr><td>${esc(g)}</td><td class="n">${sites}</td><td class="n">${ls.length}</td><td>${verdictBar(count(ls, (l) => l.verdict), ls.length)}</td>
      <td class="n">${rel.length ? `${noText} of ${rel.length} (${pct(noText, rel.length)})` : "–"}</td></tr>`;
  }).join("");
  return `<div class="d-scroll"><table class="d-table"><thead><tr><th>Region of the starting site</th><th class="n">Sites</th><th class="n">Connections</th><th>Connection verdicts</th><th class="n">Relation claims with no source text</th></tr></thead><tbody>${rows}</tbody></table></div>${verdictLegend()}`;
}

function storySection() {
  const R = storyRun as any;
  if (!R?.chapters) return `<p class="muted">The agent has not written the story yet. Run <code>python -m connected_histories narrate</code>, then <code>npm run build</code>.</p>`;
  const rows = R.chapters.map((c: any) => {
    const title = CHAPTERS.find((x) => x.id === c.id)?.title ?? c.id;
    const n = c.sentences.length;
    return `<tr><td>${esc(title)}</td><td class="n">${n}</td>${V.map((v) => `<td class="n">${c.sentences.filter((s: any) => s.verdict === v).length || ""}</td>`).join("")}<td>${verdictBar(count(c.sentences, (s: any) => s.verdict), n)}</td></tr>`;
  }).join("");
  const all = R.chapters.flatMap((c: any) => c.sentences);
  const flagged = all.filter((s: any) => s.verdict !== "supported");
  return `<div class="d-scroll"><table class="d-table"><thead><tr><th>Chapter</th><th class="n">Sentences</th>${V.map((v) => `<th class="n">${v}</th>`).join("")}<th></th></tr></thead><tbody>${rows}</tbody></table></div>${verdictLegend()}
    ${flagged.length ? `<h4>Sentences not passed as supported</h4><ul class="d-examples">${flagged.map((s: any) => `<li>${chip(s.verdict)} <b>${esc(s.text)}</b><br><span class="muted">${esc(s.kind)}</span><br><span>${esc(s.reason)}</span></li>`).join("")}</ul>` : ""}
    ${src(`Run: <code>runs/story.verified.json</code>, model ${esc(R.meta?.model)} (${esc(R.meta?.provider)}), ${esc(R.meta?.finished)}. Every sentence the agent wrote is shown on the Story tab with its verdict, including those that did not pass.`)}`;
}

function religionsSection() {
  if (!SPREAD_META) return `<p class="muted">The agent has not read the religion spread articles yet. Run <code>python -m connected_histories religions</code>, then <code>npm run build</code>.</p>`;
  const rels = [...new Set(SPREAD_ALL.map((x) => x.religion))];
  const rows = rels.map((r) => {
    const items = SPREAD_ALL.filter((x) => x.religion === r);
    return `<tr><td>${esc(r)}</td><td class="n">${items.length}</td>${V.map((v) => `<td class="n">${items.filter((x) => x.verdict === v).length || ""}</td>`).join("")}<td>${verdictBar(count(items, (x: any) => x.verdict), items.length)}</td></tr>`;
  }).join("");
  const why = count(SPREAD_ALL.filter((x) => x.verdict !== "supported"), (x: any) => x.reason.split(" (")[0].replace(/'[^']*'/g, "…"));
  const dropped = SPREAD_ALL.filter((x) => x.verdict === "supported" && x.how_not_in_quote.length).length;
  const missing = SPREAD_ARTICLES.filter((a: any) => a.error);
  return `<p>For each religion the agent read Wikipedia articles on how it spread, part by part, and returned steps: a place, a year, how (trade, conquest, missionaries, colonial rule, migration, a ruler's conversion) and a quote. Every step is checked by code: the quote must be in the article and name the place, a year must be in the quote, and each "how" stands only if the quote uses one of its words. ${SPREAD_ALL.length} steps, ${SPREAD_ALL.filter((x) => x.verdict === "supported").length} supported; in ${dropped} supported steps at least one "how" was dropped because the quote does not say it.</p>
    <div class="d-scroll"><table class="d-table"><thead><tr><th>Religion</th><th class="n">Steps</th>${V.map((v) => `<th class="n">${v}</th>`).join("")}<th></th></tr></thead><tbody>${rows}</tbody></table></div>${verdictLegend()}
    ${Object.keys(why).length ? `<h4>Why steps did not pass</h4><ul class="d-examples">${Object.entries(why).sort((a: any, b: any) => b[1] - a[1]).map(([k, n]) => `<li><b>${n}</b> ${esc(k)}</li>`).join("")}</ul>` : ""}
    ${missing.length ? `<p class="muted">Articles not read: ${missing.map((a: any) => `${esc(a.title)} (${esc(a.error)})`).join("; ")}.</p>` : ""}
    ${src(`Run: <code>runs/religions.verified.json</code>, model ${esc(SPREAD_META.model)} (${esc(SPREAD_META.provider)}), ${esc(SPREAD_META.finished)}.`)}`;
}

export function renderEvaluation(el: HTMLElement, links: VerifiedConnection[], nameOf: (id: string) => string) {
  const st = caseTable("structured"), rel = caseTable("relation"), sty = caseTable("story");
  const meta = EV.live?.meta;
  const models = [...new Set((EV.runlog ?? []).map((r: any) => `${r.model} (${r.provider})`))];
  el.innerHTML = `<article class="data">
  <header class="d-head"><p class="eyebrow">Evaluation</p>
    <h2>How well the verifier checks the agent</h2>
    <p class="lead">An AI agent writes the story's captions; a verifier checks every sentence. The same verifier also checked an earlier task, in which the agent proposed connections between World Heritage sites. This page shows how the verifier does on test cases with known answers, and what it found in both tasks.</p></header>
  <div class="d-stats">
    <div><b>${st.rows.length + rel.rows.length + sty.rows.length}</b><span>test cases with known answers: ${sty.rows.length} story, ${st.rows.length} place, ${rel.rows.length} source text</span></div>
    <div><b>${[...st.rows, ...rel.rows, ...sty.rows].filter((r: any) => r.got === "supported" && r.expected !== "supported").length}</b><span>claims passed as supported that should not have been</span></div>
    <div><b>${((storyRun as any)?.chapters ?? []).reduce((n: number, c: any) => n + c.sentences.length, 0)}</b><span>story sentences written by the agent and checked</span></div>
    <div><b>${links.length}</b><span>site connections proposed and checked</span></div></div>

  <section><h3>1 · How a claim is checked</h3><ul class="d-kv">
    <li><b>Facts on record</b> are compared with the datasets, with no AI involved. For the story: the largest state on a border map, how many countries a power ruled in a year (COLDAT), how many gained independence in a period, documented slave-trade arrivals (SlaveVoyages), and migrant numbers (UN). For sites: country, year inscribed, criteria, founding year, distance, which state held the place in a given year.</li>
    <li><b>Context sentences and relations</b> go to an AI judge with the Wikipedia text of the chapter's articles or the sites. The judge must quote the passage it relies on. If the quote is not found word for word in that text, the verdict becomes "uncertain".</li>
    <li>A claim whose source text could not be retrieved, or whose value the checker cannot read, is "uncertain". "Unsupported" means the source was read and does not back the claim.</li>
    <li>A connection takes the verdict of its weakest claim.</li></ul></section>

  <section><h3>2 · The story the agent wrote</h3>${storySection()}</section>

  <section><h3>3 · The agent's reading of how religions spread</h3>${religionsSection()}</section>

  <section><h3>4 · Test cases with known answers</h3>
    <h4>Story facts against the datasets (${sty.rows.length} cases)</h4>${sty.html}
    <h4>Place facts on record (${st.rows.length} cases)</h4>${st.html}
    <h4>Relations judged against source text (${rel.rows.length} cases)</h4>${rel.html}
    ${src(`Cases: <code>evals/story_cases.jsonl</code>, <code>evals/structured_cases.jsonl</code> and <code>evals/relation_cases.jsonl</code>, all reviewed. Story numbers within 5% of the data pass, since a sentence may round them; counts of countries must match exactly. Relation results: ${meta ? `model ${esc(meta.model)} (${esc(meta.provider)}), ${esc(meta.finished)}` : "the results file does not record the model; the next run of the evaluation records it"}. A "uncertain" verdict passes nothing, so it is never a false pass; it does count as a true claim missed.`)}</section>

  <section><h3>5 · The earlier task: connections between heritage sites</h3>${runSection(links, nameOf)}
    ${src(`Runs: <code>runs/*.verified.json</code>${models.length ? `; model${models.length > 1 ? "s" : ""}: ${esc(models.join(", "))} (<code>runs/run_log.jsonl</code>)` : ""}. The agent's connections are proposals; the verdicts come from the checks above.`)}</section>

  <section><h3>6 · Site connections by UNESCO region</h3>
    <p>Verdicts for connections that start at sites in each region, and how often a relation claim had no source text to check against.</p>${regionSection(links)}
    ${src(`Regions: UNESCO's own five, from its World Heritage List. Starting sites: ${CTX.run_sample.per_region} per region, drawn at random with a fixed seed (${CTX.run_sample.seed}) by <code>scripts/sample_sites.py</code>. With ${CTX.run_sample.per_region} sites per region, a difference of one or two connections moves a share by several points.`)}</section>

  <section class="d-method"><h3>Limits</h3><ul>
    <li>The relation test set is small (${rel.rows.length} cases). Each case's expected answer was checked against the exact text the verifier reads.</li>
    <li>The AI judge runs on a small local model. Its verdicts can change with the model; the quote rule limits what it can pass without evidence.</li>
    <li>Evidence is the English Wikipedia article for each site, up to 6,000 characters. A fact elsewhere in the article, or only in other languages, is out of the verifier's view.</li>
    <li>Records can be wrong. A claim that matches a wrong record is passed as supported.</li></ul></section>
  </article>`;
}
