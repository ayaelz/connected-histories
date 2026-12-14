// The yearly borders must draw as countries: a ring wound the wrong way fills the rest of the globe instead.
import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { geoArea, geoContains } from "d3-geo";

const CS = JSON.parse(fs.readFileSync(new URL("../../data/cshapes.json", import.meta.url), "utf8"));
const at = (y: number) => CS.features.filter((f: any) => f.s <= y && y < f.e);

test("no border unit covers more than half the globe", () => {
  const bad = CS.features.filter((f: any) => geoArea(f.g) > 2 * Math.PI).map((f: any) => f.n);
  assert.deepEqual(bad, []);
});

test("a point in central Africa lies in one unit only, and not in Norway", () => {
  const hits = at(1945.5).filter((f: any) => geoContains(f.g, [20, 5])).map((f: any) => f.n);
  assert.equal(hits.length, 1);
  assert.notEqual(hits[0], "Norway");
});

test("South Sudan is on the map from 2011, Sudan whole before", () => {
  assert.ok(!at(2010.5).some((f: any) => f.n === "South Sudan"));
  assert.ok(at(2015.5).some((f: any) => f.n === "South Sudan"));
});
