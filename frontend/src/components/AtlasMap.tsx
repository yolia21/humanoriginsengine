"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import * as maplibregl from "maplibre-gl";
import {
  formatYearRange,
  type AncientOriginComponent,
  type EmpireFeatureCollection,
  type G25Match,
  type HaplogroupRecord,
  type LanguageTreeResponse,
  type MigrationWave,
  type SurnameResult,
} from "@/lib/api";
import { getCountryCoords } from "@/lib/countryCoords";
import {
  interpolateArc,
  interpolateSpline,
  sampleDirectionArrows,
} from "@/lib/curves";

const CARTO_DARK_MATTER_STYLE =
  "https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json";

// Empire layers (Phase 1)
const EMPIRE_SOURCE_ID = "historical-empires";
const FILL_LAYER_ID = "empires-fill";
const LINE_LAYER_ID = "empires-line";
const HOVER_FILL_LAYER_ID = "empires-hover-fill";
const HOVER_LINE_LAYER_ID = "empires-hover-line";

// Migration layers (Phase 2)
const MIGRATION_ARCS_SOURCE_ID = "migration-arcs";
const MIGRATION_ARROWS_SOURCE_ID = "migration-arrows";
const MIGRATION_GLOW_LAYER_ID = "migration-arcs-glow";
const MIGRATION_LINE_LAYER_ID = "migration-arcs-line";
const MIGRATION_ARROW_LAYER_ID = "migration-arrows-layer";
const ARROW_IMAGE_ID = "migration-arrow-sdf";

// Language lineage layers (Phase 2)
const LANG_EDGES_SOURCE_ID = "language-edges";
const LANG_NODES_SOURCE_ID = "language-nodes";
const LANG_EDGES_LAYER_ID = "language-edges-line";
const LANG_NODES_HALO_LAYER_ID = "language-nodes-halo";
const LANG_NODES_CIRCLE_LAYER_ID = "language-nodes-circle";

// DNA Haplogroup & G25 layers (Phase 3)
const DNA_ARC_SOURCE_ID = "dna-dispersal-arc";
const DNA_ARROW_SOURCE_ID = "dna-dispersal-arrows";
const DNA_ORIGIN_SOURCE_ID = "dna-origin-point";
const DNA_ARC_GLOW_LAYER_ID = "dna-arc-glow";
const DNA_ARC_LINE_LAYER_ID = "dna-arc-line";
const DNA_ARROW_LAYER_ID = "dna-arrow-layer";
const DNA_ORIGIN_HALO_LAYER_ID = "dna-origin-halo";
const DNA_ORIGIN_CIRCLE_LAYER_ID = "dna-origin-circle";

const G25_SOURCE_ID = "g25-proximity-points";
const G25_HEATMAP_LAYER_ID = "g25-proximity-heatmap";
const G25_HALO_LAYER_ID = "g25-proximity-halo";
const G25_CIRCLE_LAYER_ID = "g25-proximity-circle";
const G25_LABEL_LAYER_ID = "g25-proximity-labels";

const EMPIRE_PALETTE = [
  { fill: "#c9964c", stroke: "#ebd09c" },
  { fill: "#3e8b9b", stroke: "#8bd0de" },
  { fill: "#a84a4a", stroke: "#e59696" },
  { fill: "#5a8f63", stroke: "#a2d4aa" },
  { fill: "#7d64a8", stroke: "#c4b0e8" },
  { fill: "#c26e46", stroke: "#f0b08f" },
  { fill: "#4b76ad", stroke: "#9ac0ed" },
  { fill: "#a68b3e", stroke: "#e6d28e" },
  { fill: "#3f947c", stroke: "#8cdbc4" },
  { fill: "#9e5378", stroke: "#e39ec0" },
  { fill: "#6a8a3d", stroke: "#b7d689" },
  { fill: "#596ab0", stroke: "#a5b4f0" },
  { fill: "#b85c3a", stroke: "#eda387" },
  { fill: "#3b8096", stroke: "#89cce0" },
  { fill: "#8f6f46", stroke: "#d4b992" },
  { fill: "#84559c", stroke: "#cfa3e6" },
];

function hashString(input: string): number {
  let hash = 2166136261;
  for (let i = 0; i < input.length; i++) {
    hash ^= input.charCodeAt(i);
    hash = Math.imul(hash, 16777619);
  }
  return Math.abs(hash);
}

function getEmpireColors(name: string): { fill: string; stroke: string } {
  const idx = hashString(name.toLowerCase()) % EMPIRE_PALETTE.length;
  return EMPIRE_PALETTE[idx];
}

function createArrowImageData(): ImageData {
  const size = 24;
  const canvas = document.createElement("canvas");
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext("2d")!;
  ctx.clearRect(0, 0, size, size);
  ctx.fillStyle = "#ffffff";
  ctx.beginPath();
  ctx.moveTo(size / 2, 3);
  ctx.lineTo(size - 4, size - 4);
  ctx.lineTo(size / 2, size - 9);
  ctx.lineTo(4, size - 4);
  ctx.closePath();
  ctx.fill();
  return ctx.getImageData(0, 0, size, size);
}

interface TooltipInfo {
  x: number;
  y: number;
  category: string;
  title: string;
  subtitle?: string | null;
  detail?: string | null;
}

interface AtlasMapProps {
  empires: EmpireFeatureCollection | null;
  selectedSurname: SurnameResult | null;
  onClearSurname: () => void;
  languageTree: LanguageTreeResponse | null;
  onClearLanguage: () => void;
  migrations: MigrationWave[];
  showAllMigrations: boolean;
  selectedMigration: MigrationWave | null;
  onClearMigration: () => void;
  selectedHaplogroup: HaplogroupRecord | null;
  onClearHaplogroup: () => void;
  g25Matches: G25Match[];
  onClearG25: () => void;
  hgFarmerComponents?: AncientOriginComponent[];
}

