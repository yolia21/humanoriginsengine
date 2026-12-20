"use client";

import { useCallback, useEffect, useState } from "react";
import {
  BookOpen,
  ChevronRight,
  Loader2,
  Sparkles,
  Tag,
  X,
} from "lucide-react";
import {
  formatYear,
  synthesizeOriginsBrief,
  type AnalyzeResponse,
  type G25Match,
  type HaplogroupRecord,
  type LanguageTreeResponse,
  type SurnameResult,
} from "@/lib/api";

interface OriginsBriefProps {
  year: number | null;
  selectedSurname: SurnameResult | null;
  selectedLanguageTree: LanguageTreeResponse | null;
  selectedHaplogroup: HaplogroupRecord | null;
  g25TopMatch: G25Match | null;
  // Mobile bottom-sheet control (< 768px)
  mobileOpen?: boolean;
  onCloseMobile?: () => void;
}

export default function OriginsBrief({
  year,
  selectedSurname,
  selectedLanguageTree,
  selectedHaplogroup,
  g25TopMatch,
  mobileOpen = false,
  onCloseMobile,
}: OriginsBriefProps) {
  const [isDesktopOpen, setIsDesktopOpen] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [brief, setBrief] = useState<AnalyzeResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleSynthesize = useCallback(async () => {
    setIsDesktopOpen(true);
    setIsLoading(true);
    setError(null);
    try {
      const res = await synthesizeOriginsBrief({
        year,
        surname: selectedSurname?.surname ?? null,
        language_id: selectedLanguageTree?.target.id ?? null,
        haplogroup_id: selectedHaplogroup?.id ?? null,
        g25_top_match: g25TopMatch,
      });
      setBrief(res);
    } catch {
      setError("Could not synthesize Origins Brief from the backend.");
    } finally {
      setIsLoading(false);
    }
  }, [
    year,
    selectedSurname,
    selectedLanguageTree,
    selectedHaplogroup,
    g25TopMatch,
  ]);

  // Auto-generate brief the first time the mobile Origins Brief sheet is opened
  useEffect(() => {
    if (mobileOpen && !brief && !isLoading) {
      handleSynthesize();
    }
  }, [mobileOpen, brief, isLoading, handleSynthesize]);

  const activeChips: string[] = [];
  if (year !== null) activeChips.push(formatYear(year));
  if (selectedSurname) activeChips.push(`Surname: ${selectedSurname.surname}`);
  if (selectedLanguageTree)
    activeChips.push(`Lang: ${selectedLanguageTree.target.name}`);
  if (selectedHaplogroup) activeChips.push(`DNA: ${selectedHaplogroup.id}`);
  if (g25TopMatch)
    activeChips.push(`G25: ${g25TopMatch.name.replace(/_/g, " ")}`);

  const renderBriefBody = (isMobileSheet: boolean) => (
    <>
      <div className="border-b border-white/10 px-4 py-3.5">
        {isMobileSheet && (
          <div className="mx-auto mb-2.5 h-1 w-10 rounded-full bg-white/20" />
        )}
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <BookOpen className="h-4 w-4 text-[#d8b56c]" />
            <span className="font-mono text-[10px] uppercase tracking-[0.2em] text-[#d8b56c]">
              Grounded AI Historian
            </span>
          </div>
          {isMobileSheet ? (
            <button
              type="button"
              onClick={onCloseMobile}
              aria-label="Close Origins Brief sheet"
              className="rounded-lg p-1.5 text-[#9c9789] transition hover:bg-white/10 hover:text-white"
            >
              <X className="h-4 w-4" />
            </button>
          ) : (
            <button
              type="button"
              onClick={() => setIsDesktopOpen(false)}
              aria-label="Collapse Origins Brief"
              className="rounded-lg p-1 text-[#9c9789] transition hover:bg-white/10 hover:text-white"
            >
              <ChevronRight className="h-4 w-4" />
            </button>
          )}
        </div>

        <div className="mt-2 flex flex-wrap gap-1">
          {activeChips.map((chip) => (
            <span
              key={chip}
              className="rounded-full border border-white/10 bg-white/[0.05] px-2 py-0.5 font-mono text-[10px] text-[#c5c0b4]"
            >
              {chip}
            </span>
          ))}
        </div>

        <button
          type="button"
          onClick={handleSynthesize}
          disabled={isLoading}
          className="mt-3 flex w-full items-center justify-center gap-2 rounded-xl border border-[#d8b56c]/55 bg-[#d8b56c]/20 py-2 text-xs font-medium text-[#f7e6bf] transition hover:bg-[#d8b56c]/30 disabled:opacity-50"
        >
          {isLoading ? (
            <>
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
              <span>Synthesizing from active datasets…</span>
            </>
          ) : (
            <>
              <Sparkles className="h-3.5 w-3.5" />
              <span>Synthesize Origins Brief</span>
            </>
          )}
        </button>
      </div>

      {/* Narrative Body */}
      <div className="atlas-scroll flex-1 overflow-y-auto px-4 py-3.5 space-y-3">
        {error && (
          <div className="rounded-xl border border-red-400/30 bg-red-500/10 px-3 py-2 text-xs text-red-200">
            {error}
          </div>
        )}

        {brief && (
          <>
            <div className="flex items-center justify-between">
              <span className="rounded-full border border-white/12 bg-white/[0.05] px-2.5 py-0.5 font-mono text-[10px] uppercase tracking-wider text-[#d8b56c]">
                {brief.mode === "gemini" ? "AI Synthesis" : "Local Synthesis"}
              </span>
            </div>

            <div className="space-y-3 text-xs leading-relaxed text-[#e6e2d8]">
              {brief.narrative.split(/\n\n+/).map((para, idx) => (
                <p key={idx}>{para}</p>
              ))}
            </div>

            {brief.sources.length > 0 && (
              <div className="border-t border-white/10 pt-3">
                <div className="flex items-center gap-1.5 font-mono text-[10px] uppercase tracking-[0.16em] text-[#8e8a7e]">
                  <Tag className="h-3 w-3" />
                  <span>Grounded Sources</span>
                </div>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {brief.sources.map((src) => (
                    <span
                      key={src}
                      className="rounded-md border border-[#d8b56c]/35 bg-[#d8b56c]/12 px-2 py-0.5 font-mono text-[10px] text-[#f2d89f]"
                    >
                      {src}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </>
  );

  return (
    <>
      {/* Desktop (>= 768px) Right Floating Brief inside Map Pane */}
      <div className="pointer-events-none absolute right-4 top-24 bottom-24 z-20 hidden flex-col items-end md:flex">
        {!isDesktopOpen && (
          <button
            type="button"
            onClick={handleSynthesize}
            className="pointer-events-auto flex items-center gap-2 rounded-xl border border-[#d8b56c]/45 bg-[#0b0e15]/88 px-3.5 py-2.5 text-xs font-medium text-[#f5e1b3] shadow-[0_12px_36px_rgba(0,0,0,0.65)] backdrop-blur-xl transition hover:border-[#d8b56c] hover:bg-[#171c28]"
          >
            <Sparkles className="h-4 w-4 text-[#d8b56c]" />
            <span>Synthesize Origins Brief</span>
          </button>
        )}

        {isDesktopOpen && (
          <div className="pointer-events-auto flex max-h-full w-[360px] flex-col overflow-hidden rounded-2xl border border-[#d8b56c]/30 bg-[#0b0e15]/90 shadow-[0_16px_48px_rgba(0,0,0,0.72)] backdrop-blur-xl lg:w-[375px]">
            {renderBriefBody(false)}
          </div>
        )}
      </div>

      {/* Mobile (< 768px) Slide-Up Bottom Sheet (hidden by default) */}
      <div
        aria-hidden={!mobileOpen}
        className={`fixed inset-x-0 bottom-0 z-40 flex max-h-[75vh] flex-col overflow-hidden rounded-t-3xl border-t border-[#d8b56c]/35 bg-[#0b0e15]/96 shadow-[0_-16px_48px_rgba(0,0,0,0.85)] backdrop-blur-2xl transition-transform duration-300 ease-out md:hidden ${
          mobileOpen
            ? "translate-y-0 pointer-events-auto"
            : "translate-y-full pointer-events-none"
        }`}
      >
        {renderBriefBody(true)}
      </div>
    </>
  );
}
