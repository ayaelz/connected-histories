// Imperial or Soviet rule: spans from CShapes status and owner, and ICOW's rulers inside the yearly borders.
import { test } from "node:test";
import assert from "node:assert/strict";
import { spansAt, spanText, icowLines, SPANS } from "./imperial.ts";

test("dependencies of powers outside COLDAT come with their CShapes years", () => {
  const korea = spansAt(1930).find((s) => s.country === "Korea")!;
  assert.equal(korea.ruler_name, "Japan"); assert.equal(korea.kind, "dependency");
  assert.ok(spanText(korea).includes("colony of Japan, 1910 to 1945"));
  assert.ok(spansAt(1930).some((s) => s.country === "Philippines" && s.ruler === 2));
  assert.ok(!spansAt(1950).some((s) => s.country === "Korea"));
});

test("countries ICOW lists as ruled from inside an empire follow the borders", () => {
  assert.ok(spansAt(1900).some((s) => s.country === "Syria" && s.ruler === 640));
  assert.ok(!spansAt(1925).some((s) => s.country === "Syria" && s.ruler === 640));
  assert.ok(spansAt(1960).some((s) => s.country === "Estonia" && s.ruler === 365));
  assert.ok(!spansAt(1930).some((s) => s.country === "Estonia"));
});

test("occupations count only where ICOW names the occupier as ruler", () => {
  assert.ok(SPANS.some((s) => s.country === "Cuba" && s.status === "occupied"));
  assert.ok(!SPANS.some((s) => s.country === "Haiti"));
});

test("before 1886, ICOW gives the ruler and the end of rule", () => {
  assert.ok(icowLines(350).some((l) => l.includes("Ottoman Empire until 1829")));
});
