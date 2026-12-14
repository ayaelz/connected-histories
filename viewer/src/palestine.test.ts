// The inset must step through the changes from the Mandate to today, and every area must draw as itself.
import { test } from "node:test";
import assert from "node:assert/strict";
import { geoArea, geoContains } from "d3-geo";
import { PAL, palestineAt, palestineCaption } from "./palestine.ts";

const kinds = (y: number) => new Set(palestineAt(y).layers.map((l) => l.kind));

test("each period shows its own areas", () => {
  assert.deepEqual([...kinds(1940)], ["mandate"]);
  assert.ok(kinds(1960).has("held") && kinds(1960).has("israel") && !kinds(1960).has("occupied"));
  assert.ok(kinds(1970).has("occupied") && !kinds(1970).has("held"));
  assert.ok(kinds(1985).has("annexed"));
  assert.ok(kinds(2000).has("ab") && kinds(2000).has("c"));
  assert.ok(palestineAt(2020).barrier.length > 0 && palestineAt(2010).barrier.length === 0);
});

test("settlements accumulate and the 2005 evacuations are shown as removed", () => {
  assert.equal(palestineAt(1960).settlements.length, 0);
  assert.ok(palestineAt(1980).settlements.length < palestineAt(2010).settlements.length);
  assert.ok(palestineAt(2006).removed.length > 0);
});

test("no area wraps the globe, and Gaza City lies in the Gaza layer after 1967", () => {
  for (const l of PAL.layers) assert.ok(geoArea(l.g) < 0.01, l.id);
  const gaza = palestineAt(1970).layers.filter((l) => geoContains(l.g, [34.45, 31.5])).map((l) => l.id);
  assert.deepEqual(gaza, ["gaza_occupied"]);
  const golan = palestineAt(1990).layers.filter((l) => geoContains(l.g, [35.75, 33.0])).map((l) => l.id);
  assert.deepEqual(golan, ["golan_occupied"]);
});

test("caption names the period", () => {
  assert.match(palestineCaption(1940), /Mandatory Palestine, 1940/);
  assert.match(palestineCaption(2020), /Area C: 58\.9% of the West Bank/);
});
