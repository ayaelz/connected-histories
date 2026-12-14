// Religion spread: colonial context from COLDAT through the CShapes units, and the summary counts.
import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { geoContains } from "d3-geo";
import { colonialAt, summarize, type Step } from "./spread.ts";

const CS = JSON.parse(fs.readFileSync(new URL("../../data/cshapes.json", import.meta.url), "utf8"));

test("a place under a European power in that year gets the ruler; elsewhere none", () => {
  assert.equal(colonialAt(78, 22, 1900, CS.features, geoContains), "britain");
  assert.equal(colonialAt(121, 15.5, 1700, CS.features, geoContains), "spain");
  assert.equal(colonialAt(138, 36, 1700, CS.features, geoContains), null);
  assert.equal(colonialAt(78, 22, 1300, CS.features, geoContains), null);
});

test("the summary counts dated steps up to the year", () => {
  const st = (religion: string, year: number | null, how: string[]): Step => ({ religion, place: "x", year, how, how_not_in_quote: [], quote: "", source: "", at: null, verdict: "supported", reason: "" });
  const steps = [st("Islam", 1380, ["missionaries"]), st("Islam", 1414, ["trade"]), st("Christianity", 1565, ["colonial rule"]), st("Islam", null, [])];
  const s = summarize(steps, 1500, (x) => (x.year === 1565 ? "spain" : null));
  assert.equal(s.steps, 2); assert.equal(s.colonial, 0); assert.equal(s.how.trade, 1);
  const t = summarize(steps, 2000, (x) => (x.year === 1565 ? "spain" : null));
  assert.equal(t.colonial, 1); assert.equal(t.byReligion.Islam, 2);
});
