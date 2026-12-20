"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Activity,
  Cpu,
  Dna,
  GitBranch,
  Home,
  Layers,
  PanelLeft,
  Route,
  Sparkles,
  Upload,
  Users,
  X,
} from "lucide-react";
import AtlasMap from "@/components/AtlasMap";
import DnaPanel, {
  type DnaSubMode,
  type G25MapViewMode,
} from "@/components/DnaPanel";
import K36Panel from "@/components/K36Panel";
import LanguagePanel from "@/components/LanguagePanel";
import MigrationPanel from "@/components/MigrationPanel";
import OriginsBrief from "@/components/OriginsBrief";
import { SurnameSearchPanel } from "@/components/SurnameSidebar";
import TimelineSlider from "@/components/TimelineSlider";
import WelcomeView, { type KladiaToolId } from "@/components/WelcomeView";
import WorldMapPanel, { type WorldMapLayers } from "@/components/WorldMapPanel";
import type { K36WorkerResult } from "@/workers/k36Worker";
import {
  fetchEmpires,
  fetchLanguageTree,
  fetchMigrations,
  fetchYears,
  type AncientOriginsResult,
  type EmpireFeatureCollection,
  type G25Match,
  type HaplogroupRecord,
  type LanguageTreeResponse,
  type MigrationWave,
  type SurnameResult,
} from "@/lib/api";

type MobileSheet = "none" | "tool" | "brief";

const NAV_ITEMS: {
  id: KladiaToolId;
  label: string;
  subtitle: string;
  icon: typeof Home;
  accent?: "teal" | "fuchsia" | "gold";
}[] = [
  {
    id: "welcome",
    label: "About",
    subtitle: "Welcome to Kladia — Deep Origins & Lineage",
    icon: Home,
    accent: "teal",
  },
  {
    id: "surnames",
    label: "Surnames",
    subtitle: "Query 164,684 global surnames with native scripts & AI origin lookup.",
    icon: Users,
    accent: "gold",
  },
  {
    id: "languages",
    label: "Languages",
    subtitle: "Trace phylogenetic roots across 27,275 Glottolog 5.4 entries.",
    icon: GitBranch,
    accent: "gold",
  },
  {
    id: "migrations",
    label: "Migrations",
    subtitle: "Scrub historical empires (3000 BCE – 2000 CE) & migration waves.",
    icon: Route,
    accent: "gold",
  },
  {
    id: "dna-clades",
    label: "DNA Clades",
    subtitle: "Search 15,281 FTDNA-standardized Y-DNA & mtDNA clades & paths.",
    icon: Dna,
    accent: "fuchsia",
  },
  {
    id: "k36",
    label: "K36 & Sim G25",
    subtitle: "100% browser-local Eurogenes K36 EM calculator + Simulated G25.",
    icon: Cpu,
    accent: "teal",
  },
  {
    id: "g25",
    label: "G25",
    subtitle: "Compare 1,872 modern & ancient populations + Ancient Origins modeling.",
    icon: Activity,
    accent: "fuchsia",
  },
  {
    id: "dna-upload",
    label: "DNA Upload",
    subtitle: "100% local Raw DNA & Big Y (.vcf / .vcf.gz / CSV) FTDNA clade caller.",
    icon: Upload,
    accent: "fuchsia",
  },
  {
    id: "world-map",
    label: "World Map",
    subtitle: "Combine any datasets intentionally on one unified multi-layer map.",
    icon: Layers,
    accent: "teal",
  },
];

