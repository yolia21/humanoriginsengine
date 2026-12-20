"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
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

interface ViewBox {
  x: number;
  y: number;
  w: number;
  h: number;
}

const WIDTH = 340;
const HEIGHT = 220;
const PAD_L = 42;
const PAD_R = 14;
const PAD_T = 16;
const PAD_B = 30;
const PLOT_W = WIDTH - PAD_L - PAD_R;
const PLOT_H = HEIGHT - PAD_T - PAD_B;
const MIN_ZOOM = 1;
const MAX_ZOOM = 12;

function clampViewBox(vb: ViewBox): ViewBox {
  const w = Math.min(WIDTH, Math.max(WIDTH / MAX_ZOOM, vb.w));
  const h = Math.min(HEIGHT, Math.max(HEIGHT / MAX_ZOOM, vb.h));
  const x = Math.min(WIDTH - w, Math.max(0, vb.x));
  const y = Math.min(HEIGHT - h, Math.max(0, vb.y));
  return { x, y, w, h };
}

export default function G25PcaPlot({
  targetPc1,
  targetPc2,
  matches,
  hgFarmerComponents = [],
}: G25PcaPlotProps) {
  const svgRef = useRef<SVGSVGElement | null>(null);
  const dragRef = useRef<{
    active: boolean;
    startClientX: number;
    startClientY: number;
    startVb: ViewBox;
  }>({
    active: false,
    startClientX: 0,
    startClientY: 0,
    startVb: { x: 0, y: 0, w: WIDTH, h: HEIGHT },
  });

  const [vb, setVb] = useState<ViewBox>({ x: 0, y: 0, w: WIDTH, h: HEIGHT });
  const [isDragging, setIsDragging] = useState(false);
  const [hovered, setHovered] = useState<PlotPoint | null>(null);

  // Reset zoom/pan whenever a new target G25 profile is plotted
  useEffect(() => {
    setVb({ x: 0, y: 0, w: WIDTH, h: HEIGHT });
  }, [targetPc1, targetPc2]);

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

  const toX = (pc1: number) => PAD_L + ((pc1 - xMin) / (xMax - xMin)) * PLOT_W;
  const toY = (pc2: number) =>
    PAD_T + PLOT_H - ((pc2 - yMin) / (yMax - yMin)) * PLOT_H;

  const zoom = WIDTH / vb.w;
  const invSqrtZoom = 1 / Math.sqrt(Math.max(1, zoom));

  const applyZoom = useCallback((factor: number, anchorRatioX = 0.5, anchorRatioY = 0.5) => {
    setVb((cur) => {
      const curZoom = WIDTH / cur.w;
      const nextZoom = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, curZoom * factor));
      const nextW = WIDTH / nextZoom;
      const nextH = HEIGHT / nextZoom;
      const focusX = cur.x + cur.w * anchorRatioX;
      const focusY = cur.y + cur.h * anchorRatioY;
      return clampViewBox({
        x: focusX - nextW * anchorRatioX,
        y: focusY - nextH * anchorRatioY,
        w: nextW,
        h: nextH,
      });
    });
  }, []);

  const handleReset = useCallback(() => {
    setVb({ x: 0, y: 0, w: WIDTH, h: HEIGHT });
  }, []);

  // Non-passive mouse wheel zoom centered on cursor
  useEffect(() => {
    const svg = svgRef.current;
    if (!svg) return;
    const onWheel = (e: WheelEvent) => {
      e.preventDefault();
      const rect = svg.getBoundingClientRect();
      if (rect.width <= 0 || rect.height <= 0) return;
      const ratioX = Math.min(1, Math.max(0, (e.clientX - rect.left) / rect.width));
      const ratioY = Math.min(1, Math.max(0, (e.clientY - rect.top) / rect.height));
      const factor = e.deltaY < 0 ? 1.25 : 0.8;
      applyZoom(factor, ratioX, ratioY);
    };
    svg.addEventListener("wheel", onWheel, { passive: false });
    return () => svg.removeEventListener("wheel", onWheel);
  }, [applyZoom]);

  const handlePointerDown = (e: React.PointerEvent<SVGSVGElement>) => {
    if (e.button !== 0) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    dragRef.current = {
      active: true,
      startClientX: e.clientX,
      startClientY: e.clientY,
      startVb: vb,
    };
    setIsDragging(true);
  };

  const handlePointerMove = (e: React.PointerEvent<SVGSVGElement>) => {
    if (!dragRef.current.active || !svgRef.current) return;
    const rect = svgRef.current.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return;
    const dx = ((e.clientX - dragRef.current.startClientX) / rect.width) * dragRef.current.startVb.w;
    const dy = ((e.clientY - dragRef.current.startClientY) / rect.height) * dragRef.current.startVb.h;
    setVb(
      clampViewBox({
        x: dragRef.current.startVb.x - dx,
        y: dragRef.current.startVb.y - dy,
        w: dragRef.current.startVb.w,
        h: dragRef.current.startVb.h,
      })
    );
  };

  const handlePointerUp = (e: React.PointerEvent<SVGSVGElement>) => {
    if (dragRef.current.active) {
      dragRef.current.active = false;
      setIsDragging(false);
      if (e.currentTarget.hasPointerCapture(e.pointerId)) {
        e.currentTarget.releasePointerCapture(e.pointerId);
      }
    }
  };

  const xTicks = [xMin, (xMin + xMax) / 2, xMax];
  const yTicks = [yMin, (yMin + yMax) / 2, yMax];

  return (
    <div className="rounded-xl border border-white/10 bg-[#0b101b]/90 p-3 space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="font-mono text-[10px] uppercase tracking-[0.16em] text-teal-200">
          2D G25 PCA Plot (PC1 × PC2)
        </div>
        <div className="flex items-center gap-2 font-mono text-[9px] text-[#9aa4b5]">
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
        {/* Top-Right Compact Zoom Controls (+, -, Reset) */}
        <div className="absolute right-2 top-2 z-10 flex items-center gap-1 rounded-lg border border-white/12 bg-[#0b101b]/88 p-0.5 backdrop-blur-md">
          {zoom > 1.05 && (
            <span className="px-1 font-mono text-[9px] text-teal-200">
              {zoom.toFixed(1)}×
            </span>
          )}
          <button
            type="button"
            onClick={() => applyZoom(1.4)}
            aria-label="Zoom in PCA plot"
            title="Zoom in"
            className="flex h-5 w-5 items-center justify-center rounded font-mono text-xs text-[#e6e2d8] transition hover:bg-white/12 hover:text-white"
          >
            +
          </button>
          <button
            type="button"
            onClick={() => applyZoom(1 / 1.4)}
            aria-label="Zoom out PCA plot"
            title="Zoom out"
            className="flex h-5 w-5 items-center justify-center rounded font-mono text-xs text-[#e6e2d8] transition hover:bg-white/12 hover:text-white"
          >
            −
          </button>
          <button
            type="button"
            onClick={handleReset}
            aria-label="Reset PCA plot zoom"
            title="Reset zoom"
            className="rounded px-1.5 py-0.5 font-mono text-[9px] text-[#c5c0b4] transition hover:bg-white/12 hover:text-white"
          >
            Reset
          </button>
        </div>

        <svg
          ref={svgRef}
          viewBox={`${vb.x} ${vb.y} ${vb.w} ${vb.h}`}
          onPointerDown={handlePointerDown}
          onPointerMove={handlePointerMove}
          onPointerUp={handlePointerUp}
          onPointerCancel={handlePointerUp}
          className={`w-full select-none rounded-lg border border-white/[0.06] bg-[#070a11] touch-none ${
            isDragging ? "cursor-grabbing" : "cursor-grab"
          }`}
          role="img"
          aria-label="Interactive zoomable 2D G25 PCA scatter plot of PC1 versus PC2"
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
                  y1={PAD_T}
                  x2={x}
                  y2={PAD_T + PLOT_H}
                  stroke="rgba(255,255,255,0.06)"
                  strokeWidth={invSqrtZoom}
                  strokeDasharray={`${2 * invSqrtZoom} ${3 * invSqrtZoom}`}
                />
                <text
                  x={x}
                  y={HEIGHT - 13}
                  textAnchor="middle"
                  fill="#7c8798"
                  fontSize={8 * invSqrtZoom}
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
                  x1={PAD_L}
                  y1={y}
                  x2={PAD_L + PLOT_W}
                  y2={y}
                  stroke="rgba(255,255,255,0.06)"
                  strokeWidth={invSqrtZoom}
                  strokeDasharray={`${2 * invSqrtZoom} ${3 * invSqrtZoom}`}
                />
                <text
                  x={PAD_L - 5}
                  y={y + 3 * invSqrtZoom}
                  textAnchor="end"
                  fill="#7c8798"
                  fontSize={8 * invSqrtZoom}
                  fontFamily="monospace"
                >
                  {ty.toFixed(2)}
                </text>
              </g>
            );
          })}

          {/* Axis Titles */}
          <text
            x={PAD_L + PLOT_W / 2}
            y={HEIGHT - 2}
            textAnchor="middle"
            fill="#9aa4b5"
            fontSize={8.5 * invSqrtZoom}
            fontFamily="monospace"
          >
            PC1
          </text>
          <text
            x={10}
            y={PAD_T + PLOT_H / 2}
            textAnchor="middle"
            fill="#9aa4b5"
            fontSize={8.5 * invSqrtZoom}
            fontFamily="monospace"
            transform={`rotate(-90 10 ${PAD_T + PLOT_H / 2})`}
          >
            PC2
          </text>

          {/* Plotted Points (radii & fonts scaled by 1 / sqrt(zoom)) */}
          {points.map((pt) => {
            const cx = toX(pt.pc1);
            const cy = toY(pt.pc2);
            const isHovered = hovered?.id === pt.id;

            if (pt.kind === "hg") {
              const r = (isHovered ? 5.2 : 4.0) * invSqrtZoom;
              const diamond = `${cx},${cy - r} ${cx + r},${cy} ${cx},${cy + r} ${cx - r},${cy}`;
              return (
                <polygon
                  key={pt.id}
                  points={diamond}
                  fill="#f59e0b"
                  fillOpacity={isHovered ? 1 : 0.85}
                  stroke="#0b0e15"
                  strokeWidth={1 * invSqrtZoom}
                  className="cursor-pointer"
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
                  r={(isHovered ? 4.8 : 3.4) * invSqrtZoom}
                  fill="#2dd4bf"
                  fillOpacity={isHovered ? 1 : 0.82}
                  stroke="#0b0e15"
                  strokeWidth={1 * invSqrtZoom}
                  className="cursor-pointer"
                  onMouseEnter={() => setHovered(pt)}
                  onMouseLeave={() => setHovered(null)}
                />
              );
            }

            // Target ("You") — glowing gold dot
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
                  r={8 * invSqrtZoom}
                  fill="#fbbf24"
                  fillOpacity={0.22}
                  filter="url(#kladiaGoldGlow)"
                />
                <circle
                  cx={cx}
                  cy={cy}
                  r={(isHovered ? 5.5 : 4.6) * invSqrtZoom}
                  fill="#fde68a"
                  stroke="#d97706"
                  strokeWidth={1.6 * invSqrtZoom}
                  filter="url(#kladiaGoldGlow)"
                />
                <text
                  x={cx + 7 * invSqrtZoom}
                  y={cy - 5 * invSqrtZoom}
                  fill="#fef08a"
                  fontSize={8.5 * invSqrtZoom}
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
        Scroll to zoom (1×–12×) &amp; drag to pan. PC1 × PC2 displays 2 of 25
        G25 dimensions; genetic distance rankings use all 25.
      </p>
    </div>
  );
}
