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
  prop100k?: number | null;
  pct_white?: number | null;
  pct_black?: number | null;
  pct_api?: number | null;
  pct_aian?: number | null;
  pct_2prace?: number | null;
  pct_hispanic?: number | null;
  us_census_count?: number | null;
  origin_confidence?: number | null;
  name_group: string | null;
  source?:
    | "curated_origin"
    | "global_registry"
    | "classified_origin"
    | "origin_unknown"
    | string;
  display_priority?: number;
  origin_region?: string | null;
  origin_lng?: number | null;
  origin_lat?: number | null;
  linguistic_roots?: string | null;
  historical_context?: string | null;
  native_script?: string | null;
  evolution_notes?: string | null;
  custom_lng?: number | null;
  custom_lat?: number | null;
  is_ai_inferred?: boolean;
}

export interface SurnameAiRegion {
  name: string;
  lng: number;
  lat: number;
}

export interface SurnameAiLookupResponse {
  surname: string;
  native_script: string | null;
  script_name: string | null;
  likely_origins: string;
  linguistic_roots: string;
  evolution: string;
  historical_context: string;
  primary_regions: SurnameAiRegion[];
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

export interface HaplogroupWaypoint {
  label: string;
  lng: number;
  lat: number;
  date_label: string;
  clade_stage: string;
}

export interface DeepHaplogroupMatch {
  id: string;
  clade_name: string;
  isogg_name?: string;
  type: "Y-DNA" | "mtDNA";
  matched_snp: string | null;
  parent_clade: string | null;
  child_clades: string[];
  defining_snps: string[];
  phylogenetic_path: string[];
  migration_anchor: HaplogroupRecord | null;
}

export interface DeepHaplogroupSearchResponse {
  query: string;
  total: number;
  results: DeepHaplogroupMatch[];
}

export interface HaplogroupRecord {
  id: string;
  type: "Y-DNA" | "mtDNA";
  origin_region: string;
  origin_coords: [number, number];
  estimated_age_ybp: number;
  key_snps: HaplogroupSnp[];
  waypoints?: HaplogroupWaypoint[];
  dispersal_waypoints: [number, number][];
  linked_migration_ids: string[];
  summary: string;
  deep_clade?: DeepHaplogroupMatch;
}

export interface HaplogroupsResponse {
  total: number;
  haplogroups: HaplogroupRecord[];
}

export type G25EraFilter = "all" | "modern" | "ancient";
export type BiologicalSex = "male" | "female";

export interface G25Preset {
  id: string;
  label: string;
  description: string;
  vector: number[];
}

export interface G25PresetsResponse {
  presets: G25Preset[];
  reference_count: number;
  total_modern?: number;
  total_ancient?: number;
}

export interface G25Match {
  name: string;
  era: "modern" | "ancient" | string;
  region: string;
  coords?: [number, number];
  latitude: number;
  longitude: number;
  distance: number;
}

export interface AncientOriginComponent {
  name: string;
  percentage: number;
  group_key: string;
}

export interface AncientOriginsResult {
  fit_distance: number;
  components: AncientOriginComponent[];
}

export interface G25DistanceResponse {
  filter: G25EraFilter;
  total_references: number;
  total_modern: number;
  total_ancient: number;
  matches: G25Match[];
  ancient_origins?: AncientOriginsResult;
}

export interface YdnaSnpCall {
  snp: string;
  haplogroup: string;
  position: number;
  ancestral: string;
  derived: string;
  observed: string;
  rsid?: string;
}

export interface YdnaCallResult {
  status: "called" | "no_markers" | "unassigned";
  engine?: string;
  is_bigy?: boolean;
  novel_variants_count?: number;
  novel_variants_sample?: string[];
  y_snps_seen: number;
  y_snps_in_file: number;
  y_snps_matched: number;
  detected_build: string;
  terminal_haplogroup: string | null;
  terminal_snp: string | null;
  ycc_clade?: string | null;
  isogg_name?: string | null;
  hg_snp: string | null;
  macro_haplogroup: string | null;
  haplogroup_record: HaplogroupRecord | null;
  phylogenetic_path: string[];
  positive_snps: YdnaSnpCall[];
  negative_snps: YdnaSnpCall[];
  negative_snps_total: number;
  derived_snps: YdnaSnpCall[];
  ancestral_snps: YdnaSnpCall[];
  ancestral_snps_total: number;
  message: string;
}

export interface MtdnaSnpCall {
  snp: string;
  clade: string;
  position: number;
  rcrs_ref: string;
  observed: string;
  rsid?: string;
}

export interface MtdnaCallResult {
  status: "called" | "no_markers" | "unassigned";
  mt_snps_seen: number;
  terminal_haplogroup: string | null;
  macro_haplogroup: string | null;
  haplogroup_record: HaplogroupRecord | null;
  confidence: number | null;
  derived_snps: MtdnaSnpCall[];
  derived_snps_total?: number;
  rcrs_differences: string[];
  rcrs_differences_total?: number;
  message: string;
}

export interface DnaUploadResponse {
  filename: string;
  resolved_filename: string;
  detected_format: string;
  sex: BiologicalSex;
  total_snps_scanned: number;
  y_snps_seen: number;
  mt_snps_seen: number;
  ydna: YdnaCallResult | null;
  mtdna: MtdnaCallResult;
  predicted_haplogroup: HaplogroupRecord | null;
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

export async function aiLookupSurname(
  query: string
): Promise<SurnameAiLookupResponse> {
  const res = await fetch(
    `${API_BASE_URL}/api/surnames/ai-lookup?q=${encodeURIComponent(query)}`,
    { cache: "no-store" }
  );
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `AI surname analysis failed (${res.status})`);
  }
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

export async function searchDeepHaplogroups(
  query: string,
  type?: "ALL" | "Y-DNA" | "mtDNA",
  signal?: AbortSignal
): Promise<DeepHaplogroupSearchResponse> {
  const params = new URLSearchParams({ q: query });
  if (type && type !== "ALL") params.set("type", type);
  const res = await fetch(
    `${API_BASE_URL}/api/haplogroups/search?${params.toString()}`,
    { signal, cache: "no-store" }
  );
  if (!res.ok) throw new Error(`Haplogroup search failed (${res.status})`);
  return res.json();
}

export async function fetchDeepHaplogroupDetail(
  cladeId: string,
  type?: "Y-DNA" | "mtDNA"
): Promise<DeepHaplogroupMatch> {
  const params = new URLSearchParams();
  if (type) params.set("type", type);
  const qs = params.toString() ? `?${params.toString()}` : "";
  const res = await fetch(
    `${API_BASE_URL}/api/haplogroups/${encodeURIComponent(cladeId)}${qs}`,
    { cache: "no-store" }
  );
  if (!res.ok) throw new Error(`Clade '${cladeId}' not found (${res.status})`);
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
  coordinates: string | number[],
  filter: G25EraFilter = "all"
): Promise<G25DistanceResponse> {
  const res = await fetch(`${API_BASE_URL}/api/dna/g25`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ coordinates, filter }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `G25 distance calculation failed (${res.status})`);
  }
  return res.json();
}

