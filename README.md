# The Human Origins Engine

An interactive, museum-grade full-stack **historical, linguistic, migratory, and genetic intelligence atlas** built on open-source scientific and historical datasets.

The Human Origins Engine unifies five traditionally siloed domains—**historical civilization borders**, **global surname distributions**, **phylogenetic language trees**, **macro-regional human migration corridors**, and **population genetics (Y-DNA/mtDNA haplogroups + Eurogenes Global25 Euclidean distances)**—on a single dark-mode WebGL world canvas, synthesized by a strictly fact-grounded **AI Historian**.

---

## Core Modules

1. **Civilization Overlays & Historical Timeline**
   - Full-screen MapLibre GL JS world atlas over Carto Dark Matter tiles.
   - Interactive floating timeline scrubber snapping across historical snapshots (`500 BCE`, `100 CE`, `800 CE`, `1279 CE`, `1500 CE`, `1800 CE`) with deterministic polity styling, border highlighting, and hover tooltips.

2. **Surname Intelligence**
   - Accent- and case-insensitive search across **2,576** real national surname registry records spanning **75 countries**.
   - Displays localized + romanized scripts, national rankings, bearer counts, and smoothly flies the map to the selected country with a focus marker.

3. **Language Roots (Glottolog 5.4 + D3.js)**
   - Indexed across **27,275** real Glottolog 5.4 CLDF language/family records and **26,847** phylogenetic classification paths.
   - Renders an interactive, collapsible **D3.js SVG lineage tree** from the root language family down to the selected language, siblings, and dialects, while plotting geocoded lineage nodes and curved connecting arcs on MapLibre.

4. **Migration Maps (Timeline-Synced)**
   - Eight historically grounded macro-migration corridors (*Out of Africa*, *Indo-European Steppe*, *Austronesian Maritime*, *Bantu*, *Silk Road*, *Turkic & Steppe*, *Islamic Golden Age & Indian Ocean*, and *Mongol Empire Era*).
   - Smooth Catmull-Rom spline arcs with directional bearing arrowheads that dynamically highlight active waves for the selected timeline year, plus a **Show All** toggle.

5. **DNA Correlation & Grounded AI Historian**
   - **Haplogroup Dispersals:** 18 major Y-DNA and mtDNA lineages (`R1b`, `R1a`, `J2`, `J1`, `L1`, `H1`, `E1b1b`, `G2a`, `O2`, `Q1a`, `C2`, `N1`, `H`, `U5`, `M`, `L3`, `J`, `T`) with diagnostic SNPs, estimated ages (YBP), origin markers, dispersal arcs, and linked migration highlights.
   - **Real Eurogenes Global25 (G25) Engine:** Exact NumPy Euclidean distance calculator against **52 real scaled ancient and modern G25 population averages** (plus 3 one-click real presets), plotting proximity circles scaled by genetic closeness.
   - **Local Raw DNA Parser:** Privacy-first drag-and-drop parser for 23andMe / AncestryDNA `.txt`/`.csv` files (processed strictly locally—never sent to external servers).
   - **Grounded AI Historian (`google-genai`):** Synthesizes a 2–3 paragraph fact-cited **Origins Brief** strictly from the user's active retrieved records using Gemini (`gemini-3.5-flash-lite` with automatic fallback to `gemini-2.5-flash` and a deterministic `local_synthesis` safety net if no API key is set).

---

## Tech Stack & Architecture

- **Data Layer (`/data`)**
  - Historical GeoJSON snapshots (`/data/empires/`), global surname CSV (`/data/surnames/`), Glottolog 5.4 CLDF (`/data/languages/`), Eurogenes Global25 scaled spreadsheets (`/data/dna/` + `/data/g25_reference.json`), and curated references (`migrations.json`, `haplogroups.json`).
- **Backend (`/backend`)**
  - **Python 3**, **FastAPI**, **SQLAlchemy + SQLite (`origins.db`)**, **NumPy**, and the official **`google-genai`** SDK.
  - Flow: `/data` → `ingest.py` → `origins.db` + `dna_engine.py` + `historian.py` → REST JSON API (`/api/*`).
- **Frontend (`/frontend`)**
  - **Next.js (App Router, TypeScript)**, **Tailwind CSS**, **MapLibre GL JS**, **D3.js**, and **Lucide Icons**.
  - Flow: REST API → `AtlasMap.tsx` (WebGL layers) + `AtlasSidebar.tsx` (4-tab explorer) + `LanguageTree.tsx` (D3 SVG) + `OriginsBrief.tsx` + `TimelineSlider.tsx`.

---

## Open-Source Data Citations

All historical, linguistic, surname, and genetic reference data are sourced from open scientific and community datasets:

- **Historical Empire Borders:** [aourednik/historical-basemaps](https://github.com/aourednik/historical-basemaps) (GeoJSON world snapshots: `500 BCE` – `1800 CE`)
- **Global Surnames:** [sigpwned/popular-names-by-country-dataset](https://github.com/sigpwned/popular-names-by-country-dataset) (`common-surnames-by-country.csv`)
- **Language Phylogeny:** [Glottolog 5.4 CLDF](https://github.com/glottolog/glottolog-cldf) (`cldf/languages.csv` & `cldf/values.csv`)
- **Global25 (G25) Scaled Population Averages:** Eurogenes Global25 scaled modern & ancient spreadsheets via [Kerimcanak/VahaduoSpreadsheets](https://github.com/Kerimcanak/VahaduoSpreadsheets) and [michal3141/g25](https://github.com/michal3141/g25)
- **Basemap Tiles:** [CARTO Dark Matter](https://carto.com/basemaps/) (OpenStreetMap contributors)

---

## Local Setup

### 1. Clone & Download Datasets
```bash
git clone https://github.com/yolia21/humanoriginsengine.git
cd humanoriginsengine

# Download historical empires, surnames, and Glottolog 5.4 CLDF datasets
python data/download_data.py

# Rebuild real Global25 reference JSON (if modifying G25 spreadsheets)
python data/build_g25_reference.py
```

### 2. Backend (FastAPI + SQLite)
```bash
cd backend
python -m venv .venv

# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
python ingest.py

# Optional: configure Gemini API key for live AI Historian synthesis
cp .env.example .env
# Edit backend/.env and set GEMINI_API_KEY=...

uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

### 3. Frontend (Next.js)
```bash
cd frontend
npm install
npm run dev
```
Open **http://localhost:3000** in your browser.

---

## Deployment Guide (Vercel + Render / Railway)

### Backend on Render or Railway
1. Connect this GitHub repository and set the **Root Directory** to `backend` (or run from repo root with `PYTHONPATH=backend` so `/data` is accessible).
2. **Build Command:**
   ```bash
   pip install -r backend/requirements.txt && python data/download_data.py && python backend/ingest.py
   ```
3. **Start Command:**
   ```bash
   uvicorn main:app --app-dir backend --host 0.0.0.0 --port $PORT
   ```
4. **Environment Variables:**
   - `GEMINI_API_KEY`: Your Google Gemini API key (optional; falls back cleanly to `local_synthesis` if omitted)
   - `GEMINI_MODEL`: `gemini-3.5-flash-lite`
   - `CORS_ORIGINS`: `https://your-vercel-domain.vercel.app`

### Frontend on Vercel
1. Import the repository on [Vercel](https://vercel.com) and set **Root Directory** to `frontend`.
2. Add environment variable:
   - `NEXT_PUBLIC_API_URL`: `https://your-backend-service.onrender.com`
3. Deploy — Next.js App Router builds automatically with zero paid map tokens required.
