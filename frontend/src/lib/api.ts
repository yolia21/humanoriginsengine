export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

export interface SurnameResult {
  id: number;
  surname: string;
  romanized_name: string | null;
  localized_name: string | null;
  country_code: string;
  country_name: string;
  rank: number | null;
  count: number | null;
  percent: number | null;
  name_group: string | null;
}

export interface SurnameSearchResponse {
  query: string;
  total: number;
  results: SurnameResult[];
}

export interface EmpireProperties {
  NAME?: string | null;
  ABBREVN?: string | null;
  SUBJECTO?: string | null;
  PARTOF?: string | null;
  BORDERPRECISION?: number | null;
  _fillColor?: string;
  _strokeColor?: string;
  _displayName?: string;
}

export type EmpireFeatureCollection = GeoJSON.FeatureCollection<
  GeoJSON.Geometry,
  EmpireProperties
>;

export interface LanguageSummary {
  id: string;
  name: string;
  level: string;
  family_id: string | null;
  family_name?: string | null;
  parent_id: string | null;
  macroarea: string | null;
  iso639p3: string | null;
  latitude: number | null;
  longitude: number | null;
  is_isolate: boolean;
}

export interface LanguageSearchResponse {
  query: string;
  total: number;
  results: LanguageSummary[];
}

export interface LanguageTreeNode extends LanguageSummary {
  is_target: boolean;
  on_path: boolean;
  children: LanguageTreeNode[];
}

export interface LanguageGeoNode {
  id: string;
  name: string;
  level: string;
  latitude: number;
  longitude: number;
  is_target: boolean;
  on_path: boolean;
}

export interface LanguageGeoEdge {
  from_id: string;
  to_id: string;
  from: [number, number];
  to: [number, number];
  on_path: boolean;
}

export interface LanguageTreeResponse {
  target: LanguageSummary;
  lineage_path: LanguageSummary[];
  tree: LanguageTreeNode;
  geo_nodes: LanguageGeoNode[];
  geo_edges: LanguageGeoEdge[];
}

export interface MigrationWave {
  id: string;
  name: string;
  start_year: number;
  end_year: number;
  origin_name: string;
  destination_name: string;
  waypoints: [number, number][];
  secondary_waypoints?: [number, number][];
  color: string;
  summary: string;
  is_active: boolean;
}

export interface MigrationsResponse {
  year: number | null;
  total: number;
  active_count: number;
  migrations: MigrationWave[];
}

// --- Phase 3 Types ---

export interface HaplogroupSnp {
  name: string;
  rsid: string;
  derived: string;
}

export interface HaplogroupRecord {
  id: string;
  type: "Y-DNA" | "mtDNA";
  origin_region: string;
  origin_coords: [number, number];
  estimated_age_ybp: number;
  key_snps: HaplogroupSnp[];
  dispersal_waypoints: [number, number][];
  linked_migration_ids: string[];
  summary: string;
}

export interface HaplogroupsResponse {
  total: number;
  haplogroups: HaplogroupRecord[];
}

export interface G25Preset {
  id: string;
  label: string;
  description: string;
  vector: number[];
}

export interface G25PresetsResponse {
  presets: G25Preset[];
  reference_count: number;
}

export interface G25Match {
  name: string;
  era: string;
  region: string;
  latitude: number;
  longitude: number;
  distance: number;
}

export interface G25DistanceResponse {
  total_references: number;
  matches: G25Match[];
}

export interface DnaUploadResponse {
  filename: string;
  total_snps_scanned: number;
  y_snps_seen: number;
  mt_snps_seen: number;
  predicted_haplogroup: HaplogroupRecord | null;
  matched_snps: { snp: string; rsid: string; observed_genotype: string }[];
  secondary_mtdna: {
    haplogroup: HaplogroupRecord;
    matched_snps: { snp: string; rsid: string; observed_genotype: string }[];
  } | null;
  disclaimer: string;
}

export interface AnalyzePayload {
  year: number | null;
  surname: string | null;
  language_id: string | null;
  haplogroup_id: string | null;
  g25_top_match: G25Match | null;
}

