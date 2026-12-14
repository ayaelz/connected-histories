// Bundles the viewer into one self-contained dist/index.html.
// Embeds the newest ../runs/*.verified.json if one exists, so the page opens with real results.
import { build } from "esbuild";
import fs from "node:fs";
import path from "node:path";
const runs = path.resolve("../runs");
const verified = fs.existsSync(runs) ? fs.readdirSync(runs).filter((f) => f.endsWith(".verified.json") && f !== "story.verified.json" && f !== "ideas.verified.json" && f !== "religions.verified.json") : []; // site runs only; the story is embedded below
const merged = verified.flatMap((f) => JSON.parse(fs.readFileSync(path.join(runs, f), "utf8")));
fs.writeFileSync("src/verified.generated.json", JSON.stringify(merged));
console.log(`embedded ${merged.length} verified connections from ${verified.length} run file(s)`);
// test results, the test cases themselves, and the run log, for the Evaluation tab
const readJson = (f) => (fs.existsSync(f) ? JSON.parse(fs.readFileSync(f, "utf8")) : null);
const readJsonl = (f) => (fs.existsSync(f) ? fs.readFileSync(f, "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l)) : []);
const evals = {
  live: readJson(path.join(runs, "eval_live.json")),
  offline: readJson(path.join(runs, "eval_offline.json")),
  structured: readJson(path.join(runs, "eval_structured.json")),
  cases: [...readJsonl("../evals/story_cases.jsonl"), ...readJsonl("../evals/structured_cases.jsonl"), ...readJsonl("../evals/relation_cases.jsonl")],
  runlog: readJsonl(path.join(runs, "run_log.jsonl")),
  runs: verified.map((f) => ({ file: f, anchor: f.replace(".verified.json", ""), connections: JSON.parse(fs.readFileSync(path.join(runs, f), "utf8")).length })),
};
fs.writeFileSync("src/evals.generated.json", JSON.stringify(evals));
// the agent's story captions, checked sentence by sentence (python -m connected_histories narrate)
fs.writeFileSync("src/story.generated.json", JSON.stringify(readJson(path.join(runs, "story.verified.json"))));
// the agent's reading of how each religion spread, every step checked (connected_histories religions), or null
fs.writeFileSync("src/religions.generated.json", JSON.stringify(readJson(path.join(runs, "religions.verified.json"))));
console.log(`embedded test results: live ${evals.live ? "yes" : "no"}, structured ${evals.structured ? "yes" : "no"}; ${evals.cases.length} cases`);
const out = await build({ entryPoints: ["src/main.ts"], bundle: true, minify: true, format: "esm", write: false,
  loader: { ".json": "json" }, target: "es2022" });
// fonts are inlined so the single file renders the same offline and inside sandboxed previews
const css = fs.readFileSync("src/style.css", "utf8").replace(/url\(FONT:([a-z0-9-]+)\)/g, (_, name) => {
  const pkg = name.startsWith("inter") ? "inter" : name.startsWith("oswald") ? "oswald" : "cormorant-garamond";
  const b64 = fs.readFileSync(`node_modules/@fontsource/${pkg}/files/${name}.woff2`).toString("base64");
  return `url(data:font/woff2;base64,${b64})`;
});
const html = fs.readFileSync("index.html", "utf8")
  .replace("/*CSS*/", () => css)
  .replace("/*JS*/", () => out.outputFiles[0].text.replace(/<\/script/g, "<\\/script"));
fs.mkdirSync("dist", { recursive: true });
fs.writeFileSync("dist/index.html", html);
console.log("dist/index.html", (html.length / 1024).toFixed(0), "KB");
