// Natural Earth 1:50m (public domain, via world-atlas) outline of the West Bank and Gaza Strip, ISO 3166 numeric 275.
// Used by scripts/build_cshapes.py and scripts/build_data.py, whose sources draw these territories inside Israel
// after 1967. Run from viewer/: node ../scripts/extract_palestine.mjs  ->  raw/ne_palestine_50m.geojson
import fs from "node:fs";
import { createRequire } from "node:module";
const { feature } = createRequire(process.cwd() + "/")("topojson-client"); // resolved from viewer/node_modules
const topo = JSON.parse(fs.readFileSync("node_modules/world-atlas/countries-50m.json", "utf8"));
const all = feature(topo, topo.objects.countries).features;
const pal = all.find((f) => f.id === "275");
if (!pal) throw new Error("no feature 275 in countries-50m");
fs.writeFileSync("../raw/ne_palestine_50m.geojson", JSON.stringify({ type: "FeatureCollection", source: "Natural Earth 1:50m admin 0 (public domain), via world-atlas 2", features: [pal] }));
// Syria (760) and Egypt (818): CShapes draws the Golan Heights (from 1967) and Sinai (1967 to 1982) inside Israel
const nb = all.filter((f) => f.id === "760" || f.id === "818");
fs.writeFileSync("../raw/ne_syria_egypt_50m.geojson", JSON.stringify({ type: "FeatureCollection", source: "Natural Earth 1:50m admin 0 (public domain), via world-atlas 2", features: nb }));
console.log(pal.properties, nb.map((f) => f.properties.name));
