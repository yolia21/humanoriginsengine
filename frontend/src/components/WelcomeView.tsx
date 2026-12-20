"use client";

import {
  Activity,
  ArrowRight,
  Cpu,
  Database,
  Dna,
  GitBranch,
  Globe2,
  Layers,
  Route,
  ShieldCheck,
  Upload,
  Users,
} from "lucide-react";

export type KladiaToolId =
  | "welcome"
  | "surnames"
  | "languages"
  | "migrations"
  | "dna-clades"
  | "k36"
  | "g25"
  | "dna-upload"
  | "world-map";

interface WelcomeViewProps {
  onOpenTool: (tool: KladiaToolId) => void;
}

const TOOL_CARDS: {
  id: KladiaToolId;
  title: string;
  badge: string;
  description: string;
  accent: string;
  icon: typeof Dna;
}[] = [
  {
    id: "dna-upload",
    title: "DNA Upload (Raw & Big Y)",
    badge: "100% Local",
    description:
      "Analyze 23andMe, AncestryDNA, MyHeritage, FTDNA CSV, and Big Y (.vcf / .vcf.gz) locally for FTDNA Macro-SNP Y-DNA & mtDNA calls.",
    accent: "from-emerald-400/20 to-teal-400/5 border-emerald-400/30 hover:border-emerald-300/60",
    icon: Upload,
  },
  {
    id: "dna-clades",
    title: "DNA Clades Explorer",
    badge: "15,281 Clades",
    description:
      "Search 9,846 Y-DNA clades (73,981 SNPs) and 5,435 mtDNA clades in FTDNA Macro-SNP format with multi-waypoint Globetrekker paths.",
    accent: "from-fuchsia-400/20 to-purple-400/5 border-fuchsia-400/30 hover:border-fuchsia-300/60",
    icon: Dna,
  },
  {
    id: "k36",
    title: "K36 & Simulated G25",
    badge: "100% Browser",
    description:
      "Run Eurogenes K36 ADMIXTURE (165k SNPs) entirely locally in a Web Worker and generate Simulated G25 coordinates in one click.",
    accent: "from-teal-400/20 to-emerald-400/5 border-teal-400/35 hover:border-teal-300/65",
    icon: Cpu,
  },
  {
    id: "g25",
    title: "G25 Autosomal Ancestry",
    badge: "1,872 Pops",
    description:
      "Compute Euclidean genetic distances across 1,003 modern & 869 ancient G25 populations plus Ancient Origins farmer/hunter-gatherer modeling.",
    accent: "from-cyan-400/20 to-sky-400/5 border-cyan-400/30 hover:border-cyan-300/60",
    icon: Activity,
  },
  {
    id: "surnames",
    title: "Surname Intelligence",
    badge: "164k Names",
    description:
      "Explore geographic origins, native scripts, and historical etymology across 164,684 global surnames with AI-assisted origin lookup.",
    accent: "from-amber-400/20 to-yellow-400/5 border-amber-400/30 hover:border-amber-300/60",
    icon: Users,
  },
  {
    id: "languages",
    title: "Language Phylogeny",
    badge: "27,275 Entries",
    description:
      "Trace ancestral language families, branches, and geographic homelands powered by Glottolog 5.4.",
    accent: "from-sky-400/20 to-indigo-400/5 border-sky-400/30 hover:border-sky-300/60",
    icon: GitBranch,
  },
  {
    id: "migrations",
    title: "Empires & Migrations",
    badge: "3000 BCE – 2000 CE",
    description:
      "Scrub historical empire boundaries across 5,000 years and inspect major prehistoric and historical human migration corridors.",
    accent: "from-orange-400/20 to-amber-400/5 border-orange-400/30 hover:border-orange-300/60",
    icon: Route,
  },
  {
    id: "world-map",
    title: "Unified World Map",
    badge: "Multi-Layer",
    description:
      "Combine any selection of Empires, Surnames, Languages, Migrations, DNA Clades, and G25 Populations together on one customizable atlas.",
    accent: "from-teal-400/20 to-amber-400/10 border-teal-400/35 hover:border-teal-300/65",
    icon: Layers,
  },
];

