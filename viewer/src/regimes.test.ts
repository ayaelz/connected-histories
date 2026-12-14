// Political regime by state: categories by year, CShapes joins and shifts.
import { test } from "node:test";
import assert from "node:assert/strict";
import { categoryOf, regimeOf, shiftsIn, shiftsOf, sameYearsText, REGIME_CATS } from "./regimes.ts";

test("categories follow the V-Dem series", () => {
  assert.equal(REGIME_CATS[categoryOf("Chile", 1980)!], "Closed autocracy");
  assert.equal(categoryOf("Chile", 1972), 2);
  assert.equal(categoryOf("Chile", 1700), null);
});

test("CShapes units join to OWID entities, with fallbacks over time", () => {
  assert.equal(regimeOf("German Federal Republic", 1980)?.entity, "West Germany");
  assert.equal(regimeOf("German Federal Republic", 2000)?.entity, "Germany");
  assert.equal(regimeOf("Russia (Soviet Union)", 1960)?.entity, "Russia");
  assert.equal(regimeOf("Nowhere", 1960), null);
});

test("shifts carry what happened in the same years, framed as such", () => {
  const s = shiftsOf("Chile").find((x) => x.year === 1973)!;
  assert.ok(s.same_years.some((e) => e.name.includes("Chilean coup")));
  assert.ok(sameYearsText(s).includes("does not say they caused"));
  assert.ok(shiftsIn(1972, 1973).some((x) => x.entity === "Chile"));
  assert.ok(!shiftsIn(1973, 1974).some((x) => x.entity === "Chile" && x.year === 1973));
});

test("years after the last rating keep the latest one, for states still rated then", () => {
  assert.equal(categoryOf("Chile", 2030), categoryOf("Chile", 2025));
  assert.equal(categoryOf("East Germany", 2000), null);
});
