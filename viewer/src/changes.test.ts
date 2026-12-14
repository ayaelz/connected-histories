// Border changes: the window the markers cover, and the wording of a change.
import { test } from "node:test";
import assert from "node:assert/strict";
import { CHANGES, changeTitle, changeWindow, changesIn, changesInBox, changeDetail } from "./changes.ts";
import { regionBox } from "./region.ts";

test("the window is ten years from 1886 and the time since the previous map before", () => {
  assert.deepEqual(changeWindow(1995, [1800, 1900]), [1985, 1995]);
  assert.deepEqual(changeWindow(1450, [1300, 1400, 1492]), [1400, 1450]);
});

test("known changes are found, worded and located", () => {
  const sudan = changesIn(2010, 2012).find((c) => c.to.includes("South Sudan"))!;
  assert.equal(changeTitle(sudan), "South Sudan splits from Sudan");
  const yug = changesIn(1991, 1993).filter((c) => c.from.includes("Yugoslavia"));
  assert.ok(yug.some((c) => changeTitle(c).includes("Croatia")));
  const p48 = CHANGES.find((c) => c.from.includes("Palestine") && c.to.includes("Israel"))!;
  assert.equal(changeTitle(p48), "Palestine splits into Israel, West Bank and Gaza");
  assert.match(changeDetail(p48), /In the same years, nearby/);
  const ah = CHANGES.find((c) => c.from.includes("Austria-Hungary") && c.to.includes("Austria"))!;
  assert.ok(ah.to.includes("Austria") && ah.to.includes("Hungary") && ah.dated);
  const mughal = CHANGES.find((c) => c.from.includes("Mughal Empire") && !c.dated)!;
  assert.match(changeDetail(mughal), /between the 1715 and 1783 maps/);
  assert.ok(changesInBox([33, 29, 37, 34]).some((c) => c.note?.includes("occupied")));
});

test("the region view frames the clicked territory, and Israel and Palestine in detail", () => {
  assert.deepEqual(regionBox([35.2, 31.8], null), [33.4, 29.3, 36.9, 33.7]);
  const b = regionBox([10, 50], [5, 47, 15, 55]);
  assert.ok(b[2] - b[0] >= 13 && b[3] - b[1] >= 10 && b[0] < 5 && b[2] > 15);
  const small = regionBox([7, 43.7], [7.3, 43.7, 7.5, 43.8]);
  assert.equal(small[2] - small[0], 8);
});

import { samplePoints, holders } from "./region.ts";
test("a region's history is sampled over its whole area, and a small holder gets its true share", () => {
  const square = { type: "Polygon", coordinates: [[[25, 22], [25, 31], [35, 31], [35, 22], [25, 22]]] };
  const pts = samplePoints(square, [26, 24]);
  assert.ok(pts.length >= 100);
  const nile = { type: "Polygon", coordinates: [[[31, 24], [31, 31], [32, 31], [32, 24], [31, 24]]] };
  const h = holders([{ n: "Nile kingdom", g: nile }], (x) => x.g, pts);
  assert.equal(h[0].item.n, "Nile kingdom");
  assert.ok(h[0].share > 0.03 && h[0].share < 0.15, String(h[0].share));
});