export default function AtlasMap({
  empires,
  selectedSurname,
  onClearSurname,
  languageTree,
  onClearLanguage,
  migrations,
  showAllMigrations,
  selectedMigration,
  onClearMigration,
  selectedHaplogroup,
  onClearHaplogroup,
  g25Matches,
  onClearG25,
  hgFarmerComponents = [],
}: AtlasMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const markerRef = useRef<maplibregl.Marker | null>(null);
  const [mapLoaded, setMapLoaded] = useState(false);
  const [tooltip, setTooltip] = useState<TooltipInfo | null>(null);
  const [g25DisplayMode, setG25DisplayMode] = useState<"heatmap" | "pins">(
    "heatmap"
  );

  // 1. Named historical empire polygons
  const styledEmpires = useMemo<EmpireFeatureCollection>(() => {
    if (!empires) return { type: "FeatureCollection", features: [] };
    const namedFeatures = empires.features
      .filter((feat) => {
        const props = feat.properties;
        const name = props?.NAME || props?.PARTOF || props?.SUBJECTO;
        return typeof name === "string" && name.trim().length > 0;
      })
      .map((feat) => {
        const props = feat.properties || {};
        const displayName = (
          props.NAME ||
          props.PARTOF ||
          props.SUBJECTO ||
          ""
        ).trim();
        const colorKey = (props.PARTOF || displayName).trim();
        const { fill, stroke } = getEmpireColors(colorKey);
        return {
          ...feat,
          properties: {
            ...props,
            _displayName: displayName,
            _fillColor: fill,
            _strokeColor: stroke,
          },
        };
      });
    return { type: "FeatureCollection", features: namedFeatures };
  }, [empires]);

  // 2. Curved Migration arcs & arrows (also highlights migrations linked to selectedHaplogroup)
  const { migrationArcsGeoJson, migrationArrowsGeoJson } = useMemo(() => {
    const arcFeatures: GeoJSON.Feature<GeoJSON.LineString>[] = [];
    const arrowFeatures: GeoJSON.Feature<GeoJSON.Point>[] = [];
    const linkedIds = new Set(selectedHaplogroup?.linked_migration_ids || []);

    const visibleMigrations = migrations.filter(
      (m) =>
        showAllMigrations ||
        m.is_active ||
        linkedIds.has(m.id) ||
        (selectedMigration && selectedMigration.id === m.id)
    );

    for (const m of visibleMigrations) {
      const isSelected =
        selectedMigration?.id === m.id || linkedIds.has(m.id);
      const isHighlighted = isSelected || m.is_active;
      const branches = [m.waypoints];
      if (m.secondary_waypoints && m.secondary_waypoints.length >= 2) {
        branches.push(m.secondary_waypoints);
      }

      const eraLabel = formatYearRange(m.start_year, m.end_year);
      const routeLabel = `${m.origin_name} → ${m.destination_name}`;

      for (const branch of branches) {
        const curved = interpolateSpline(branch, 16);
        arcFeatures.push({
          type: "Feature",
          geometry: { type: "LineString", coordinates: curved },
          properties: {
            id: m.id,
            name: m.name,
            era: eraLabel,
            route: routeLabel,
            color: m.color,
            active: isHighlighted ? 1 : 0,
            selected: isSelected ? 1 : 0,
          },
        });

        const arrows = sampleDirectionArrows(
          curved,
          branch.length >= 6 ? 3 : 2
        );
        for (const arrow of arrows) {
          arrowFeatures.push({
            type: "Feature",
            geometry: { type: "Point", coordinates: arrow.coord },
            properties: {
              id: m.id,
              color: m.color,
              bearing: arrow.bearing,
              active: isHighlighted ? 1 : 0,
              selected: isSelected ? 1 : 0,
            },
          });
        }
      }
    }

    return {
      migrationArcsGeoJson: {
        type: "FeatureCollection",
        features: arcFeatures,
      } as GeoJSON.FeatureCollection,
      migrationArrowsGeoJson: {
        type: "FeatureCollection",
        features: arrowFeatures,
      } as GeoJSON.FeatureCollection,
    };
  }, [migrations, showAllMigrations, selectedMigration, selectedHaplogroup]);

  // 3. Language lineage nodes & curved arcs
  const { languageEdgesGeoJson, languageNodesGeoJson } = useMemo(() => {
    if (!languageTree) {
      return {
        languageEdgesGeoJson: {
          type: "FeatureCollection",
          features: [],
        } as GeoJSON.FeatureCollection,
        languageNodesGeoJson: {
          type: "FeatureCollection",
          features: [],
        } as GeoJSON.FeatureCollection,
      };
    }

    const edgeFeatures: GeoJSON.Feature<GeoJSON.LineString>[] =
      languageTree.geo_edges.map((edge) => ({
        type: "Feature",
        geometry: {
          type: "LineString",
          coordinates: interpolateArc(edge.from, edge.to, 24, 0.2),
        },
        properties: { on_path: edge.on_path ? 1 : 0 },
      }));

    const nodeFeatures: GeoJSON.Feature<GeoJSON.Point>[] =
      languageTree.geo_nodes.map((node) => ({
        type: "Feature",
        geometry: {
          type: "Point",
          coordinates: [node.longitude, node.latitude],
        },
        properties: {
          id: node.id,
          name: node.name,
          level: node.level,
          is_target: node.is_target ? 1 : 0,
          on_path: node.on_path ? 1 : 0,
        },
      }));

    return {
      languageEdgesGeoJson: {
        type: "FeatureCollection",
        features: edgeFeatures,
      } as GeoJSON.FeatureCollection,
      languageNodesGeoJson: {
        type: "FeatureCollection",
        features: nodeFeatures,
      } as GeoJSON.FeatureCollection,
    };
  }, [languageTree]);

  // 4. DNA Haplogroup Origin & Dispersal Arc (Magenta/Violet)
  const { dnaArcGeoJson, dnaArrowsGeoJson, dnaOriginGeoJson } = useMemo(() => {
    if (!selectedHaplogroup) {
      const empty: GeoJSON.FeatureCollection = {
        type: "FeatureCollection",
        features: [],
      };
      return {
        dnaArcGeoJson: empty,
        dnaArrowsGeoJson: empty,
        dnaOriginGeoJson: empty,
      };
    }

    const rawWaypoints =
      selectedHaplogroup.waypoints && selectedHaplogroup.waypoints.length > 0
        ? selectedHaplogroup.waypoints
        : selectedHaplogroup.dispersal_waypoints.map((coord, idx) => ({
            label:
              idx === 0
                ? selectedHaplogroup.origin_region
                : `Dispersal Stage ${idx + 1}`,
            lng: coord[0],
            lat: coord[1],
            date_label:
              idx === 0
                ? `~${selectedHaplogroup.estimated_age_ybp.toLocaleString()} YBP`
                : "Later Dispersal",
            clade_stage: selectedHaplogroup.ftdna_name ?? selectedHaplogroup.id,
          }));

    const coords: [number, number][] = rawWaypoints.map((w) => [w.lng, w.lat]);
    const curved = interpolateSpline(coords, 18);
    const arrows = sampleDirectionArrows(
      curved,
      Math.max(3, rawWaypoints.length)
    );

    return {
      dnaArcGeoJson: {
        type: "FeatureCollection",
        features: [
          {
            type: "Feature",
            geometry: { type: "LineString", coordinates: curved },
            properties: {
              id: selectedHaplogroup.ftdna_name ?? selectedHaplogroup.id,
              type: selectedHaplogroup.type,
              origin: selectedHaplogroup.origin_region,
              age: `~${selectedHaplogroup.estimated_age_ybp.toLocaleString()} YBP`,
            },
          },
        ],
      } as GeoJSON.FeatureCollection,
      dnaArrowsGeoJson: {
        type: "FeatureCollection",
        features: arrows.map((a) => ({
          type: "Feature",
          geometry: { type: "Point", coordinates: a.coord },
          properties: { bearing: a.bearing },
        })),
      } as GeoJSON.FeatureCollection,
      dnaOriginGeoJson: {
        type: "FeatureCollection",
        features: rawWaypoints.map((w, idx) => ({
          type: "Feature",
          geometry: {
            type: "Point",
            coordinates: [w.lng, w.lat],
          },
          properties: {
            id: selectedHaplogroup.ftdna_name ?? selectedHaplogroup.id,
            type: selectedHaplogroup.type,
            origin: selectedHaplogroup.origin_region,
            age: `~${selectedHaplogroup.estimated_age_ybp.toLocaleString()} YBP`,
            step: idx + 1,
            label: w.label,
            date_label: w.date_label,
            clade_stage: w.clade_stage,
            is_origin: idx === 0,
            is_terminal: idx === rawWaypoints.length - 1,
          },
        })),
      } as GeoJSON.FeatureCollection,
    };
  }, [selectedHaplogroup]);

  // 5. G25 Genetic Distance Heatmap & Proximity Circles OR Hunter-Gatherer & Farmer Homelands
  const g25GeoJson = useMemo<GeoJSON.FeatureCollection>(() => {
    if (hgFarmerComponents.length > 0) {
      return {
        type: "FeatureCollection",
        features: hgFarmerComponents
          .filter(
            (c) =>
              typeof c.lat === "number" &&
              typeof c.lon === "number" &&
              (c.lat !== 0 || c.lon !== 0)
          )
          .map((c, idx) => {
            const weight = Math.min(1, c.percentage / 60);
            return {
              type: "Feature",
              geometry: {
                type: "Point",
                coordinates: [c.lon as number, c.lat as number],
              },
              properties: {
                rank: idx + 1,
                name: c.name,
                era: c.category || "Ancient",
                region: `${c.percentage.toFixed(1)}% · ${c.category || "Ancestral Component"}`,
                distance: `${c.percentage.toFixed(1)}%`,
                closeness: weight,
                haloColor: c.color || "#d8b56c",
                coreColor: c.color || "#f5e1b3",
                haloRadius: 14 + weight * 22,
                coreRadius: 6 + weight * 7,
                opacity: 0.55 + weight * 0.4,
              },
            };
          }),
      };
    }

    if (g25Matches.length === 0) {
      return { type: "FeatureCollection", features: [] };
    }

    return {
      type: "FeatureCollection",
      features: g25Matches.map((m, idx) => {
        const t = Math.max(0, Math.min(1, 1 - (m.distance - 0.015) / 0.11));
        const closeness = Math.pow(t, 1.35);
        const dotColor =
          closeness >= 0.82
            ? "#fecaca"
            : closeness >= 0.62
            ? "#ef4444"
            : closeness >= 0.38
            ? "#f59e0b"
            : closeness >= 0.15
            ? "#8b5cf6"
            : "#3b82f6";
        return {
          type: "Feature",
          geometry: { type: "Point", coordinates: [m.longitude, m.latitude] },
          properties: {
            rank: idx + 1,
            name: m.name.replace(/_/g, " "),
            era: m.era,
            region: m.region,
            distance: m.distance.toFixed(4),
            closeness,
            haloColor: dotColor,
            coreColor: dotColor,
            haloRadius: 10 + closeness * 16,
            coreRadius: 3.8 + closeness * 3.4,
            opacity: 0.65 + closeness * 0.35,
          },
        };
      }),
    };
  }, [g25Matches, hgFarmerComponents]);

  // Initialize MapLibre GL JS once
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    maplibregl.setWorkerUrl("/maplibre-gl-worker.mjs");

    const map = new maplibregl.Map({
      container: containerRef.current,
      style: CARTO_DARK_MATTER_STYLE,
      center: [28, 28],
      zoom: 2.1,
      minZoom: 1.3,
      maxZoom: 11,
      attributionControl: false,
    });

    map.addControl(
      new maplibregl.NavigationControl({ showCompass: true, showZoom: true }),
      "top-right"
    );
    map.addControl(
      new maplibregl.AttributionControl({ compact: true }),
      "bottom-right"
    );

    map.on("load", () => {
      if (!map.hasImage(ARROW_IMAGE_ID)) {
        map.addImage(ARROW_IMAGE_ID, createArrowImageData(), { sdf: true });
      }

      // --- Empires (Phase 1) ---
      map.addSource(EMPIRE_SOURCE_ID, {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      });
      map.addLayer({
        id: FILL_LAYER_ID,
        type: "fill",
        source: EMPIRE_SOURCE_ID,
        paint: {
          "fill-color": ["coalesce", ["get", "_fillColor"], "#c9964c"],
          "fill-opacity": 0.32,
        },
      });
      map.addLayer({
        id: LINE_LAYER_ID,
        type: "line",
        source: EMPIRE_SOURCE_ID,
        paint: {
          "line-color": ["coalesce", ["get", "_strokeColor"], "#ebd09c"],
          "line-width": ["interpolate", ["linear"], ["zoom"], 1.5, 0.7, 6, 1.5],
          "line-opacity": 0.62,
        },
      });
      map.addLayer({
        id: HOVER_FILL_LAYER_ID,
        type: "fill",
        source: EMPIRE_SOURCE_ID,
        filter: ["==", ["get", "_displayName"], ""],
        paint: {
          "fill-color": ["coalesce", ["get", "_fillColor"], "#d8b56c"],
          "fill-opacity": 0.52,
        },
      });
      map.addLayer({
        id: HOVER_LINE_LAYER_ID,
        type: "line",
        source: EMPIRE_SOURCE_ID,
        filter: ["==", ["get", "_displayName"], ""],
        paint: {
          "line-color": "#f6e7c1",
          "line-width": 2,
          "line-opacity": 0.95,
        },
      });

      // --- Migrations (Phase 2) ---
      map.addSource(MIGRATION_ARCS_SOURCE_ID, {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      });
      map.addSource(MIGRATION_ARROWS_SOURCE_ID, {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      });
      map.addLayer({
        id: MIGRATION_GLOW_LAYER_ID,
        type: "line",
        source: MIGRATION_ARCS_SOURCE_ID,
        layout: { "line-cap": "round", "line-join": "round" },
        paint: {
          "line-color": ["get", "color"],
          "line-width": [
            "case",
            ["==", ["get", "selected"], 1],
            12,
            ["==", ["get", "active"], 1],
            9,
            4,
          ],
          "line-opacity": [
            "case",
            ["==", ["get", "selected"], 1],
            0.34,
            ["==", ["get", "active"], 1],
            0.22,
            0.06,
          ],
          "line-blur": 4,
        },
      });
      map.addLayer({
        id: MIGRATION_LINE_LAYER_ID,
        type: "line",
        source: MIGRATION_ARCS_SOURCE_ID,
        layout: { "line-cap": "round", "line-join": "round" },
        paint: {
          "line-color": ["get", "color"],
          "line-width": [
            "case",
            ["==", ["get", "selected"], 1],
            3.6,
            ["==", ["get", "active"], 1],
            2.6,
            1.4,
          ],
          "line-opacity": [
            "case",
            ["==", ["get", "selected"], 1],
            0.98,
            ["==", ["get", "active"], 1],
            0.88,
            0.35,
          ],
        },
      });
      map.addLayer({
        id: MIGRATION_ARROW_LAYER_ID,
        type: "symbol",
        source: MIGRATION_ARROWS_SOURCE_ID,
        layout: {
          "icon-image": ARROW_IMAGE_ID,
          "icon-size": [
            "case",
            ["==", ["get", "selected"], 1],
            0.85,
            ["==", ["get", "active"], 1],
            0.7,
            0.5,
          ],
          "icon-rotate": ["get", "bearing"],
          "icon-rotation-alignment": "map",
          "icon-allow-overlap": true,
          "icon-ignore-placement": true,
        },
        paint: {
          "icon-color": ["get", "color"],
          "icon-opacity": [
            "case",
            ["==", ["get", "selected"], 1],
            1.0,
            ["==", ["get", "active"], 1],
            0.92,
            0.4,
          ],
        },
      });

      // --- Languages (Phase 2) ---
      map.addSource(LANG_EDGES_SOURCE_ID, {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      });
      map.addSource(LANG_NODES_SOURCE_ID, {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      });
      map.addLayer({
        id: LANG_EDGES_LAYER_ID,
        type: "line",
        source: LANG_EDGES_SOURCE_ID,
        layout: { "line-cap": "round" },
        paint: {
          "line-color": [
            "case",
            ["==", ["get", "on_path"], 1],
            "#f0ce82",
            "#38bdf8",
          ],
          "line-width": ["case", ["==", ["get", "on_path"], 1], 2.4, 1.4],
          "line-opacity": ["case", ["==", ["get", "on_path"], 1], 0.9, 0.55],
          "line-dasharray": [2, 1.5],
        },
      });
      map.addLayer({
        id: LANG_NODES_HALO_LAYER_ID,
        type: "circle",
        source: LANG_NODES_SOURCE_ID,
        paint: {
          "circle-radius": [
            "case",
            ["==", ["get", "is_target"], 1],
            14,
            ["==", ["get", "on_path"], 1],
            9,
            6,
          ],
          "circle-color": [
            "case",
            ["==", ["get", "is_target"], 1],
            "#f0ce82",
            ["==", ["get", "on_path"], 1],
            "#d8b56c",
            "#38bdf8",
          ],
          "circle-opacity": [
            "case",
            ["==", ["get", "is_target"], 1],
            0.28,
            0.18,
          ],
        },
      });
      map.addLayer({
        id: LANG_NODES_CIRCLE_LAYER_ID,
        type: "circle",
        source: LANG_NODES_SOURCE_ID,
        paint: {
          "circle-radius": [
            "case",
            ["==", ["get", "is_target"], 1],
            6.5,
            ["==", ["get", "on_path"], 1],
            4.8,
            3.8,
          ],
          "circle-color": [
            "case",
            ["==", ["get", "is_target"], 1],
            "#f7dfa3",
            ["==", ["get", "on_path"], 1],
            "#d8b56c",
            "#38bdf8",
          ],
          "circle-stroke-color": "#0b0e15",
          "circle-stroke-width": 1.6,
        },
      });

      // --- DNA Haplogroup Dispersal (Phase 3 - Magenta/Violet) ---
      map.addSource(DNA_ARC_SOURCE_ID, {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      });
      map.addSource(DNA_ARROW_SOURCE_ID, {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      });
      map.addSource(DNA_ORIGIN_SOURCE_ID, {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      });
      map.addLayer({
        id: DNA_ARC_GLOW_LAYER_ID,
        type: "line",
        source: DNA_ARC_SOURCE_ID,
        layout: { "line-cap": "round", "line-join": "round" },
        paint: {
          "line-color": "#d946ef",
          "line-width": 12,
          "line-opacity": 0.34,
          "line-blur": 5,
        },
      });
      map.addLayer({
        id: DNA_ARC_LINE_LAYER_ID,
        type: "line",
        source: DNA_ARC_SOURCE_ID,
        layout: { "line-cap": "round", "line-join": "round" },
        paint: {
          "line-color": "#f0abfc",
          "line-width": 3.4,
          "line-opacity": 0.96,
        },
      });
      map.addLayer({
        id: DNA_ARROW_LAYER_ID,
        type: "symbol",
        source: DNA_ARROW_SOURCE_ID,
        layout: {
          "icon-image": ARROW_IMAGE_ID,
          "icon-size": 0.85,
          "icon-rotate": ["get", "bearing"],
          "icon-rotation-alignment": "map",
          "icon-allow-overlap": true,
          "icon-ignore-placement": true,
        },
        paint: {
          "icon-color": "#f5d0fe",
          "icon-opacity": 0.98,
        },
      });
      map.addLayer({
        id: DNA_ORIGIN_HALO_LAYER_ID,
        type: "circle",
        source: DNA_ORIGIN_SOURCE_ID,
        paint: {
          "circle-radius": [
            "case",
            ["==", ["get", "is_origin"], true],
            19,
            14,
          ],
          "circle-color": "#d946ef",
          "circle-opacity": [
            "case",
            ["==", ["get", "is_origin"], true],
            0.32,
            0.18,
          ],
        },
      });
      map.addLayer({
        id: DNA_ORIGIN_CIRCLE_LAYER_ID,
        type: "circle",
        source: DNA_ORIGIN_SOURCE_ID,
        paint: {
          "circle-radius": [
            "case",
            ["==", ["get", "is_origin"], true],
            10.5,
            9,
          ],
          "circle-color": [
            "case",
            ["==", ["get", "is_origin"], true],
            "#e879f9",
            ["==", ["get", "is_terminal"], true],
            "#c084fc",
            "#581c87",
          ],
          "circle-stroke-color": "#fae8ff",
          "circle-stroke-width": 2,
        },
      });
      map.addLayer({
        id: "dna-origin-step-label-layer",
        type: "symbol",
        source: DNA_ORIGIN_SOURCE_ID,
        layout: {
          "text-field": ["to-string", ["get", "step"]],
          "text-size": 10.5,
          "text-font": ["Open Sans Bold", "Arial Unicode MS Bold"],
          "text-allow-overlap": true,
          "text-ignore-placement": true,
        },
        paint: {
          "text-color": "#ffffff",
        },
      });

      // --- G25 Genetic Distance Heatmap, Interactive Dots & Top-6 Labels ---
      map.addSource(G25_SOURCE_ID, {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      });
      map.addLayer({
        id: G25_HEATMAP_LAYER_ID,
        type: "heatmap",
        source: G25_SOURCE_ID,
        paint: {
          "heatmap-weight": ["coalesce", ["get", "closeness"], 0],
          "heatmap-intensity": [
            "interpolate",
            ["linear"],
            ["zoom"],
            2,
            1.0,
            5,
            1.35,
            8,
            1.65,
          ],
          "heatmap-radius": [
            "interpolate",
            ["linear"],
            ["zoom"],
            2,
            26,
            5,
            52,
            8,
            82,
          ],
          "heatmap-opacity": [
            "interpolate",
            ["linear"],
            ["zoom"],
            2,
            0.82,
            5,
            0.7,
            8,
            0.55,
          ],
          "heatmap-color": [
            "interpolate",
            ["linear"],
            ["heatmap-density"],
            0.0,
            "rgba(15, 23, 42, 0)",
            0.15,
            "rgba(59, 130, 246, 0.35)",
            0.38,
            "rgba(139, 92, 246, 0.55)",
            0.62,
            "rgba(245, 158, 11, 0.75)",
            0.82,
            "rgba(239, 68, 68, 0.88)",
            1.0,
            "rgba(254, 202, 202, 0.95)",
          ],
        },
      });
      map.addLayer({
        id: G25_HALO_LAYER_ID,
        type: "circle",
        source: G25_SOURCE_ID,
        paint: {
          "circle-radius": ["get", "haloRadius"],
          "circle-color": ["coalesce", ["get", "haloColor"], "#e879f9"],
          "circle-opacity": ["*", ["get", "opacity"], 0.32],
          "circle-blur": 0.5,
        },
      });
      map.addLayer({
        id: G25_CIRCLE_LAYER_ID,
        type: "circle",
        source: G25_SOURCE_ID,
        paint: {
          "circle-radius": ["get", "coreRadius"],
          "circle-color": ["coalesce", ["get", "coreColor"], "#f0abfc"],
          "circle-opacity": ["get", "opacity"],
          "circle-stroke-color": "rgba(11, 17, 32, 0.85)",
          "circle-stroke-width": 1.5,
        },
      });
      map.addLayer({
        id: G25_LABEL_LAYER_ID,
        type: "symbol",
        source: G25_SOURCE_ID,
        filter: ["<=", ["get", "rank"], 6],
        layout: {
          "text-field": ["get", "name"],
          "text-size": 11,
          "text-font": ["Open Sans Semibold", "Arial Unicode MS Bold"],
          "text-offset": [0, 1.15],
          "text-anchor": "top",
          "text-allow-overlap": false,
          "text-optional": true,
        },
        paint: {
          "text-color": "#f8fafc",
          "text-halo-color": "#0b1120",
          "text-halo-width": 1.5,
        },
      });

      // --- Unified Hover Handler ---
      map.on("mousemove", (e: maplibregl.MapMouseEvent) => {
        // 1. G25 Proximity Point
        const g25Feats = map.queryRenderedFeatures(e.point, {
          layers: [G25_CIRCLE_LAYER_ID],
        });
        if (g25Feats.length > 0 && g25Feats[0].properties) {
          const p = g25Feats[0].properties;
          map.getCanvas().style.cursor = "pointer";
          setTooltip({
            x: e.point.x,
            y: e.point.y,
            category: `G25 Genetic Match #${String(p.rank)}`,
            title: String(p.name || ""),
            subtitle: `Distance: ${String(p.distance)} · ${String(p.era || "")}`,
            detail: String(p.region || ""),
          });
          return;
        }

        // 2. DNA Globetrekker Waypoints / Dispersal Arc
        const dnaFeats = map.queryRenderedFeatures(e.point, {
          layers: [DNA_ORIGIN_CIRCLE_LAYER_ID, DNA_ARC_LINE_LAYER_ID],
        });
        if (dnaFeats.length > 0 && dnaFeats[0].properties) {
          const p = dnaFeats[0].properties;
          map.getCanvas().style.cursor = "pointer";
          if (p.step != null && p.label) {
            setTooltip({
              x: e.point.x,
              y: e.point.y,
              category: `${String(p.type || "DNA")} · Stage ${String(p.step)} · ${String(p.clade_stage || p.id || "")}`,
              title: String(p.label),
              subtitle: String(p.date_label || p.age || ""),
              detail: `Lineage: ${String(p.id || "")}`,
            });
          } else {
            setTooltip({
              x: e.point.x,
              y: e.point.y,
              category: `${String(p.type || "DNA")} Haplogroup`,
              title: String(p.id || ""),
              subtitle: `${String(p.origin || "")} (${String(p.age || "")})`,
            });
          }
          return;
        }

        // 3. Language Node
        const langFeats = map.queryRenderedFeatures(e.point, {
          layers: [LANG_NODES_CIRCLE_LAYER_ID],
        });
        if (langFeats.length > 0 && langFeats[0].properties) {
          const p = langFeats[0].properties;
          map.getCanvas().style.cursor = "pointer";
          setTooltip({
            x: e.point.x,
            y: e.point.y,
            category: `Glottolog ${String(p.level || "language")}`,
            title: String(p.name || ""),
            subtitle: `Glottocode: ${String(p.id || "")}`,
          });
          return;
        }

        // 4. Migration Corridor
        const migFeats = map.queryRenderedFeatures(e.point, {
          layers: [MIGRATION_LINE_LAYER_ID, MIGRATION_GLOW_LAYER_ID],
        });
        if (migFeats.length > 0 && migFeats[0].properties) {
          const p = migFeats[0].properties;
          map.getCanvas().style.cursor = "pointer";
          setTooltip({
            x: e.point.x,
            y: e.point.y,
            category: "Migration Corridor",
            title: String(p.name || ""),
            subtitle: String(p.era || ""),
            detail: String(p.route || ""),
          });
          return;
        }

        // 5. Empire Polygon
        const empFeats = map.queryRenderedFeatures(e.point, {
          layers: [FILL_LAYER_ID],
        });
        if (empFeats.length > 0 && empFeats[0].properties) {
          const p = empFeats[0].properties;
          const displayName = String(p._displayName || "").trim();
          if (displayName) {
            map.getCanvas().style.cursor = "pointer";
            map.setFilter(HOVER_FILL_LAYER_ID, [
              "==",
              ["get", "_displayName"],
              displayName,
            ]);
            map.setFilter(HOVER_LINE_LAYER_ID, [
              "==",
              ["get", "_displayName"],
              displayName,
            ]);
            const partOf =
              p.PARTOF && String(p.PARTOF) !== displayName
                ? String(p.PARTOF)
                : null;
            const subjectOf =
              p.SUBJECTO &&
              String(p.SUBJECTO) !== displayName &&
              String(p.SUBJECTO) !== partOf
                ? String(p.SUBJECTO)
                : null;
            setTooltip({
              x: e.point.x,
              y: e.point.y,
              category: "Civilization / Polity",
              title: displayName,
              subtitle: partOf ? `Part of ${partOf}` : null,
              detail: subjectOf ? `Subject of ${subjectOf}` : null,
            });
            return;
          }
        }

        map.getCanvas().style.cursor = "";
        map.setFilter(HOVER_FILL_LAYER_ID, ["==", ["get", "_displayName"], ""]);
        map.setFilter(HOVER_LINE_LAYER_ID, ["==", ["get", "_displayName"], ""]);
        setTooltip(null);
      });

      map.getCanvas().addEventListener("mouseleave", () => {
        map.setFilter(HOVER_FILL_LAYER_ID, ["==", ["get", "_displayName"], ""]);
        map.setFilter(HOVER_LINE_LAYER_ID, ["==", ["get", "_displayName"], ""]);
        setTooltip(null);
      });

      setMapLoaded(true);
    });

    mapRef.current = map;

    const resizeObserver = new ResizeObserver(() => {
      map.resize();
    });
    if (containerRef.current) {
      resizeObserver.observe(containerRef.current);
    }

    return () => {
      resizeObserver.disconnect();
      markerRef.current?.remove();
      markerRef.current = null;
      map.remove();
      mapRef.current = null;
      setMapLoaded(false);
    };
  }, []);

  // Sync Empires
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapLoaded) return;
    (
      map.getSource(EMPIRE_SOURCE_ID) as maplibregl.GeoJSONSource | undefined
    )?.setData(styledEmpires);
  }, [styledEmpires, mapLoaded]);

  // Sync Migrations
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapLoaded) return;
    (
      map.getSource(MIGRATION_ARCS_SOURCE_ID) as
        | maplibregl.GeoJSONSource
        | undefined
    )?.setData(migrationArcsGeoJson);
    (
      map.getSource(MIGRATION_ARROWS_SOURCE_ID) as
        | maplibregl.GeoJSONSource
        | undefined
    )?.setData(migrationArrowsGeoJson);
  }, [migrationArcsGeoJson, migrationArrowsGeoJson, mapLoaded]);

  // Sync Languages
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapLoaded) return;
    (
      map.getSource(LANG_EDGES_SOURCE_ID) as
        | maplibregl.GeoJSONSource
        | undefined
    )?.setData(languageEdgesGeoJson);
    (
      map.getSource(LANG_NODES_SOURCE_ID) as
        | maplibregl.GeoJSONSource
        | undefined
    )?.setData(languageNodesGeoJson);

    if (
      languageTree?.target.latitude !== null &&
      languageTree?.target.latitude !== undefined &&
      languageTree?.target.longitude !== null &&
      languageTree?.target.longitude !== undefined
    ) {
      map.flyTo({
        center: [languageTree.target.longitude, languageTree.target.latitude],
        zoom: 4.4,
        duration: 1300,
        essential: true,
      });
    }
  }, [languageEdgesGeoJson, languageNodesGeoJson, languageTree, mapLoaded]);

  // Sync DNA Haplogroup Dispersal + Fit Bounds
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapLoaded) return;
    (
      map.getSource(DNA_ARC_SOURCE_ID) as maplibregl.GeoJSONSource | undefined
    )?.setData(dnaArcGeoJson);
    (
      map.getSource(DNA_ARROW_SOURCE_ID) as maplibregl.GeoJSONSource | undefined
    )?.setData(dnaArrowsGeoJson);
    (
      map.getSource(DNA_ORIGIN_SOURCE_ID) as
        | maplibregl.GeoJSONSource
        | undefined
    )?.setData(dnaOriginGeoJson);

    if (selectedHaplogroup && selectedHaplogroup.dispersal_waypoints.length > 0) {
      const pts = selectedHaplogroup.dispersal_waypoints;
      const bounds = new maplibregl.LngLatBounds(pts[0], pts[0]);
      for (const pt of pts) bounds.extend(pt);
      map.fitBounds(bounds, {
        padding: { top: 90, bottom: 150, left: 420, right: 120 },
        maxZoom: 4.6,
        duration: 1200,
      });
    }
  }, [dnaArcGeoJson, dnaArrowsGeoJson, dnaOriginGeoJson, selectedHaplogroup, mapLoaded]);

  // Sync G25 Heatmap / Pins visibility
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapLoaded) return;
    const isHeatmapActive =
      g25Matches.length > 0 &&
      hgFarmerComponents.length === 0 &&
      g25DisplayMode === "heatmap";
    if (map.getLayer(G25_HEATMAP_LAYER_ID)) {
      map.setLayoutProperty(
        G25_HEATMAP_LAYER_ID,
        "visibility",
        isHeatmapActive ? "visible" : "none"
      );
    }
    if (map.getLayer(G25_HALO_LAYER_ID)) {
      map.setLayoutProperty(
        G25_HALO_LAYER_ID,
        "visibility",
        isHeatmapActive ? "none" : "visible"
      );
    }
  }, [g25DisplayMode, g25Matches.length, hgFarmerComponents.length, mapLoaded]);

  // Sync G25 Proximity Circles or HG/Farmer Homelands + Fit Bounds (Top 15)
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapLoaded) return;
    (
      map.getSource(G25_SOURCE_ID) as maplibregl.GeoJSONSource | undefined
    )?.setData(g25GeoJson);

    if (hgFarmerComponents.length > 0) {
      const pts = hgFarmerComponents
        .filter(
          (c) =>
            typeof c.lat === "number" &&
            typeof c.lon === "number" &&
            (c.lat !== 0 || c.lon !== 0)
        )
        .map((c) => [c.lon as number, c.lat as number] as [number, number]);
      if (pts.length > 0) {
        const bounds = new maplibregl.LngLatBounds(pts[0], pts[0]);
        for (const pt of pts) bounds.extend(pt);
        map.fitBounds(bounds, {
          padding: { top: 80, bottom: 90, left: 80, right: 80 },
          maxZoom: 4.5,
          duration: 1100,
        });
      }
    } else if (g25Matches.length > 0) {
      const top = g25Matches.slice(0, 15);
      const first: [number, number] = [top[0].longitude, top[0].latitude];
      const bounds = new maplibregl.LngLatBounds(first, first);
      for (const m of top) bounds.extend([m.longitude, m.latitude]);
      map.fitBounds(bounds, {
        padding: { top: 85, bottom: 105, left: 85, right: 85 },
        maxZoom: 6,
        duration: 1100,
      });
    }
  }, [g25GeoJson, g25Matches, hgFarmerComponents, mapLoaded]);

  // Fit bounds when user clicks a specific Migration corridor
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapLoaded || !selectedMigration) return;
    const allPts = [
      ...selectedMigration.waypoints,
      ...(selectedMigration.secondary_waypoints || []),
    ];
    if (allPts.length === 0) return;
    const bounds = new maplibregl.LngLatBounds(allPts[0], allPts[0]);
    for (const pt of allPts) bounds.extend(pt);
    map.fitBounds(bounds, {
      padding: { top: 90, bottom: 150, left: 420, right: 120 },
      maxZoom: 4.8,
      duration: 1200,
    });
  }, [selectedMigration, mapLoaded]);

  // Surname focus pin
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapLoaded) return;
    if (markerRef.current) {
      markerRef.current.remove();
      markerRef.current = null;
    }
    if (!selectedSurname) return;

    const [lng, lat, zoom] =
      selectedSurname.custom_lng != null && selectedSurname.custom_lat != null
        ? [selectedSurname.custom_lng, selectedSurname.custom_lat, 5.0]
        : getCountryCoords(selectedSurname.country_code);
    map.flyTo({ center: [lng, lat], zoom, duration: 1400, essential: true });

    const el = document.createElement("div");
    el.className = "relative flex items-center justify-center";
    el.innerHTML = `
      <span class="surname-pin-ring absolute h-8 w-8 rounded-full border border-[#d8b56c] bg-[#d8b56c]/25"></span>
      <span class="relative h-3.5 w-3.5 rounded-full bg-[#e6c57a] border-2 border-[#0b0e14] shadow-[0_0_16px_rgba(216,181,108,0.9)]"></span>
    `;
    markerRef.current = new maplibregl.Marker({ element: el, anchor: "center" })
      .setLngLat([lng, lat])
      .addTo(map);
  }, [selectedSurname, mapLoaded]);

  return (
    <div className="relative h-full w-full">
      <div ref={containerRef} className="h-full w-full" />

      {/* Unified Hover Tooltip */}
      {tooltip && (
        <div
          className="pointer-events-none fixed z-30 max-w-xs rounded-lg border border-[#d8b56c]/35 bg-[#0c1018]/92 px-3.5 py-2.5 shadow-2xl backdrop-blur-md transition-opacity duration-75"
          style={{
            left: Math.min(tooltip.x + 16, window.innerWidth - 270),
            top: Math.max(tooltip.y - 14, 16),
          }}
        >
          <div className="text-[10px] font-mono uppercase tracking-[0.16em] text-[#d8b56c]/85">
            {tooltip.category}
          </div>
          <div className="mt-0.5 font-serif text-lg font-semibold leading-snug text-[#f5efe2]">
            {tooltip.title}
          </div>
          {tooltip.subtitle && (
            <div className="mt-0.5 text-xs text-[#c5c0b4]">
              {tooltip.subtitle}
            </div>
          )}
          {tooltip.detail && (
            <div className="text-[11px] text-[#9c9789]">{tooltip.detail}</div>
          )}
        </div>
      )}

      {/* Top-Center Active Focus Badges */}
      <div className="pointer-events-none fixed left-1/2 top-14 z-20 flex max-w-[92vw] -translate-x-1/2 flex-wrap justify-center gap-1.5 md:top-5 md:max-w-2xl md:gap-2">
        {selectedSurname && (
          <div className="pointer-events-auto flex items-center gap-2 rounded-full border border-[#d8b56c]/40 bg-[#0b0e15]/88 px-3 py-1 shadow-2xl backdrop-blur-xl md:gap-2.5 md:px-3.5 md:py-1.5">
            <span className="h-2 w-2 rounded-full bg-[#d8b56c]" />
            <span className="font-serif text-sm font-semibold text-[#f5efe2]">
              {selectedSurname.surname}
            </span>
            <span className="text-xs text-[#d8b56c]">
              {selectedSurname.country_name}
            </span>
            {selectedSurname.is_ai_inferred && (
              <span className="rounded-full border border-amber-400/40 bg-amber-500/15 px-1.5 py-0.5 font-mono text-[9px] uppercase text-amber-200">
                AI-Inferred
              </span>
            )}
            <button
              type="button"
              onClick={onClearSurname}
              aria-label="Clear focused surname"
              className="rounded-full px-1 text-xs text-[#9c9789] hover:text-white"
            >
              ✕
            </button>
          </div>
        )}

        {languageTree && (
          <div className="pointer-events-auto flex items-center gap-2.5 rounded-full border border-[#38bdf8]/40 bg-[#0b0e15]/88 px-3.5 py-1.5 shadow-2xl backdrop-blur-xl">
            <span className="h-2 w-2 rounded-full bg-[#38bdf8]" />
            <span className="font-serif text-sm font-semibold text-[#f5efe2]">
              {languageTree.target.name}
            </span>
            <span className="font-mono text-[10px] text-[#9c9789]">
              {languageTree.lineage_path[0]?.name}
            </span>
            <button
              type="button"
              onClick={onClearLanguage}
              aria-label="Clear language overlay"
              className="rounded-full px-1 text-xs text-[#9c9789] hover:text-white"
            >
              ✕
            </button>
          </div>
        )}

        {selectedHaplogroup && (
          <div className="pointer-events-auto flex items-center gap-2.5 rounded-full border border-[#e879f9]/50 bg-[#0b0e15]/88 px-3.5 py-1.5 shadow-2xl backdrop-blur-xl">
            <span className="h-2 w-2 rounded-full bg-[#e879f9] shadow-[0_0_10px_#e879f9]" />
            <span className="font-serif text-sm font-semibold text-[#f5efe2]">
              {selectedHaplogroup.id}
            </span>
            <span className="font-mono text-[10px] text-[#f5d0fe]">
              {selectedHaplogroup.type} · ~
              {selectedHaplogroup.estimated_age_ybp.toLocaleString()} YBP
            </span>
            <button
              type="button"
              onClick={onClearHaplogroup}
              aria-label="Clear haplogroup overlay"
              className="rounded-full px-1 text-xs text-[#9c9789] hover:text-white"
            >
              ✕
            </button>
          </div>
        )}

        {g25Matches.length > 0 && (
          <div className="pointer-events-auto flex items-center gap-2.5 rounded-full border border-[#e879f9]/45 bg-[#0b0e15]/88 px-3.5 py-1.5 shadow-2xl backdrop-blur-xl">
            <span className="h-2 w-2 rounded-full bg-[#f0abfc]" />
            <span className="text-xs text-[#f5efe2]">
              G25 Top: {g25Matches[0].name.replace(/_/g, " ")}
            </span>
            <span className="font-mono text-[10px] text-[#f5d0fe]">
              d={g25Matches[0].distance.toFixed(4)}
            </span>
            <button
              type="button"
              onClick={onClearG25}
              aria-label="Clear G25 proximity overlay"
              className="rounded-full px-1 text-xs text-[#9c9789] hover:text-white"
            >
              ✕
            </button>
          </div>
        )}

        {selectedMigration && (
          <div className="pointer-events-auto flex items-center gap-2.5 rounded-full border border-white/20 bg-[#0b0e15]/88 px-3.5 py-1.5 shadow-2xl backdrop-blur-xl">
            <span
              className="h-2 w-2 rounded-full"
              style={{ backgroundColor: selectedMigration.color }}
            />
            <span className="font-serif text-sm font-semibold text-[#f5efe2]">
              {selectedMigration.name}
            </span>
            <button
              type="button"
              onClick={onClearMigration}
              aria-label="Clear focused migration"
              className="rounded-full px-1 text-xs text-[#9c9789] hover:text-white"
            >
              ✕
            </button>
          </div>
        )}
      </div>

      {/* Top-Right Glassmorphic Heatmap | Pins Toggle (G25 Closest Populations) */}
      {g25Matches.length > 0 && hgFarmerComponents.length === 0 && (
        <div className="absolute right-14 top-3 z-20 flex items-center gap-0.5 rounded-full border border-white/15 bg-slate-950/75 p-0.5 shadow-xl backdrop-blur-md">
          <button
            type="button"
            onClick={() => setG25DisplayMode("heatmap")}
            className={`rounded-full px-3 py-1 font-mono text-[10px] uppercase tracking-wider transition ${
              g25DisplayMode === "heatmap"
                ? "bg-amber-500/25 font-semibold text-amber-100 ring-1 ring-amber-400/50"
                : "text-slate-300 hover:text-white"
            }`}
          >
            Heatmap
          </button>
          <button
            type="button"
            onClick={() => setG25DisplayMode("pins")}
            className={`rounded-full px-3 py-1 font-mono text-[10px] uppercase tracking-wider transition ${
              g25DisplayMode === "pins"
                ? "bg-teal-500/25 font-semibold text-teal-100 ring-1 ring-teal-400/50"
                : "text-slate-300 hover:text-white"
            }`}
          >
            Pins
          </button>
        </div>
      )}

      {/* Bottom-Left Translucent Dark-Glass Thermal Legend */}
      {g25Matches.length > 0 &&
        hgFarmerComponents.length === 0 &&
        g25DisplayMode === "heatmap" && (
          <div className="pointer-events-none absolute bottom-4 left-4 z-20 w-56 rounded-xl border border-white/10 bg-slate-950/75 px-3 py-2.5 shadow-2xl backdrop-blur-md">
            <div className="font-mono text-[9.5px] uppercase tracking-[0.16em] text-slate-200">
              Genetic Distance Heatmap
            </div>
            <div
              className="mt-1.5 h-2 w-full rounded-full"
              style={{
                background:
                  "linear-gradient(90deg, rgba(254,202,202,0.95) 0%, rgba(239,68,68,0.9) 25%, rgba(245,158,11,0.85) 50%, rgba(139,92,246,0.75) 75%, rgba(59,130,246,0.6) 100%)",
              }}
            />
            <div className="mt-1 flex items-center justify-between font-mono text-[8.5px] text-slate-400">
              <span>Closest (&lt;0.02)</span>
              <span>Moderate (0.05)</span>
              <span>Distant (0.12+)</span>
            </div>
          </div>
        )}
    </div>
  );
}
