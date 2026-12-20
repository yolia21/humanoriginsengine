"use client";

import { useMemo, useState } from "react";
import type { AncientOriginComponent, G25Match } from "@/lib/api";

interface G25PcaPlotProps {
  targetPc1: number;
  targetPc2: number;
  matches: G25Match[];
  hgFarmerComponents?: AncientOriginComponent[];
}

interface PlotPoint {
  id: string;
  kind: "target" | "match" | "hg";
  label: string;
  sublabel: string;
  pc1: number;
  pc2: number;
  color: string;
}

export default function G25PcaPlot({
  targetPc1,
  targetPc2,
  matches,
  hgFarmerComponents = [],
}: G25PcaPlotProps) {
  const [hovered, setHovered] = useState<PlotPoint | null>(null);

  const width = 340;
  const height = 220;
  const padL = 42;
  const padR = 14;
  const padT = 16;
  const padB = 30;
  const plotW = width - padL - padR;
  const plotH = height - padT - padB;

  const { points, xMin, xMax, yMin, yMax } = useMemo(() => {
    const pts: PlotPoint[] = [];

    for (const comp of hgFarmerComponents) {
      if (typeof comp.pc1 === "number" && typeof comp.pc2 === "number") {
        pts.push({
          id: `hg-${comp.group_key}`,
          kind: "hg",
          label: comp.name,
          sublabel: `${comp.percentage.toFixed(1)}% · ${comp.category || "Ancient Source"}`,
          pc1: comp.pc1,
          pc2: comp.pc2,
          color: "#f59e0b",
        });
      }
    }

    for (const [idx, m] of matches.entries()) {
      if (typeof m.pc1 === "number" && typeof m.pc2 === "number") {
        pts.push({
          id: `m-${idx}-${m.name}`,
          kind: "match",
          label: m.name.replace(/_/g, " "),
          sublabel: `#${idx + 1} · d = ${m.distance.toFixed(4)} (${m.era})`,
          pc1: m.pc1,
          pc2: m.pc2,
          color: "#2dd4bf",
        });
      }
    }

    pts.push({
      id: "target-you",
      kind: "target",
      label: "You (Target)",
      sublabel: "Input G25 Coordinates",
      pc1: targetPc1,
      pc2: targetPc2,
      color: "#fbbf24",
    });

    let minX = targetPc1;
    let maxX = targetPc1;
    let minY = targetPc2;
    let maxY = targetPc2;
    for (const p of pts) {
      if (p.pc1 < minX) minX = p.pc1;
      if (p.pc1 > maxX) maxX = p.pc1;
      if (p.pc2 < minY) minY = p.pc2;
      if (p.pc2 > maxY) maxY = p.pc2;
    }

    const spanX = Math.max(maxX - minX, 0.04);
    const spanY = Math.max(maxY - minY, 0.04);
    const marginX = spanX * 0.16;
    const marginY = spanY * 0.18;

    return {
      points: pts,
      xMin: minX - marginX,
      xMax: maxX + marginX,
      yMin: minY - marginY,
      yMax: maxY + marginY,
    };
  }, [targetPc1, targetPc2, matches, hgFarmerComponents]);

  const toX = (pc1: number) => padL + ((pc1 - xMin) / (xMax - xMin)) * plotW;
  const toY = (pc2: number) =>
    padT + plotH - ((pc2 - yMin) / (yMax - yMin)) * plotH;

  const xTicks = [xMin, (xMin + xMax) / 2, xMax];
  const yTicks = [yMin, (yMin + yMax) / 2, yMax];

  return (
    <div className="rounded-xl border border-white/10 bg-[#0b101b]/90 p-3 space-y-2">
      <div className="flex items-center justify-between gap-2">
        <div className="font-mono text-[10px] uppercase tracking-[0.16em] text-teal-200">
          2D G25 PCA Plot (PC1 × PC2)
        </div>
        <div className="flex items-center gap-2.5 font-mono text-[9px] text-[#9aa4b5]">
          <span className="inline-flex items-center gap-1">
            <span className="h-2 w-2 rounded-full bg-amber-300 shadow-[0_0_6px_#fbbf24]" />
            You
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2 w-2 rounded-full bg-teal-400" />
            Closest
          </span>
          {hgFarmerComponents.length > 0 && (
            <span className="inline-flex items-center gap-1">
              <span className="h-2 w-2 rotate-45 bg-amber-500" />
              HG/Farmer
            </span>
          )}
        </div>
      </div>

      <div className="relative">
        <svg
          viewBox={`0 0 ${width} ${height}`}
          className="w-full rounded-lg border border-white/[0.06] bg-[#070a11]"
          role="img"
          aria-label="2D G25 PCA scatter plot of PC1 versus PC2"
        >
          <defs>
            <filter id="kladiaGoldGlow" x="-50%" y="-50%" width="200%" height="200%">
              <feGaussianBlur stdDeviation="2.5" result="blur" />
              <feMerge>
                <feMergeNode in="blur" />
                <feMergeNode in="SourceGraphic" />
              </feMerge>
            </filter>
          </defs>

          {/* Subtle Gridlines & Tick Labels */}
          {xTicks.map((tx, i) => {
            const x = toX(tx);
            return (
              <g key={`xt-${i}`}>
                <line
                  x1={x}
                  y1={padT}
                  x2={x}
                  y2={padT + plotH}
                  stroke="rgba(255,255,255,0.06)"
                  strokeDasharray="2 3"
                />
                <text
                  x={x}
                  y={height - 13}
                  textAnchor="middle"
                  fill="#7c8798"
                  fontSize="8"
                  fontFamily="monospace"
                >
                  {tx.toFixed(2)}
                </text>
              </g>
            );
          })}

          {yTicks.map((ty, i) => {
            const y = toY(ty);
            return (
              <g key={`yt-${i}`}>
                <line
                  x1={padL}
                  y1={y}
                  x2={padL + plotW}
                  y2={y}
                  stroke="rgba(255,255,255,0.06)"
                  strokeDasharray="2 3"
                />
                <text
                  x={padL - 5}
                  y={y + 3}
                  textAnchor="end"
                  fill="#7c8798"
                  fontSize="8"
                  fontFamily="monospace"
                >
                  {ty.toFixed(2)}
                </text>
              </g>
            );
          })}

          {/* Axis Titles */}
          <text
            x={padL + plotW / 2}
            y={height - 2}
            textAnchor="middle"
            fill="#9aa4b5"
            fontSize="8.5"
            fontFamily="monospace"
          >
            PC1
          </text>
          <text
            x={10}
            y={padT + plotH / 2}
            textAnchor="middle"
            fill="#9aa4b5"
            fontSize="8.5"
            fontFamily="monospace"
            transform={`rotate(-90 10 ${padT + plotH / 2})`}
          >
            PC2
          </text>

          {/* Plotted Points */}
          {points.map((pt) => {
            const cx = toX(pt.pc1);
            const cy = toY(pt.pc2);
            const isHovered = hovered?.id === pt.id;

            if (pt.kind === "hg") {
              const r = isHovered ? 5.2 : 4.0;
              const diamond = `${cx},${cy - r} ${cx + r},${cy} ${cx},${cy + r} ${cx - r},${cy}`;
              return (
                <polygon
                  key={pt.id}
                  points={diamond}
                  fill="#f59e0b"
                  fillOpacity={isHovered ? 1 : 0.85}
                  stroke="#0b0e15"
                  strokeWidth={1}
                  className="cursor-pointer transition-all"
                  onMouseEnter={() => setHovered(pt)}
                  onMouseLeave={() => setHovered(null)}
                />
              );
            }

            if (pt.kind === "match") {
              return (
                <circle
                  key={pt.id}
                  cx={cx}
                  cy={cy}
                  r={isHovered ? 4.8 : 3.4}
                  fill="#2dd4bf"
                  fillOpacity={isHovered ? 1 : 0.82}
                  stroke="#0b0e15"
                  strokeWidth={1}
                  className="cursor-pointer transition-all"
                  onMouseEnter={() => setHovered(pt)}
                  onMouseLeave={() => setHovered(null)}
                />
              );
            }

            // Target ("You") — glowing gold star/dot
            return (
              <g
                key={pt.id}
                className="cursor-pointer"
                onMouseEnter={() => setHovered(pt)}
                onMouseLeave={() => setHovered(null)}
              >
                <circle
                  cx={cx}
                  cy={cy}
                  r={8}
                  fill="#fbbf24"
                  fillOpacity={0.22}
                  filter="url(#kladiaGoldGlow)"
                />
                <circle
                  cx={cx}
                  cy={cy}
                  r={isHovered ? 5.5 : 4.6}
                  fill="#fde68a"
                  stroke="#d97706"
                  strokeWidth={1.6}
                  filter="url(#kladiaGoldGlow)"
                />
                <text
                  x={cx + 7}
                  y={cy - 5}
                  fill="#fef08a"
                  fontSize="8.5"
                  fontWeight="600"
                  fontFamily="monospace"
                >
                  You
                </text>
              </g>
            );
          })}
        </svg>

        {/* Compact Hover Tooltip */}
        {hovered && (
          <div className="pointer-events-none mt-1.5 rounded-lg border border-white/12 bg-black/70 px-2.5 py-1.5 text-[10.5px]">
            <div className="flex items-center justify-between gap-2">
              <span className="truncate font-semibold text-[#f7f2e7]">
                {hovered.label}
              </span>
              <span className="shrink-0 font-mono text-[9.5px] text-teal-200">
                ({hovered.pc1.toFixed(4)}, {hovered.pc2.toFixed(4)})
              </span>
            </div>
            <div className="text-[10px] text-[#9aa4b5]">{hovered.sublabel}</div>
          </div>
        )}
      </div>

      <p className="text-[9.5px] leading-relaxed text-[#7c8798]">
        PC1 × PC2 shows 2 of 25 G25 dimensions for visual orientation; genetic
        distance rankings and admixture models use all 25 dimensions.
      </p>
    </div>
  );
}
