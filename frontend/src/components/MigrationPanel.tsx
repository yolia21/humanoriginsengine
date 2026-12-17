"use client";

import { ArrowRight, Eye, EyeOff, Route, Sparkles } from "lucide-react";
import {
  formatYear,
  formatYearRange,
  type MigrationWave,
} from "@/lib/api";

interface MigrationPanelProps {
  migrations: MigrationWave[];
  selectedYear: number | null;
  showAllMigrations: boolean;
  onToggleShowAll: (next: boolean) => void;
  selectedMigration: MigrationWave | null;
  onSelectMigration: (migration: MigrationWave | null) => void;
}

export default function MigrationPanel({
  migrations,
  selectedYear,
  showAllMigrations,
  onToggleShowAll,
  selectedMigration,
  onSelectMigration,
}: MigrationPanelProps) {
  const activeCount = migrations.filter((m) => m.is_active).length;

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      {/* Controls Header */}
      <div className="border-b border-white/10 px-4 py-3.5">
        <div className="flex items-center justify-between gap-2">
          <div>
            <div className="flex items-center gap-1.5 text-xs font-medium text-[#f5efe2]">
              <Sparkles className="h-3.5 w-3.5 text-[#d8b56c]" />
              <span>
                {activeCount} active{" "}
                {selectedYear !== null ? `in ${formatYear(selectedYear)}` : ""}
              </span>
            </div>
            <p className="mt-0.5 text-[11px] text-[#9c9789]">
              Synced to the historical timeline slider below.
            </p>
          </div>

          <button
            type="button"
            onClick={() => onToggleShowAll(!showAllMigrations)}
            aria-pressed={showAllMigrations}
            className={`flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 font-mono text-[11px] transition ${
              showAllMigrations
                ? "border-[#d8b56c]/60 bg-[#d8b56c]/20 text-[#f5e1b3]"
                : "border-white/12 bg-white/[0.04] text-[#b8b3a6] hover:border-white/25 hover:text-white"
            }`}
          >
            {showAllMigrations ? (
              <Eye className="h-3.5 w-3.5" />
            ) : (
              <EyeOff className="h-3.5 w-3.5" />
            )}
            <span>Show All</span>
          </button>
        </div>
      </div>

      {/* Corridor List */}
      <div className="atlas-scroll flex-1 overflow-y-auto px-3 py-3 space-y-2">
        {migrations.map((m) => {
          const isSelected = selectedMigration?.id === m.id;
          return (
            <button
              key={m.id}
              type="button"
              onClick={() => onSelectMigration(isSelected ? null : m)}
              className={`w-full rounded-xl border px-3.5 py-3 text-left transition ${
                isSelected
                  ? "border-[#d8b56c]/70 bg-[#d8b56c]/14"
                  : m.is_active
                  ? "border-white/16 bg-white/[0.05] hover:border-[#d8b56c]/45 hover:bg-white/[0.08]"
                  : "border-white/[0.06] bg-white/[0.02] opacity-75 hover:opacity-100 hover:border-white/20"
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2 min-w-0">
                  <span
                    className="h-2.5 w-2.5 shrink-0 rounded-full"
                    style={{
                      backgroundColor: m.color,
                      boxShadow: m.is_active ? `0 0 10px ${m.color}` : "none",
                    }}
                  />
                  <span className="truncate font-serif text-base font-semibold leading-snug text-[#f5efe2]">
                    {m.name}
                  </span>
                </div>

                {m.is_active && (
                  <span className="shrink-0 rounded-full bg-[#d8b56c]/20 px-2 py-0.5 font-mono text-[9px] uppercase tracking-wider text-[#f3d89c] ring-1 ring-[#d8b56c]/40">
                    Active
                  </span>
                )}
              </div>

              <div className="mt-1.5 font-mono text-[10px] text-[#d8b56c]/90">
                {formatYearRange(m.start_year, m.end_year)}
              </div>

              <div className="mt-1 flex items-center gap-1.5 text-[11px] text-[#b8b3a6]">
                <Route className="h-3 w-3 shrink-0 text-[#8e8a7e]" />
                <span className="truncate">{m.origin_name}</span>
                <ArrowRight className="h-3 w-3 shrink-0 text-[#8e8a7e]" />
                <span className="truncate">{m.destination_name}</span>
              </div>

              {(isSelected || m.is_active) && (
                <p className="mt-2 border-t border-white/10 pt-2 text-[11px] leading-relaxed text-[#c5c0b4]">
                  {m.summary}
                </p>
              )}
            </button>
          );
        })}
      </div>
    </div>
  );
}
