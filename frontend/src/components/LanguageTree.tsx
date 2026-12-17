"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import * as d3 from "d3";
import type { LanguageTreeNode } from "@/lib/api";

interface LanguageTreeProps {
  root: LanguageTreeNode;
  onSelectNode: (glottocode: string) => void;
}

interface PositionedNode {
  id: string;
  data: LanguageTreeNode;
  depth: number;
  x: number; // vertical row position
  y: number; // horizontal indentation
  hasChildren: boolean;
  isCollapsed: boolean;
  parentPos?: { x: number; y: number };
}

/**
 * Interactive collapsible D3.js lineage tree (d3.hierarchy + elbow/curved links).
 * Uses an indented phylogenetic layout so deep Glottolog trees (10+ levels, e.g.
 * Indo-European -> ... -> Hindustani -> Urdu) stay legible inside the Atlas sidebar.
 */
export default function LanguageTree({
  root,
  onSelectNode,
}: LanguageTreeProps) {
  const svgRef = useRef<SVGSVGElement | null>(null);
  const [collapsedIds, setCollapsedIds] = useState<Set<string>>(new Set());

  // Reset collapsed state when switching to a different target tree
  useEffect(() => {
    setCollapsedIds(new Set());
  }, [root.id]);

  const { nodes, width, height } = useMemo(() => {
    const rowHeight = 26;
    const indentStep = 14;
    const marginTop = 14;
    const marginLeft = 14;

    // Build d3.hierarchy while respecting user-collapsed nodes
    const hierarchy = d3.hierarchy<LanguageTreeNode>(root, (d) => {
      if (collapsedIds.has(d.id)) return [];
      return d.children || [];
    });

    const positioned: PositionedNode[] = [];
    const coordMap = new Map<string, { x: number; y: number }>();

    let rowIndex = 0;
    let maxDepth = 0;

    hierarchy.eachBefore((hNode) => {
      const x = marginTop + rowIndex * rowHeight;
      const y = marginLeft + hNode.depth * indentStep;
      rowIndex += 1;
      if (hNode.depth > maxDepth) maxDepth = hNode.depth;

      coordMap.set(hNode.data.id, { x, y });
      const parentPos = hNode.parent
        ? coordMap.get(hNode.parent.data.id)
        : undefined;

      positioned.push({
        id: hNode.data.id,
        data: hNode.data,
        depth: hNode.depth,
        x,
        y,
        hasChildren: (hNode.data.children?.length ?? 0) > 0,
        isCollapsed: collapsedIds.has(hNode.data.id),
        parentPos,
      });
    });

    return {
      nodes: positioned,
      width: Math.max(300, marginLeft + maxDepth * indentStep + 185),
      height: Math.max(120, marginTop + rowIndex * rowHeight + 14),
    };
  }, [root, collapsedIds]);

  useEffect(() => {
    if (!svgRef.current) return;
    const svg = d3.select(svgRef.current);
    svg.selectAll("*").remove();

    const g = svg.append("g");

    // Draw smooth curved elbow links between parent and child
    const linkData = nodes.filter((n) => n.parentPos);
    g.selectAll("path.lineage-link")
      .data(linkData)
      .join("path")
      .attr("class", "lineage-link")
      .attr("fill", "none")
      .attr("stroke", (d) =>
        d.data.on_path ? "rgba(216, 181, 108, 0.75)" : "rgba(255, 255, 255, 0.16)"
      )
      .attr("stroke-width", (d) => (d.data.on_path ? 1.8 : 1.1))
      .attr("d", (d) => {
        const p = d.parentPos!;
        // Smooth L-curve from parent node down to child row
        const midX = d.x;
        const cornerR = 6;
        if (d.y > p.y + cornerR && midX > p.x + cornerR) {
          return `M${p.y},${p.x} L${p.y},${midX - cornerR} Q${p.y},${midX} ${p.y + cornerR},${midX} L${d.y - 6},${midX}`;
        }
        return `M${p.y},${p.x} L${p.y},${midX} L${d.y - 6},${midX}`;
      });

    // Draw nodes
    const nodeGroups = g
      .selectAll("g.lineage-node")
      .data(nodes)
      .join("g")
      .attr("class", "lineage-node")
      .attr("transform", (d) => `translate(${d.y},${d.x})`)
      .style("cursor", "pointer");

    // Outer halo for target language
    nodeGroups
      .filter((d) => d.data.is_target)
      .append("circle")
      .attr("r", 8)
      .attr("fill", "rgba(216, 181, 108, 0.22)")
      .attr("stroke", "rgba(216, 181, 108, 0.6)")
      .attr("stroke-width", 1);

    // Node circle (click toggles collapse if it has children, otherwise selects)
    nodeGroups
      .append("circle")
      .attr("r", (d) => (d.data.is_target ? 4.8 : d.data.on_path ? 3.8 : 3.0))
      .attr("fill", (d) => {
        if (d.data.is_target) return "#f0ce82";
        if (d.isCollapsed) return "#38bdf8";
        if (d.data.on_path) return "#d8b56c";
        return "#6b7280";
      })
      .attr("stroke", "#0b0e15")
      .attr("stroke-width", 1.3)
      .on("click", (event, d) => {
        event.stopPropagation();
        if (d.hasChildren) {
          setCollapsedIds((prev) => {
            const next = new Set(prev);
            if (next.has(d.id)) next.delete(d.id);
            else next.add(d.id);
            return next;
          });
        } else {
          onSelectNode(d.id);
        }
      });

    // Node label (click inspects that language/family)
    nodeGroups
      .append("text")
      .attr("x", 10)
      .attr("dy", "0.33em")
      .attr("font-size", (d) => (d.data.is_target ? "12px" : "11px"))
      .attr("font-weight", (d) =>
        d.data.is_target ? "600" : d.data.on_path ? "500" : "400"
      )
      .attr("fill", (d) => {
        if (d.data.is_target) return "#f7e3b5";
        if (d.data.on_path) return "#e6e2d8";
        return "#9c9789";
      })
      .text((d) => {
        const suffix = d.isCollapsed
          ? ` (+${d.data.children.length})`
          : d.data.level === "family"
          ? ""
          : d.data.level === "dialect"
          ? " · dialect"
          : "";
        return `${d.data.name}${suffix}`;
      })
      .on("click", (event, d) => {
        event.stopPropagation();
        if (!d.data.is_target) {
          onSelectNode(d.id);
        }
      });
  }, [nodes, onSelectNode]);

  return (
    <div className="atlas-scroll max-h-[340px] overflow-auto rounded-xl border border-white/10 bg-[#07090f]/75 p-2">
      <svg
        ref={svgRef}
        width={width}
        height={height}
        className="block select-none"
        role="img"
        aria-label={`D3 phylogenetic language tree for ${root.name}`}
      />
    </div>
  );
}
