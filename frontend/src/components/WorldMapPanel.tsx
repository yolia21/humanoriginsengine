"use client";

import {
  Activity,
  Dna,
  GitBranch,
  Globe2,
  Layers,
  RotateCcw,
  Route,
  Users,
} from "lucide-react";
import {
  formatYear,
  type G25Match,
  type HaplogroupRecord,
  type LanguageTreeResponse,
  type MigrationWave,
  type SurnameResult,
} from "@/lib/api";
import type { KladiaToolId } from "@/components/WelcomeView";

export interface WorldMapLayers {
  empires: boolean;
  surnames: boolean;
  languages: boolean;
  migrations: boolean;
  dnaClades: boolean;
  g25: boolean;
}

interface WorldMapPanelProps {
  layers: WorldMapLayers;
  onToggleLayer: (key: keyof WorldMapLayers) => void;
  onClearAllOverlays: () => void;
  onJumpToTool: (tool: KladiaToolId) => void;
  selectedYear: number | null;
  empireCount: number;
  selectedSurname: SurnameResult | null;
  selectedLanguageTree: LanguageTreeResponse | null;
  migrations: MigrationWave[];
  showAllMigrations: boolean;
  onToggleShowAllMigrations: (next: boolean) => void;
  selectedMigration: MigrationWave | null;
  selectedHaplogroup: HaplogroupRecord | null;
  g25Matches: G25Match[];
}

