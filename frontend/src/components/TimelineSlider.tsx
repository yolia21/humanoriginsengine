"use client";

import { ChevronLeft, ChevronRight, Globe2, Loader2 } from "lucide-react";
import { formatYear } from "@/lib/api";

interface TimelineSliderProps {
  years: number[];
  selectedYear: number | null;
  onSelectYear: (year: number) => void;
  isLoading: boolean;
  empireCount: number;
}

export default function TimelineSlider({
  years,
  selectedYear,
  onSelectYear,
  isLoading,
  empireCount,
}: TimelineSliderProps) {
  if (years.length === 0 || selectedYear === null) {
    return null;
  }

  const currentIndex = Math.max(0, years.indexOf(selectedYear));

  const handleStep = (delta: number) => {
    const nextIdx = Math.min(
      years.length - 1,
      Math.max(0, currentIndex + delta)
    );
    if (nextIdx !== currentIndex) {
      onSelectYear(years[nextIdx]);
    }
  };

  return (
    <div className="pointer-events-none fixed inset-x-0 bottom-5 z-20 flex justify-center px-4">
      <div className="pointer-events-auto w-full max-w-2xl rounded-2xl border border-white/12 bg-[#0b0e15]/86 px-5 py-3.5 shadow-[0_16px_48px_rgba(0,0,0,0.65)] backdrop-blur-xl">
        {/* Header Row */}
        <div className="flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => handleStep(-1)}
              disabled={currentIndex === 0}
              aria-label="Previous historical era"
              className="flex h-8 w-8 items-center justify-center rounded-lg border border-white/10 bg-white/5 text-[#e6e2d8] transition hover:border-[#d8b56c]/50 hover:bg-[#d8b56c]/15 disabled:cursor-not-allowed disabled:opacity-35"
            >
              <ChevronLeft className="h-4 w-4" />
            </button>
            <div>
              <div className="text-[10px] font-mono uppercase tracking-[0.2em] text-[#d8b56c]/80">
                Historical Epoch
              </div>
              <div className="font-serif text-2xl font-semibold leading-none tracking-wide text-[#f7f2e7]">
                {formatYear(selectedYear)}
              </div>
            </div>
            <button
              type="button"
              onClick={() => handleStep(1)}
              disabled={currentIndex === years.length - 1}
              aria-label="Next historical era"
              className="flex h-8 w-8 items-center justify-center rounded-lg border border-white/10 bg-white/5 text-[#e6e2d8] transition hover:border-[#d8b56c]/50 hover:bg-[#d8b56c]/15 disabled:cursor-not-allowed disabled:opacity-35"
            >
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>

          <div className="flex items-center gap-2 rounded-full border border-white/10 bg-white/[0.04] px-3 py-1 text-xs text-[#c5c0b4]">
            {isLoading ? (
              <>
                <Loader2 className="h-3.5 w-3.5 animate-spin text-[#d8b56c]" />
                <span className="font-mono text-[11px]">Loading borders…</span>
              </>
            ) : (
              <>
                <Globe2 className="h-3.5 w-3.5 text-[#d8b56c]" />
                <span className="font-mono text-[11px]">
                  {empireCount} mapped polities
                </span>
              </>
            )}
          </div>
        </div>

        {/* Range Slider */}
        <div className="mt-3.5">
          <input
            type="range"
            min={0}
            max={years.length - 1}
            step={1}
            value={currentIndex}
            onChange={(e) => onSelectYear(years[Number(e.target.value)])}
            aria-label="Historical timeline year slider"
            className="atlas-slider w-full"
          />

          {/* Discrete Year Stops */}
          <div className="mt-2 flex items-center justify-between gap-1">
            {years.map((yr) => {
              const active = yr === selectedYear;
              return (
                <button
                  key={yr}
                  type="button"
                  onClick={() => onSelectYear(yr)}
                  className={`rounded-md px-2 py-0.5 font-mono text-[11px] transition ${
                    active
                      ? "bg-[#d8b56c]/20 font-medium text-[#f2d699] ring-1 ring-[#d8b56c]/50"
                      : "text-[#8e8a7e] hover:bg-white/5 hover:text-[#e6e2d8]"
                  }`}
                >
                  {formatYear(yr)}
                </button>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
}