const DATASETS = [
  {
    label: "Y-DNA & mtDNA Trees",
    detail: "9,846 Y-DNA clades (73,981 GRCh37/GRCh38 SNPs) & 5,435 PhyloTree 17 mtDNA clades in FTDNA Macro-SNP format.",
  },
  {
    label: "Eurogenes G25 & Ancient Origins",
    detail: "1,003 modern & 869 ancient scaled G25 reference populations with NNLS Neolithic farmer & hunter-gatherer modeling.",
  },
  {
    label: "Global Surnames & Scripts",
    detail: "164,684 indexed global & census surnames enriched with native scripts, regional origins, and AI etymology.",
  },
  {
    label: "Glottolog 5.4 & Historical Basemaps",
    detail: "27,275 linguistic lineages paired with historical civilization boundaries from 3000 BCE through 2000 CE.",
  },
];

export default function WelcomeView({ onOpenTool }: WelcomeViewProps) {
  return (
    <div className="atlas-scroll flex-1 overflow-y-auto bg-[radial-gradient(ellipse_at_top,_rgba(45,212,191,0.10)_0%,_rgba(12,18,32,1)_48%,_rgba(7,9,13,1)_100%)] px-5 py-8 md:px-10 md:py-12">
      <div className="mx-auto max-w-6xl space-y-10">
        {/* Hero Header */}
        <section className="flex flex-col items-center text-center">
          <div className="relative overflow-hidden rounded-2xl border border-teal-400/25 bg-[#0c1220] p-2 shadow-[0_20px_60px_rgba(0,0,0,0.65)]">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src="/kladia-logo.jpg"
              alt="Kladia — Deep Origins & Lineage"
              className="h-36 w-36 rounded-xl object-cover md:h-44 md:w-44"
            />
          </div>

          <div className="mt-5 inline-flex items-center gap-2 rounded-full border border-teal-400/30 bg-teal-500/10 px-3.5 py-1 font-mono text-[10.5px] uppercase tracking-[0.2em] text-teal-200">
            <Globe2 className="h-3.5 w-3.5" />
            <span>Deep Origins &amp; Lineage Atlas</span>
          </div>

          <h1 className="mt-3 font-serif text-3xl font-semibold tracking-wide text-[#f7f2e7] md:text-5xl">
            Welcome to Kladia
          </h1>

          <p className="mt-3 max-w-2xl text-sm leading-relaxed text-[#b8c0cc] md:text-base">
            Explore human ancestry through isolated, focused analytical tools—combining
            FTDNA-standardized Y-DNA &amp; mtDNA phylogenetics, Eurogenes G25 autosomal
            coordinates, global surnames, linguistic phylogenies, and 5,000 years of
            historical geography.
          </p>

          <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
            <button
              type="button"
              onClick={() => onOpenTool("dna-upload")}
              className="inline-flex items-center gap-2 rounded-xl border border-teal-400/50 bg-teal-500/20 px-5 py-2.5 text-sm font-medium text-teal-100 shadow-lg transition hover:bg-teal-500/30"
            >
              <Upload className="h-4 w-4" />
              <span>Analyze Raw DNA / Big Y</span>
            </button>
            <button
              type="button"
              onClick={() => onOpenTool("dna-clades")}
              className="inline-flex items-center gap-2 rounded-xl border border-white/15 bg-white/[0.05] px-5 py-2.5 text-sm font-medium text-[#f5efe2] transition hover:border-[#d8b56c]/60 hover:bg-white/[0.10]"
            >
              <Dna className="h-4 w-4 text-[#d8b56c]" />
              <span>Explore Clades</span>
            </button>
            <button
              type="button"
              onClick={() => onOpenTool("world-map")}
              className="inline-flex items-center gap-2 rounded-xl border border-[#d8b56c]/40 bg-[#d8b56c]/12 px-5 py-2.5 text-sm font-medium text-[#f5e1b3] transition hover:bg-[#d8b56c]/22"
            >
              <Layers className="h-4 w-4" />
              <span>Open Unified World Map</span>
            </button>
          </div>
        </section>

        {/* Quick-Launch Tool Grid */}
        <section>
          <div className="mb-4 flex items-center justify-between">
            <h2 className="font-mono text-xs uppercase tracking-[0.2em] text-[#94a3b8]">
              Launch a Workspace Tool
            </h2>
            <span className="hidden text-xs text-[#7c8798] sm:inline">
              Each tool opens with its own dedicated, isolated side map
            </span>
          </div>

          <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-3">
            {TOOL_CARDS.map((card) => {
              const Icon = card.icon;
              return (
                <button
                  key={card.id}
                  type="button"
                  onClick={() => onOpenTool(card.id)}
                  className={`group flex flex-col justify-between rounded-2xl border bg-gradient-to-br p-4 text-left transition duration-200 hover:-translate-y-0.5 hover:shadow-[0_14px_34px_rgba(0,0,0,0.45)] ${card.accent}`}
                >
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex h-9 w-9 items-center justify-center rounded-xl border border-white/10 bg-black/35 text-[#f5efe2]">
                        <Icon className="h-4.5 w-4.5" />
                      </div>
                      <span className="rounded-full border border-white/12 bg-black/35 px-2.5 py-0.5 font-mono text-[10px] text-[#d4dce7]">
                        {card.badge}
                      </span>
                    </div>
                    <h3 className="mt-3.5 font-serif text-xl font-semibold text-[#f7f2e7]">
                      {card.title}
                    </h3>
                    <p className="mt-1.5 text-xs leading-relaxed text-[#b8c0cc]">
                      {card.description}
                    </p>
                  </div>

                  <div className="mt-4 inline-flex items-center gap-1.5 font-mono text-[10.5px] uppercase tracking-wider text-teal-200/90 group-hover:text-teal-100">
                    <span>Open Tool</span>
                    <ArrowRight className="h-3.5 w-3.5 transition-transform group-hover:translate-x-1" />
                  </div>
                </button>
              );
            })}
          </div>
        </section>

        {/* Scientific Datasets & Privacy Strip */}
        <section className="rounded-2xl border border-white/10 bg-[#0b101b]/85 p-5 md:p-6">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/10 pb-3.5">
            <div className="flex items-center gap-2">
              <Database className="h-4 w-4 text-teal-300" />
              <h2 className="font-mono text-xs uppercase tracking-[0.18em] text-[#e2e8f0]">
                Scientific Datasets Powering Kladia
              </h2>
            </div>
            <div className="inline-flex items-center gap-1.5 rounded-full border border-emerald-400/30 bg-emerald-500/10 px-3 py-0.5 font-mono text-[10px] text-emerald-200">
              <ShieldCheck className="h-3.5 w-3.5" />
              <span>Raw DNA &amp; Big Y VCFs processed locally—never stored</span>
            </div>
          </div>

          <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2">
            {DATASETS.map((ds) => (
              <div
                key={ds.label}
                className="rounded-xl border border-white/[0.07] bg-white/[0.02] p-3.5"
              >
                <div className="font-serif text-base font-semibold text-[#f5e1b3]">
                  {ds.label}
                </div>
                <p className="mt-1 text-xs leading-relaxed text-[#9aa4b5]">
                  {ds.detail}
                </p>
              </div>
            ))}
          </div>
        </section>

        {/* Minimal Footer */}
        <footer className="flex flex-col items-center justify-between gap-2 border-t border-white/10 pt-6 pb-2 text-center text-xs text-[#8a94a6] sm:flex-row sm:text-left">
          <span>&copy; 2026 Kladia. All rights reserved.</span>
          <span>
            Issues, bug reports, or feature requests? Contact{" "}
            <a
              href="mailto:yusufgenealogy@gmail.com"
              className="text-teal-300 underline decoration-teal-400/40 underline-offset-2 transition hover:text-teal-200 hover:decoration-teal-300"
            >
              yusufgenealogy@gmail.com
            </a>
          </span>
        </footer>
      </div>
    </div>
  );
}
