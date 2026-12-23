# VOLTERRA — Frontend

Next.js 16 (App Router, TypeScript strict, Tailwind CSS v4) frontend for the VOLTERRA EV Mobility Intelligence Platform.

- **Layer A — cinematic website** at `/`: dark, recruiter-facing story in six sections (Fleet, Network, Passenger, Fleet Health, Prediction, Intelligence) with a lazy-loaded WebGL bus, an animated route network and a live "Ask VOLTERRA" box.
- **Layer B — analytics app** under `/app`: Overview, Operations, Routes (+ route detail), Fleet (+ bus detail), Depots, Customers, Finance, Energy, ML Intelligence, AI Analyst and Power BI.

Every number comes from the FastAPI backend (`src/backend`) through a server-side proxy; nothing is hard-coded.

## Run

```bash
cd src/frontend
cp .env.example .env.local      # adjust BACKEND_URL / API_TOKEN if needed
npm install
npm run dev                     # http://localhost:3000
```

The backend must be running (default `http://localhost:8000`). Production:

```bash
npm run build && npm run lint
# standalone server (what the Docker image runs)
cp -r .next/static .next/standalone/.next/static && cp -r public .next/standalone/public
PORT=3000 BACKEND_URL=http://localhost:8000 node .next/standalone/server.js
```

Docker:

```bash
docker build -t volterra-frontend src/frontend          # --build-arg NEXT_PUBLIC_POWERBI_URL=... optional
docker run -p 3000:3000 -e BACKEND_URL=http://host.docker.internal:8000 volterra-frontend
```

## Environment

| Variable | Where | Purpose |
|---|---|---|
| `BACKEND_URL` | server (runtime) | FastAPI base URL the proxy forwards to. Default `http://localhost:8000`. |
| `API_TOKEN` | server (runtime) | Optional bearer token added by the proxy; must equal the backend's `API_TOKEN_SECRET`. Never sent to the browser. |
| `NEXT_PUBLIC_POWERBI_URL` | build time | Optional Power BI embed URL for `/app/powerbi`. Falls back to the backend's `POWERBI_REPORT_URL` (`/v1/meta`), then to an explainer page. |

## Architecture

```
Browser ──/api/v1/*──▶ app/api/v1/[...path]/route.ts ──▶ ${BACKEND_URL}/v1/*  (+ Authorization: Bearer API_TOKEN)
        ──/api/health─▶ app/api/health/route.ts       ──▶ ${BACKEND_URL}/v1/health
```

The browser never talks to FastAPI directly. Path segments are validated before forwarding; GET and POST are supported.

```
app/
  page.tsx                  Layer A landing (server component composing client sections)
  app/layout.tsx            App shell (sidebar, top bar, theme, Ask drawer)
  app/**/page.tsx           Thin route files → components/views/*
  api/                      Proxy + health route handlers
components/
  landing/                  Hero, sections, BusScene (three/r3f), NetworkCanvas, telemetry particles
  app/                      AppShell, DateRangePicker, QuickFilters, AnalystConsole, AskDrawer, ThemeProvider
  views/                    One client view per app page
  charts/                   ChartCard (states + table view), TimeChart, BandChart, Heatmap, HBars, SegmentedBar
  ui/                       Card, KpiCard, DataTable (sort, paginate, CSV), Badge, Tabs, Select, Skeleton, States
lib/
  api.ts / useApi.ts        Typed fetch client + SWR hook (loading/error, keeps previous data while refetching)
  types.ts                  Response types for every endpoint used
  useFilters.ts / dates.ts  Global filters in the URL (?range=30d|90d|ytd|all|custom&start&end&depot&route)
  format.ts                 $, %, kWh, kWh/km, $/km, thousands separators
  network.ts                Depot projection + deterministic route arcs (shared by map and landing)
  theme.ts                  Validated chart palettes for light and dark
```

### Global filters

Date presets (Last 7/30/90 days, This year, All data, Custom) are computed **relative to `meta.data_end`** (the synthetic data ends 2026-12-31), not today's date. They live in the URL, so every view can be shared, and sidebar links carry them across pages. Depot/route quick filters appear on Operations, Routes and Finance.

## Design system

- **Landing:** `#050505` background, `#F8F8F8` type, electric green `#00FF88`, cyan `#00FFFF`, lime `#CCFF33`; Space Grotesk display and Inter text; glow, grain and telemetry particles.
- **App:** `#FAFAFA` light / `#0C0E10` dark (toggle persisted in `localStorage`, applied before paint). Tokens are CSS variables (`--surface`, `--ink`, `--muted`, `--accent`…) mapped into Tailwind (`bg-surface`, `text-ink`…).
- **Accent contrast:** neon green fails contrast on white, so the light-mode text accent is `#047A48` (≥ 4.5:1). Neon `#00FF88` is used only in dark mode or on black.
- **Charts** follow the dataviz method: categorical slots `#0B8F5A, #257DE0, #F47230, #6A4CE2` (light) / `#17B26A, #338CED, #E76624, #9887EF` (dark), validated for CVD separation on their surfaces. Single-hue green ramp for heatmaps. Status colors (good/warning/serious/critical) are reserved for state and always come with an icon and a label. There are no dual-axis charts: measures with different units get separate charts or a measure toggle. Every chart card has a table view.
- **Breakpoints:** ≥1440 full sidebar; 1024–1439 icon sidebar; <1024 drawer navigation, stacked cards.

## Accessibility

Visible focus rings, a skip link, keyboard-operable tabs (arrow keys), date picker, drawers (Escape closes them), sortable table headers with `aria-sort`, and table captions. Charts carry `role="img"` with an aria-label summary and have a table view. Icon buttons have labels. `prefers-reduced-motion` stops the particles, the network animation and the 3D motion.

## Performance

- The WebGL scene (`three`, `@react-three/fiber`) is loaded with `next/dynamic` (`ssr: false`) only when the hero is in view **and** WebGL is available; otherwise an SVG bus is shown. An error boundary also falls back to the SVG.
- The landing page does not load Recharts; its charts are hand-written SVG and canvas.
- Canvas animations pause when off-screen.
- SWR dedupes requests and keeps the previous data while new filters load. Slow endpoints show skeletons.

## Screenshots

`docs/screenshots/`: `landing.png`, `app-overview.png`, `app-routes.png`, `app-fleet.png`, `app-ml.png`, `app-analyst.png` (1440×900).
