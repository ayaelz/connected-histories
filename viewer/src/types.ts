/** [snapshot year, polity name, ruling power, border precision 1-3]; a row only where the polity changes. */
export type PolityRow = [number, string | null, string | null, number | null];
export interface Place {
  id: string; kind: "world_heritage" | "intangible"; name: string; countries: string[];
  lat: number | null; lon: number | null; polities: PolityRow[]; former_states: string[];
  country_iso?: string[]; list?: string; inscribed_year: number | null; criteria: string[];
  category: "cultural" | "natural" | "mixed" | null; start_year: number | null; start_year_source: string | null;
  wikidata: string | null; unesco_url: string | null; wikipedia: string | null; website?: string | null;
}
export type Verdict = "supported" | "contradicted" | "unsupported" | "uncertain";
export interface ClaimResult {
  claim: { text: string; kind: string; place_ids: string[]; value: unknown };
  verdict: Verdict; reason: string; evidence: { source: string; quote: string }[];
}
export interface VerifiedConnection {
  source_id: string; target_id: string; theme: string; summary: string; verdict: Verdict; results: ClaimResult[];
}

export interface BorderFeature { name: string; key: string; subjecto: string; precision: number | null; rings: number[][] }
export interface Snapshot { year: number; features: BorderFeature[] }

export interface HistEvent { id: string; kind: "state" | "event"; name: string; type: string | null; from: number; to: number | null;
  lat: number | null; lon: number | null; links: number; wikipedia: string | null }

export interface Polity { key: string; names: string[]; first: number; last: number; series: [number, number][];
  centroids: Record<string, [number, number]>; last_major?: number; before: { key: string; share: number }[]; after: { key: string; share: number }[] }