export interface AnalyzeResponse {
  narrative: string;
  sources: string[];
  mode: "gemini" | "local_synthesis";
  model?: string | null;
}

export function formatYear(year: number): string {
  if (year < 0) {
    return `${Math.abs(year).toLocaleString()} BCE`;
  }
  return `${year} CE`;
}

export function formatYearRange(startYear: number, endYear: number): string {
  return `${formatYear(startYear)} – ${formatYear(endYear)}`;
}

export async function fetchYears(): Promise<number[]> {
  const res = await fetch(`${API_BASE_URL}/api/years`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to load years (${res.status})`);
  return res.json();
}

export async function fetchEmpires(
  year: number
): Promise<EmpireFeatureCollection> {
  const res = await fetch(`${API_BASE_URL}/api/empires?year=${year}`, {
    cache: "no-store",
  });
  if (!res.ok) throw new Error(`Failed to load empires (${res.status})`);
  return res.json();
}

export async function searchSurnames(
  query: string,
  signal?: AbortSignal
): Promise<SurnameSearchResponse> {
  const res = await fetch(
    `${API_BASE_URL}/api/surnames/search?q=${encodeURIComponent(query)}`,
    { signal, cache: "no-store" }
  );
  if (!res.ok) throw new Error(`Surname search failed (${res.status})`);
  return res.json();
}

export async function searchLanguages(
  query: string,
  signal?: AbortSignal
): Promise<LanguageSearchResponse> {
  const res = await fetch(
    `${API_BASE_URL}/api/languages/search?q=${encodeURIComponent(query)}`,
    { signal, cache: "no-store" }
  );
  if (!res.ok) throw new Error(`Language search failed (${res.status})`);
  return res.json();
}

export async function fetchLanguageTree(
  glottocode: string
): Promise<LanguageTreeResponse> {
  const res = await fetch(
    `${API_BASE_URL}/api/languages/tree?id=${encodeURIComponent(glottocode)}`,
    { cache: "no-store" }
  );
  if (!res.ok) throw new Error(`Failed to load language tree (${res.status})`);
  return res.json();
}

export async function fetchMigrations(
  year: number | null
): Promise<MigrationsResponse> {
  const query = year !== null ? `?year=${year}` : "";
  const res = await fetch(`${API_BASE_URL}/api/migrations${query}`, {
    cache: "no-store",
  });
  if (!res.ok) throw new Error(`Failed to load migrations (${res.status})`);
  return res.json();
}

export async function fetchHaplogroups(): Promise<HaplogroupsResponse> {
  const res = await fetch(`${API_BASE_URL}/api/dna/haplogroups`, {
    cache: "no-store",
  });
  if (!res.ok) throw new Error(`Failed to load haplogroups (${res.status})`);
  return res.json();
}

export async function fetchG25Presets(): Promise<G25PresetsResponse> {
  const res = await fetch(`${API_BASE_URL}/api/dna/g25/presets`, {
    cache: "no-store",
  });
  if (!res.ok) throw new Error(`Failed to load G25 presets (${res.status})`);
  return res.json();
}

export async function computeG25Distance(
  coordinates: string | number[]
): Promise<G25DistanceResponse> {
  const res = await fetch(`${API_BASE_URL}/api/dna/g25`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ coordinates }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `G25 distance calculation failed (${res.status})`);
  }
  return res.json();
}

export async function uploadRawDna(file: File): Promise<DnaUploadResponse> {
  const formData = new FormData();
  formData.append("file", file);
  const res = await fetch(`${API_BASE_URL}/api/dna/upload`, {
    method: "POST",
    body: formData,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Raw DNA upload failed (${res.status})`);
  }
  return res.json();
}

export async function synthesizeOriginsBrief(
  payload: AnalyzePayload
): Promise<AnalyzeResponse> {
  const res = await fetch(`${API_BASE_URL}/api/analyze`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    throw new Error(`Origins synthesis failed (${res.status})`);
  }
  return res.json();
}
