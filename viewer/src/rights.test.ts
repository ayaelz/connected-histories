// Disputed territories, genocides and UN scrutiny: what is in force in a year.
import { test } from "node:test";
import assert from "node:assert/strict";
import { disputesAt, genocidesIn, unAt, DISPUTES, GENOCIDES, MANDATES, INVESTIGATIONS } from "./rights.ts";

test("disputes follow their start and end years", () => {
  assert.ok(disputesAt(1950).some((d) => d.name === "Jammu and Kashmir"));
  assert.ok(!disputesAt(2010).some((d) => d.name === "Crimea") && disputesAt(2015).some((d) => d.name === "Crimea"));
  assert.ok(disputesAt(2000).some((d) => d.name === "Artsakh") && !disputesAt(2024).some((d) => d.name === "Artsakh"));
  for (const d of DISPUTES) assert.ok(d.source.startsWith("https://en.wikipedia.org/wiki/") && d.basis.length > 10, d.name);
});

test("genocides are found by years, and ongoing ones run to today", () => {
  assert.ok(genocidesIn(1994, 1994).some((g) => g.name.includes("Tutsi")));
  assert.ok(genocidesIn(1940, 1945).some((g) => g.name === "The Holocaust"));
  const rohingya = GENOCIDES.find((g) => g.name === "Rohingya genocide")!;
  assert.ok(rohingya.ongoing && rohingya.end === 2026);
});

test("UN scrutiny: mandates in force and investigations in their year", () => {
  assert.ok(unAt(1985).get("Chile")?.some((t) => t.includes("Special Rapporteur")));
  assert.ok(!unAt(1995).has("Chile"));
  assert.ok(unAt(2011).get("Syria")?.some((t) => t.includes("Commission of Inquiry")));
  assert.ok(unAt(2000).has("Palestinian territories") && unAt(2000).has("Myanmar (Burma)"));
});

test("UN scrutiny: current mandates, corrected endings and investigation spans", () => {
  assert.ok(unAt(2024).get("Russia (Soviet Union)")?.some((t) => t.includes("Special Rapporteur")));
  assert.ok(unAt(2023).get("Afghanistan") && unAt(2023).get("Burundi"));
  assert.ok(!unAt(2019).get("Cote D'Ivoire"));
  assert.ok(unAt(2019).get("Syria")?.some((t) => t.includes("Commission of Inquiry")));
  assert.ok(unAt(2026).get("Israel")?.some((t) => t.includes("since 2021")));
  assert.ok(unAt(2022).get("China"));
  const names = INVESTIGATIONS.map((i) => i.name.toLowerCase());
  assert.equal(new Set(names).size, names.length);
  for (const m of MANDATES) assert.ok(m.start <= m.end && m.source.startsWith("https://"), m.label);
});
