// Art movements and music genres: windows, lineage, and that each drawn item has a year and a place.
import { test } from "node:test";
import assert from "node:assert/strict";
import { ARTS, artsIn, lineage, artById, artsWindow, HUB } from "./arts.ts";
import { aheadWindow } from "./changes.ts";
import { CHANGES, changesIn } from "./changes.ts";

test("items drawn in a window began in it and have a place", () => {
  const xs = artsIn(1950, 1965);
  assert.ok(xs.length > 10);
  for (const a of xs) assert.ok(a.year! > 1950 && a.year! <= 1965 && a.place);
  assert.equal(artsWindow(1960), 15); assert.equal(artsWindow(1200), 150);
});

test("reggae grew out of ska and led to dub; lineage stops at broad families", () => {
  const reggae = ARTS.find((a) => a.name === "reggae")!;
  const names = (s: Set<string>) => [...s].map((i) => artById.get(i)!.name);
  const L = lineage(reggae.id);
  assert.ok(names(L.up).includes("ska") && names(L.down).includes("dub music"));
  assert.ok(L.up.size + L.down.size < 80, `lineage size ${L.up.size + L.down.size}`);
  assert.ok(HUB > 0);
});

test("from 1945 the coming window reaches the 1948 partition of Palestine", () => {
  const [a0, a1] = aheadWindow(1945, [1938, 1945, 1960]);
  assert.deepEqual([a0, a1], [1945, 1950]);
  assert.ok(changesIn(a0, a1).some((c) => c.from.includes("Palestine") && c.to.includes("Israel")));
  assert.deepEqual(aheadWindow(1700, [1650, 1700, 1715]), [1700, 1715]);
  assert.ok(CHANGES.length > 500);
});