export default function WorldMapPanel({
  layers,
  onToggleLayer,
  onClearAllOverlays,
  onJumpToTool,
  selectedYear,
  empireCount,
  selectedSurname,
  selectedLanguageTree,
  migrations,
  showAllMigrations,
  onToggleShowAllMigrations,
  selectedMigration,
  selectedHaplogroup,
  g25Matches,
}: WorldMapPanelProps) {
  const layerRows: {
    key: keyof WorldMapLayers;
    label: string;
    icon: typeof Globe2;
    status: string;
    hasData: boolean;
    toolLink?: KladiaToolId;
    toolLinkLabel?: string;
    accent: string;
  }[] = [
    {
      key: "empires",
      label: "Historical Empires & Timeline",
      icon: Globe2,
      status:
        selectedYear !== null
          ? `${formatYear(selectedYear)} · ${empireCount} polities`
          : "Loading epochs…",
      hasData: selectedYear !== null,
      accent: "text-[#d8b56c]",
    },
    {
      key: "surnames",
      label: "Surnames",
      icon: Users,
      status: selectedSurname
        ? `${selectedSurname.surname} (${selectedSurname.country_name})`
        : "No surname selected yet",
      hasData: Boolean(selectedSurname),
      toolLink: "surnames",
      toolLinkLabel: selectedSurname ? "Change" : "Pick Surname",
      accent: "text-amber-300",
    },
    {
      key: "languages",
      label: "Languages",
      icon: GitBranch,
      status: selectedLanguageTree
        ? `${selectedLanguageTree.target.name} (${selectedLanguageTree.lineage_path.length} levels)`
        : "No language selected yet",
      hasData: Boolean(selectedLanguageTree),
      toolLink: "languages",
      toolLinkLabel: selectedLanguageTree ? "Change" : "Pick Language",
      accent: "text-sky-300",
    },
    {
      key: "migrations",
      label: "Migrations",
      icon: Route,
      status: selectedMigration
        ? selectedMigration.name
        : showAllMigrations
        ? `Showing all ${migrations.length} epoch waves`
        : `${migrations.length} epoch waves available`,
      hasData: Boolean(selectedMigration) || showAllMigrations,
      toolLink: "migrations",
      toolLinkLabel: "Configure",
      accent: "text-orange-300",
    },
    {
      key: "dnaClades",
      label: "DNA Clades",
      icon: Dna,
      status: selectedHaplogroup
        ? `${selectedHaplogroup.ftdna_name ?? selectedHaplogroup.id} (${selectedHaplogroup.type})`
        : "No clade selected yet",
      hasData: Boolean(selectedHaplogroup),
      toolLink: "dna-clades",
      toolLinkLabel: selectedHaplogroup ? "Change" : "Pick Clade",
      accent: "text-fuchsia-300",
    },
    {
      key: "g25",
      label: "G25 Populations",
      icon: Activity,
      status:
        g25Matches.length > 0
          ? `Top: ${g25Matches[0].name.replace(/_/g, " ")} (${g25Matches.length} plotted)`
          : "No G25 analysis run yet",
      hasData: g25Matches.length > 0,
      toolLink: "g25",
      toolLinkLabel: g25Matches.length > 0 ? "Edit" : "Run G25",
      accent: "text-cyan-300",
    },
  ];

  const activeCount = Object.values(layers).filter(Boolean).length;

  return (
    <div className="atlas-scroll flex-1 overflow-y-auto px-4 py-4 space-y-4">
      <div className="rounded-xl border border-teal-400/25 bg-teal-500/[0.07] p-3.5 text-xs">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2 font-mono text-[10.5px] uppercase tracking-[0.16em] text-teal-200">
            <Layers className="h-3.5 w-3.5" />
            <span>Unified Layer Composer</span>
          </div>
          <span className="rounded-full bg-black/35 px-2 py-0.5 font-mono text-[10px] text-teal-100">
            {activeCount} / 6 ON
          </span>
        </div>
        <p className="mt-1.5 leading-relaxed text-[#b8c0cc]">
          Toggle any combination of datasets below to intentionally overlap
          historical boundaries, surnames, languages, migrations, DNA clades,
          and G25 populations on one map.
        </p>
      </div>

      <div className="space-y-2">
        {layerRows.map((row) => {
          const Icon = row.icon;
          const checked = layers[row.key];
          return (
            <div
              key={row.key}
              className={`rounded-xl border p-3 transition ${
                checked
                  ? "border-teal-400/40 bg-white/[0.045]"
                  : "border-white/[0.07] bg-white/[0.015] opacity-75"
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <label className="flex cursor-pointer items-start gap-2.5">
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => onToggleLayer(row.key)}
                    className="mt-0.5 h-4 w-4 rounded border-white/25 bg-black/50 accent-teal-400"
                  />
                  <div>
                    <div className="flex items-center gap-1.5 text-xs font-medium text-[#f5efe2]">
                      <Icon className={`h-3.5 w-3.5 ${row.accent}`} />
                      <span>{row.label}</span>
                    </div>
                    <div className="mt-0.5 text-[11px] text-[#9aa4b5]">
                      {row.status}
                    </div>
                  </div>
                </label>

                {row.toolLink && (
                  <button
                    type="button"
                    onClick={() => onJumpToTool(row.toolLink!)}
                    className="shrink-0 rounded-lg border border-white/12 bg-white/[0.05] px-2 py-1 font-mono text-[9.5px] uppercase tracking-wider text-[#d4dce7] transition hover:border-teal-400/50 hover:text-white"
                  >
                    {row.toolLinkLabel}
                  </button>
                )}
              </div>

              {row.key === "migrations" && checked && (
                <label className="mt-2.5 flex cursor-pointer items-center gap-2 border-t border-white/10 pt-2 text-[11px] text-[#c5c0b4]">
                  <input
                    type="checkbox"
                    checked={showAllMigrations}
                    onChange={(e) => onToggleShowAllMigrations(e.target.checked)}
                    className="h-3.5 w-3.5 rounded border-white/25 bg-black/50 accent-orange-400"
                  />
                  <span>Show all migration corridors for active epoch</span>
                </label>
              )}
            </div>
          );
        })}
      </div>

      <button
        type="button"
        onClick={onClearAllOverlays}
        className="flex w-full items-center justify-center gap-2 rounded-xl border border-white/12 bg-white/[0.04] py-2 text-xs font-medium text-[#c5c0b4] transition hover:border-red-400/40 hover:bg-red-500/10 hover:text-red-200"
      >
        <RotateCcw className="h-3.5 w-3.5" />
        <span>Clear All Selected Overlays</span>
      </button>
    </div>
  );
}
