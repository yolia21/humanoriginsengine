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
    <div className="pointer-events-none absolute inset-x-0 bottom-2.5 z-20 flex justify-center px-2.5 md:bottom-4 md:px-4">
      <div className="pointer-events-auto w-full max-w-2xl rounded-2xl border border-white/12 bg-[#0b0e15]/88 px-3 py-2 shadow-[0_16px_48px_rgba(0,0,0,0.65)] backdrop-blur-xl md:px-5 md:py-3.5">
        {/* Header Row */}
        <div className="flex items-center justify-between gap-2 md:gap-4">
          <div className="flex items-center gap-2 md:gap-3">
            <button
              type="button"
              onClick={() => handleStep(-1)}
              disabled={currentIndex === 0}
              aria-label="Previous historical era"
              className="flex h-7 w-7 items-center justify-center rounded-lg border border-white/10 bg-white/5 text-[#e6e2d8] transition hover:border-[#d8b56c]/50 hover:bg-[#d8b56c]/15 disabled:cursor-not-allowed disabled:opacity-35 md:h-8 md:w-8"
            >
              <ChevronLeft className="h-3.5 w-3.5 md:h-4 md:w-4" />
            </button>
            <div>
              <div className="hidden text-[10px] font-mono uppercase tracking-[0.2em] text-[#d8b56c]/80 md:block">
                Historical Epoch
              </div>
              <div className="font-serif text-base font-semibold leading-none tracking-wide text-[#f7f2e7] md:text-2xl">
                {formatYear(selectedYear)}
              </div>
            </div>
            <button
              type="button"
              onClick={() => handleStep(1)}
              disabled={currentIndex === years.length - 1}
              aria-label="Next historical era"
              className="flex h-7 w-7 items-center justify-center rounded-lg border border-white/10 bg-white/5 text-[#e6e2d8] transition hover:border-[#d8b56c]/50 hover:bg-[#d8b56c]/15 disabled:cursor-not-allowed disabled:opacity-35 md:h-8 md:w-8"
            >
              <ChevronRight className="h-3.5 w-3.5 md:h-4 md:w-4" />
            </button>
          </div>

          <div className="flex items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.04] px-2.5 py-0.5 text-xs text-[#c5c0b4] md:gap-2 md:px-3 md:py-1">
            {isLoading ? (
              <>
                <Loader2 className="h-3 w-3 animate-spin text-[#d8b56c] md:h-3.5 md:w-3.5" />
                <span className="font-mono text-[10px] md:text-[11px]">
                  Loading…
                </span>
              </>
            ) : (
              <>
                <Globe2 className="h-3 w-3 text-[#d8b56c] md:h-3.5 md:w-3.5" />
                <span className="font-mono text-[10px] md:hidden">
                  {empireCount} polities
                </span>
                <span className="hidden font-mono text-[11px] md:inline">
                  {empireCount} mapped polities
                </span>
              </>
            )}
          </div>
        </div>

        {/* Range Slider */}
        <div className="mt-2 md:mt-3.5">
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
          <div className="mt-1 flex items-center justify-between gap-0.5 overflow-x-auto md:mt-2 md:gap-1">
            {years.map((yr) => {
              const active = yr === selectedYear;
              return (
                <button
                  key={yr}
                  type="button"
                  onClick={() => onSelectYear(yr)}
                  className={`shrink-0 rounded-md px-1.5 py-0.5 font-mono text-[9.5px] transition md:px-2 md:text-[11px] ${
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