export default function HomePage() {
  // Default to Welcome / About landing view
  const [activeTool, setActiveTool] = useState<KladiaToolId>("welcome");
  const [mobileSheet, setMobileSheet] = useState<MobileSheet>("none");

  // Historical Empires & Timeline state
  const [years, setYears] = useState<number[]>([]);
  const [selectedYear, setSelectedYear] = useState<number | null>(null);
  const [empires, setEmpires] = useState<EmpireFeatureCollection | null>(null);
  const [isLoadingEmpires, setIsLoadingEmpires] = useState(false);
  const [apiError, setApiError] = useState<string | null>(null);

  // Per-tool data states (preserved across tabs, strictly isolated on the map)
  const [selectedSurname, setSelectedSurname] = useState<SurnameResult | null>(
    null
  );
  const [selectedLanguageTree, setSelectedLanguageTree] =
    useState<LanguageTreeResponse | null>(null);
  const [isLoadingLanguageTree, setIsLoadingLanguageTree] = useState(false);
  const [migrations, setMigrations] = useState<MigrationWave[]>([]);
  const [showAllMigrations, setShowAllMigrations] = useState(false);
  const [selectedMigration, setSelectedMigration] =
    useState<MigrationWave | null>(null);
  const [selectedHaplogroup, setSelectedHaplogroup] =
    useState<HaplogroupRecord | null>(null);
  const [g25Matches, setG25Matches] = useState<G25Match[]>([]);
  const [ancientOrigins, setAncientOrigins] =
    useState<AncientOriginsResult | null>(null);
  const [g25MapView, setG25MapView] = useState<G25MapViewMode>("populations");
  const [k36Result, setK36Result] = useState<K36WorkerResult | null>(null);
  const [pendingG25Csv, setPendingG25Csv] = useState<string | null>(null);

  // Explicit layer toggles for the dedicated World Map tool
  const [worldLayers, setWorldLayers] = useState<WorldMapLayers>({
    empires: true,
    surnames: true,
    languages: true,
    migrations: true,
    dnaClades: true,
    g25: true,
  });

  const empireCacheRef = useRef<Map<number, EmpireFeatureCollection>>(
    new Map()
  );

  useEffect(() => {
    let active = true;
    fetchYears()
      .then((availableYears) => {
        if (!active) return;
        setYears(availableYears);
        if (availableYears.length > 0) {
          const defaultYear = availableYears.includes(1279)
            ? 1279
            : availableYears[0];
          setSelectedYear(defaultYear);
        }
      })
      .catch(() => {
        if (active) {
          setApiError("Could not connect to the Kladia API on port 8000.");
        }
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (selectedYear === null) return;
    let active = true;

    const cached = empireCacheRef.current.get(selectedYear);
    if (cached) {
      setEmpires(cached);
      setIsLoadingEmpires(false);
    } else {
      setIsLoadingEmpires(true);
      setApiError(null);
      fetchEmpires(selectedYear)
        .then((data) => {
          if (!active) return;
          empireCacheRef.current.set(selectedYear, data);
          setEmpires(data);
        })
        .catch(() => {
          if (active) {
            setApiError(
              `Failed to load empire boundaries for ${selectedYear}.`
            );
          }
        })
        .finally(() => {
          if (active) setIsLoadingEmpires(false);
        });
    }

    fetchMigrations(selectedYear)
      .then((res) => {
        if (!active) return;
        setMigrations(res.migrations);
      })
      .catch(() => {});

    return () => {
      active = false;
    };
  }, [selectedYear]);

  const handleSelectGlottocode = useCallback(async (glottocode: string) => {
    setIsLoadingLanguageTree(true);
    setApiError(null);
    try {
      const tree = await fetchLanguageTree(glottocode);
      setSelectedLanguageTree(tree);
    } catch {
      setApiError(`Failed to load Glottolog lineage tree for ${glottocode}.`);
    } finally {
      setIsLoadingLanguageTree(false);
    }
  }, []);

  const handleOpenTool = useCallback((tool: KladiaToolId) => {
    setActiveTool(tool);
    setMobileSheet("none");
  }, []);

  const handleNavigateDnaSubMode = useCallback((mode: DnaSubMode) => {
    if (mode === "haplogroups") setActiveTool("dna-clades");
    else if (mode === "g25") setActiveTool("g25");
    else if (mode === "upload") setActiveTool("dna-upload");
  }, []);

  const handleToggleWorldLayer = useCallback((key: keyof WorldMapLayers) => {
    setWorldLayers((prev) => ({ ...prev, [key]: !prev[key] }));
  }, []);

  const handleAnalyzeK36InG25 = useCallback((simulatedG25Csv: string) => {
    setPendingG25Csv(simulatedG25Csv);
    setActiveTool("g25");
    setMobileSheet("none");
  }, []);

  const handleClearAllOverlays = useCallback(() => {
    setSelectedSurname(null);
    setSelectedLanguageTree(null);
    setSelectedMigration(null);
    setShowAllMigrations(false);
    setSelectedHaplogroup(null);
    setG25Matches([]);
    setAncientOrigins(null);
  }, []);

  const namedEmpireCount = useMemo(() => {
    if (!empires) return 0;
    const names = new Set<string>();
    for (const feat of empires.features) {
      const name =
        feat.properties?.NAME ||
        feat.properties?.PARTOF ||
        feat.properties?.SUBJECTO;
      if (typeof name === "string" && name.trim()) {
        names.add(name.trim());
      }
    }
    return names.size;
  }, [empires]);

  // Strict per-tool map layer isolation (zero unwanted overlap outside World Map)
  const mapEmpires =
    activeTool === "migrations" ||
    (activeTool === "world-map" && worldLayers.empires)
      ? empires
      : null;

  const mapSurname =
    activeTool === "surnames" ||
    (activeTool === "world-map" && worldLayers.surnames)
      ? selectedSurname
      : null;

  const mapLanguageTree =
    activeTool === "languages" ||
    (activeTool === "world-map" && worldLayers.languages)
      ? selectedLanguageTree
      : null;

  const mapMigrations =
    activeTool === "migrations" ||
    (activeTool === "world-map" && worldLayers.migrations)
      ? migrations
      : [];

  const mapShowAllMigrations =
    activeTool === "migrations" ||
    (activeTool === "world-map" && worldLayers.migrations)
      ? showAllMigrations
      : false;

  const mapSelectedMigration =
    activeTool === "migrations" ||
    (activeTool === "world-map" && worldLayers.migrations)
      ? selectedMigration
      : null;

  const mapHaplogroup =
    activeTool === "dna-clades" ||
    activeTool === "dna-upload" ||
    (activeTool === "world-map" && worldLayers.dnaClades)
      ? selectedHaplogroup
      : null;

  const mapG25Matches =
    activeTool === "g25" || (activeTool === "world-map" && worldLayers.g25)
      ? g25Matches
      : [];

  const mapHgFarmerComponents = useMemo(() => {
    if (activeTool === "k36" && k36Result) {
      return k36Result.components
        .filter((c) => c.percentage >= 2.0)
        .map((c) => ({
          name: c.name,
          percentage: c.percentage,
          group_key: c.name,
          category: "Eurogenes K36",
          lat: c.lat,
          lon: c.lon,
          color: c.color,
        }));
    }
    if (
      (activeTool === "g25" ||
        (activeTool === "world-map" && worldLayers.g25)) &&
      g25MapView === "hg_farmer" &&
      ancientOrigins
    ) {
      return ancientOrigins.components;
    }
    return [];
  }, [activeTool, k36Result, worldLayers.g25, g25MapView, ancientOrigins]);

  const showTimeline =
    activeTool === "migrations" ||
    (activeTool === "world-map" && worldLayers.empires);

  const activeNavMeta =
    NAV_ITEMS.find((item) => item.id === activeTool) ?? NAV_ITEMS[0];

  const renderToolPanelBody = (isMobileSheet: boolean) => {
    switch (activeTool) {
      case "surnames":
        return (
          <SurnameSearchPanel
            selectedSurname={selectedSurname}
            onSelectSurname={(res) => {
              setSelectedSurname(res);
              if (isMobileSheet) setMobileSheet("none");
            }}
          />
        );
      case "languages":
        return (
          <LanguagePanel
            selectedTree={selectedLanguageTree}
            isLoadingTree={isLoadingLanguageTree}
            onSelectGlottocode={handleSelectGlottocode}
            onClearLanguage={() => setSelectedLanguageTree(null)}
          />
        );
      case "migrations":
        return (
          <MigrationPanel
            migrations={migrations}
            selectedYear={selectedYear}
            showAllMigrations={showAllMigrations}
            onToggleShowAll={setShowAllMigrations}
            selectedMigration={selectedMigration}
            onSelectMigration={setSelectedMigration}
          />
        );
      case "dna-clades":
        return (
          <DnaPanel
            lockedMode="haplogroups"
            onNavigateMode={handleNavigateDnaSubMode}
            selectedHaplogroup={selectedHaplogroup}
            onSelectHaplogroup={setSelectedHaplogroup}
            g25Matches={g25Matches}
            onSetG25Matches={setG25Matches}
          />
        );
      case "k36":
        return (
          <K36Panel
            k36Result={k36Result}
            onSetK36Result={setK36Result}
            onAnalyzeInG25={handleAnalyzeK36InG25}
          />
        );
      case "g25":
        return (
          <DnaPanel
            lockedMode="g25"
            onNavigateMode={handleNavigateDnaSubMode}
            selectedHaplogroup={selectedHaplogroup}
            onSelectHaplogroup={setSelectedHaplogroup}
            g25Matches={g25Matches}
            onSetG25Matches={setG25Matches}
            ancientOrigins={ancientOrigins}
            onSetAncientOrigins={setAncientOrigins}
            g25MapView={g25MapView}
            onSetG25MapView={setG25MapView}
            pendingG25Csv={pendingG25Csv}
            onConsumePendingG25={() => setPendingG25Csv(null)}
          />
        );
      case "dna-upload":
        return (
          <DnaPanel
            lockedMode="upload"
            onNavigateMode={handleNavigateDnaSubMode}
            selectedHaplogroup={selectedHaplogroup}
            onSelectHaplogroup={setSelectedHaplogroup}
            g25Matches={g25Matches}
            onSetG25Matches={setG25Matches}
          />
        );
      case "world-map":
        return (
          <WorldMapPanel
            layers={worldLayers}
            onToggleLayer={handleToggleWorldLayer}
            onClearAllOverlays={handleClearAllOverlays}
            onJumpToTool={handleOpenTool}
            selectedYear={selectedYear}
            empireCount={namedEmpireCount}
            selectedSurname={selectedSurname}
            selectedLanguageTree={selectedLanguageTree}
            migrations={migrations}
            showAllMigrations={showAllMigrations}
            onToggleShowAllMigrations={setShowAllMigrations}
            selectedMigration={selectedMigration}
            selectedHaplogroup={selectedHaplogroup}
            g25Matches={g25Matches}
          />
        );
      default:
        return null;
    }
  };

  return (
    <main className="flex h-screen w-screen flex-col overflow-hidden bg-[#07090d] text-[#e6e2d8]">
      {/* Persistent Kladia Top Navigation Bar */}
      <header className="z-30 flex h-14 shrink-0 items-center justify-between gap-3 border-b border-white/10 bg-[#0b101b]/95 px-3 backdrop-blur-xl md:px-5">
        {/* Brand Home / About Button */}
        <button
          type="button"
          onClick={() => handleOpenTool("welcome")}
          className="flex shrink-0 items-center gap-2.5 rounded-xl px-1.5 py-1 transition hover:bg-white/[0.05]"
          aria-label="Return to Kladia Welcome view"
        >
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src="/kladia-logo.jpg"
            alt="Kladia"
            className="h-8 w-8 rounded-lg border border-teal-400/30 object-cover"
          />
          <div className="text-left leading-none">
            <div className="font-serif text-lg font-semibold tracking-[0.14em] text-[#f7f2e7]">
              KLADIA
            </div>
            <div className="hidden font-mono text-[8.5px] uppercase tracking-[0.18em] text-teal-300/80 sm:block">
              Deep Origins &amp; Lineage
            </div>
          </div>
        </button>

        {/* Tool Navigation Tabs */}
        <nav
          aria-label="Kladia tools"
          className="atlas-scroll flex flex-1 items-center gap-1 overflow-x-auto py-1 md:justify-center"
        >
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = activeTool === item.id;
            const activeClasses =
              item.accent === "fuchsia"
                ? "border-[#e879f9]/55 bg-[#e879f9]/18 text-[#fae8ff]"
                : item.accent === "teal"
                ? "border-teal-400/55 bg-teal-500/18 text-teal-100"
                : "border-[#d8b56c]/55 bg-[#d8b56c]/18 text-[#f5e1b3]";

            return (
              <button
                key={item.id}
                type="button"
                onClick={() => handleOpenTool(item.id)}
                className={`inline-flex shrink-0 items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition ${
                  isActive
                    ? activeClasses
                    : "border-transparent text-[#9ca3af] hover:bg-white/[0.05] hover:text-[#f5efe2]"
                }`}
              >
                <Icon className="h-3.5 w-3.5 shrink-0" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        {/* Mobile Quick Action for Origins Brief */}
        {activeTool !== "welcome" && (
          <button
            type="button"
            onClick={() =>
              setMobileSheet((cur) => (cur === "brief" ? "none" : "brief"))
            }
            className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border border-[#d8b56c]/40 bg-[#d8b56c]/12 px-2.5 py-1.5 text-xs font-medium text-[#f5e1b3] md:hidden"
          >
            <Sparkles className="h-3.5 w-3.5" />
            <span>Brief</span>
          </button>
        )}
      </header>

      {/* Main Content Area: Welcome View OR Split-Screen Tool + Isolated Side Map */}
      {activeTool === "welcome" ? (
        <WelcomeView onOpenTool={handleOpenTool} />
      ) : (
        <div className="relative flex min-h-0 flex-1 overflow-hidden">
          {/* Desktop Left Dedicated Tool Panel */}
          <aside className="hidden w-[385px] shrink-0 flex-col border-r border-white/10 bg-[#0a0e17] md:flex lg:w-[415px]">
            <div className="border-b border-white/10 px-4 py-3">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <activeNavMeta.icon className="h-4 w-4 text-teal-300" />
                  <h1 className="font-serif text-lg font-semibold text-[#f7f2e7]">
                    {activeNavMeta.label}
                  </h1>
                </div>
                <span className="rounded-full border border-white/10 bg-white/[0.04] px-2 py-0.5 font-mono text-[9px] uppercase tracking-wider text-[#9aa4b5]">
                  {activeTool === "world-map" ? "Multi-Layer" : "Isolated Map"}
                </span>
              </div>
              <p className="mt-1 text-xs text-[#9c9789]">
                {activeNavMeta.subtitle}
              </p>
            </div>
            {renderToolPanelBody(false)}
          </aside>

          {/* Right Persistent Interactive Map Pane */}
          <section className="relative min-w-0 flex-1 overflow-hidden bg-[#07090d]">
            <AtlasMap
              empires={mapEmpires}
              selectedSurname={mapSurname}
              onClearSurname={() => setSelectedSurname(null)}
              languageTree={mapLanguageTree}
              onClearLanguage={() => setSelectedLanguageTree(null)}
              migrations={mapMigrations}
              showAllMigrations={mapShowAllMigrations}
              selectedMigration={mapSelectedMigration}
              onClearMigration={() => setSelectedMigration(null)}
              selectedHaplogroup={mapHaplogroup}
              onClearHaplogroup={() => setSelectedHaplogroup(null)}
              g25Matches={mapG25Matches}
              onClearG25={() => {
                setG25Matches([]);
                setAncientOrigins(null);
              }}
              hgFarmerComponents={mapHgFarmerComponents}
            />

            {/* Mobile Floating Tool Panel Toggle */}
            <div className="pointer-events-none absolute left-3 top-3 z-20 flex items-center gap-2 md:hidden">
              <button
                type="button"
                onClick={() =>
                  setMobileSheet((cur) => (cur === "tool" ? "none" : "tool"))
                }
                className={`pointer-events-auto flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-medium shadow-2xl backdrop-blur-xl transition ${
                  mobileSheet === "tool"
                    ? "border-teal-400 bg-teal-500/25 text-teal-100"
                    : "border-white/15 bg-[#0b0e15]/88 text-[#f5efe2]"
                }`}
              >
                <PanelLeft className="h-3.5 w-3.5 text-teal-300" />
                <span>{activeNavMeta.label}</span>
              </button>
            </div>

            {/* Right Floating AI Origins Brief */}
            <OriginsBrief
              year={showTimeline ? selectedYear : null}
              selectedSurname={mapSurname}
              selectedLanguageTree={mapLanguageTree}
              selectedHaplogroup={mapHaplogroup}
              g25TopMatch={mapG25Matches[0] ?? null}
              mobileOpen={mobileSheet === "brief"}
              onCloseMobile={() => setMobileSheet("none")}
            />

            {/* Bottom Historical Timeline Slider (only when Empires layer is active) */}
            {showTimeline && (
              <TimelineSlider
                years={years}
                selectedYear={selectedYear}
                onSelectYear={setSelectedYear}
                isLoading={isLoadingEmpires}
                empireCount={namedEmpireCount}
              />
            )}
          </section>

          {/* Mobile Backdrop Scrim */}
          {mobileSheet !== "none" && (
            <button
              type="button"
              aria-label="Close mobile panel"
              onClick={() => setMobileSheet("none")}
              className="fixed inset-0 z-30 bg-black/50 backdrop-blur-[1.5px] md:hidden"
            />
          )}

          {/* Mobile Slide-Up Tool Sheet */}
          <aside
            aria-hidden={mobileSheet !== "tool"}
            className={`fixed inset-x-0 bottom-0 z-40 flex h-[75vh] max-h-[75vh] flex-col overflow-hidden rounded-t-3xl border-t border-white/15 bg-[#0b0e15]/96 shadow-[0_-16px_48px_rgba(0,0,0,0.85)] backdrop-blur-2xl transition-transform duration-300 ease-out md:hidden ${
              mobileSheet === "tool"
                ? "translate-y-0 pointer-events-auto"
                : "translate-y-full pointer-events-none"
            }`}
          >
            <div className="border-b border-white/10 px-4 pt-3 pb-2.5">
              <div className="mx-auto mb-2 h-1 w-10 rounded-full bg-white/20" />
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <activeNavMeta.icon className="h-4 w-4 text-teal-300" />
                  <span className="font-serif text-base font-semibold text-[#f7f2e7]">
                    {activeNavMeta.label}
                  </span>
                </div>
                <button
                  type="button"
                  onClick={() => setMobileSheet("none")}
                  aria-label="Close tool panel"
                  className="rounded-lg p-1 text-[#9c9789] hover:bg-white/10 hover:text-white"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
            </div>
            {renderToolPanelBody(true)}
          </aside>
        </div>
      )}

      {/* Subtle API Error Banner */}
      {apiError && (
        <div className="fixed right-3 top-16 z-40 max-w-xs rounded-xl border border-red-400/30 bg-[#1a0d10]/90 px-3.5 py-2 text-xs text-red-200 shadow-2xl backdrop-blur-md md:right-5 md:max-w-sm">
          {apiError}
        </div>
      )}
    </main>
  );
}