export async function uploadRawDna(
  file: File,
  sex: BiologicalSex
): Promise<DnaUploadResponse> {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("sex", sex);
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

export interface YStrPredictionItem {
  clade: string;
  macro_clade?: string;
  ytree_clade?: string;
  upstream_lineage?: string[] | null;
  probability_pct: number;
  matched_markers: number;
  avg_step_diff: number;
  closest_kit_gd?: number;
  hallmark_matches?: string;
  migration_anchor: HaplogroupRecord | null;
}

export interface YStrPredictResponse {
  markers_parsed: number;
  corpus_kits_searched?: number;
  macro_filter?: string | null;
  subclades_evaluated?: number;
  closest_kit_gd?: number;
  low_confidence?: boolean;
  confidence_note?: string | null;
  top_predictions: YStrPredictionItem[];
  disclaimer: string;
}

export interface YStrDiffMarker {
  marker: string;
  profile_a: number;
  profile_b: number;
  step_diff: number;
}

export interface YStrCompareResponse {
  genetic_distance: number;
  compared_markers: number;
  panel_label: string;
  relatedness_summary: string;
  differing_markers: YStrDiffMarker[];
}

export async function predictYStrHaplogroup(
  strInput: string,
  macroFilter?: string | null
): Promise<YStrPredictResponse> {
  const res = await fetch(`${API_BASE_URL}/api/dna/ystr/predict`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      str_input: strInput,
      macro_filter: macroFilter || null,
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Y-STR prediction failed (${res.status})`);
  }
  return res.json();
}

export async function compareYStrProfiles(
  profileA: string,
  profileB: string
): Promise<YStrCompareResponse> {
  const res = await fetch(`${API_BASE_URL}/api/dna/ystr/compare`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ profile_a: profileA, profile_b: profileB }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Y-STR comparison failed (${res.status})`);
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
