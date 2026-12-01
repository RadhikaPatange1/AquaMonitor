# AquaMonitor — UI Redesign Stage 00: Workspace & Existing UI Audit

**Date:** 2026-11-27  
**Scope:** Pre-implementation read-only audit of `D:\AQUAMONITOR\frontend` before Stage 01 (Global Design System & Application Shell Redesign).

---

## 1. Existing Architecture
- **Stack:** 3-service Docker Compose stack (`frontend` Next.js 16.4.6 + React 19.3 + TypeScript + Tailwind CSS v4 on port `3003`, `backend` FastAPI + SQLAlchemy + Alembic on port `8001`, `db` PostgreSQL 16.4 on port `5433`, plus optional `pgadmin` on `127.0.0.1:5050`).
- **API Integration:** Same-origin `/api/*` catch-all proxy at `frontend/src/app/api/[...path]/route.ts` forwarding `GET`/`POST` (and binary PDF `arrayBuffer()`) to `BACKEND_INTERNAL_URL` (`http://backend:8000`).
- **Routing:** Single root page (`frontend/src/app/page.tsx`) rendering `<AquaMonitorShell appName={...} />`, which manages client-side view switching across 4 destinations via `ActiveView = "analytics" | "review" | "pipeline" | "health"`.

---

## 2. Current Application Shell Structure
`frontend/src/components/AquaMonitorShell.tsx` (150 lines):
- **Outer Wrapper:** `min-h-screen bg-[#f8fafc] text-slate-900`.
- **Header:** Sticky light frosted bar (`bg-white/90 backdrop-blur-md border-b border-slate-200/80`) inside `max-w-7xl`:
  - **Left (Brand):** Teal-to-slate gradient droplet badge with ping dot, `{appName}` (`h1`), `"Enterprise Intelligence"` pill, and descriptor `"Water Treatment Process Monitoring & Quality Analytics"`.
  - **Right (Facility + Nav):**
    - Facility badge (`hidden md:flex`): `Facility: WTP-01 • Sector 4 (45 MLD)` (hidden on screens `< 768px`).
    - Segmented `<nav>` pill bar (`bg-slate-100/90`) with 4 buttons: `Analytics Dashboard`, `Operator Review`, `Data Pipeline`, `System Health`.
- **Main Body:** `mx-auto max-w-7xl px-4 py-8 sm:px-6`:
  - `"analytics"` → `<AnalyticsDashboard />`
  - `"review"` → `<OperatorReviewWorkspace />`
  - `"pipeline"` → centered `<PipelineWorkspace />`
  - `"health"` → centered `<SystemHealthCard />`

---

## 3. Relevant Files Inspected
- `frontend/src/app/globals.css` (35 lines)
- `frontend/src/app/layout.tsx` (29 lines)
- `frontend/src/app/page.tsx` (6 lines)
- `frontend/src/components/AquaMonitorShell.tsx` (150 lines)
- `frontend/src/components/SystemHealthCard.tsx` (214 lines)
- `frontend/src/components/PipelineWorkspace.tsx` (680 lines)
- `frontend/src/components/analytics/AnalyticsDashboard.tsx` (716 lines)
- `frontend/src/components/analytics/KpiCard.tsx` (140 lines)
- `frontend/src/components/analytics/ChartCard.tsx` (81 lines)
- `frontend/src/components/review/OperatorReviewWorkspace.tsx` (894 lines)
- `frontend/package.json` (27 lines)
- `frontend/Dockerfile` (35 lines)
- `docker-compose.yml` (95 lines)
- `frontend/public/` (`file.svg`, `globe.svg`, `next.svg`, `vercel.svg`, `window.svg` — starter SVGs only; no industrial photography present)

---

## 4. Existing Shared Components
- `AquaMonitorShell.tsx`: Top-level shell, header, segmented navigation, and main container.
- `analytics/KpiCard.tsx`: Reused by both `AnalyticsDashboard` and `OperatorReviewWorkspace`.
- `analytics/ChartCard.tsx`, `TrendLineChart.tsx`, `TrendAreaChart.tsx`, `SimpleBarChart.tsx`, `DistributionPieChart.tsx`: Recharts wrappers used in `AnalyticsDashboard`.
- `SystemHealthCard.tsx`, `PipelineWorkspace.tsx`, `OperatorReviewWorkspace.tsx`: Destination workspaces.

---

## 5. Current Font & Styling Setup
- **Tailwind CSS:** `@tailwindcss/turbopack` v4.3.3 (`@import "tailwindcss";` + `@theme inline` in `globals.css`).
- **Fonts:** `layout.tsx` currently imports `Geist` and `Geist_Mono` from `next/font/google`, **but** `globals.css` overrides `body` `font-family` with system fonts (`-apple-system, BlinkMacSystemFont, "Segoe UI", ...`). `metadata` still says `"Create Next App"`.
- **Colors:** Hardcoded Tailwind `slate-*`, `teal-*`, `sky-*`, `emerald-*` utilities across components; `:root` only defines `--background: #f8fafc` and `--foreground: #0f172a`.
- **Photography Assets:** None exist in `frontend/public/` beyond Next.js starter SVGs.

---

## 6. Responsive Layout Observations
- **Facility Badge:** `hidden md:flex` hides `WTP-01 • Sector 4 (45 MLD)` completely on mobile/small tablets (`< 768px`).
- **Navigation Bar:** Uses `flex-wrap` inside `sm:flex-row`, which can wrap awkwardly between `640px` and `1024px` when brand, facility badge, and 4 multi-word buttons compete for horizontal space.
- **No horizontal overflow** on `<main>` (`max-w-7xl`), and tables use `overflow-x-auto`.

---

## 7. Reusable Components & Foundations for Stage 01
- `AquaMonitorShell.tsx` can be upgraded in-place to the Carbon/Graphite/Copper/Ivory topbar while keeping `ActiveView` state and all 4 destination mounts untouched.
- `KpiCard.tsx` is shared across Analytics and Operator Review and can adopt subtle token alignment without altering its props or page-level layouts.
- New lightweight shared primitives (e.g., `frontend/src/components/ui/LayoutPrimitives.tsx`) can provide reusable `PageHeader`, `SectionHeader`, `ContentSurface`, `StatusBadge`, and `IndustrialHeroBanner` (with optional configurable `imageSrc?: string` and dark graphite overlay) for later stages without touching Stage 02+ page content.

---

## 8. Potential Regression Risks
1. **Tailwind v4 `@theme inline` font/color mapping:** Replacing `Geist` with `IBM_Plex_Sans`, `IBM_Plex_Mono`, and `IBM_Plex_Serif` must map `--font-sans`, `--font-mono`, and `--font-serif` cleanly so existing `font-mono` classes (`Record ID`, timestamps, KPI values) render in `IBM Plex Mono`.
2. **Next.js `next/font/google` inside Docker build:** `Dockerfile` runs `npm run build` during image creation; Google Fonts fetch must succeed cleanly (as `Geist` currently does) or build fails.
3. **Preserving `ActiveView` & child props:** Changing `AquaMonitorShell` must not alter how `<AnalyticsDashboard />`, `<OperatorReviewWorkspace />`, `<PipelineWorkspace />`, or `<SystemHealthCard />` mount or fetch `/api/*`.
4. **Mobile facility visibility & nav wrapping:** Must keep all 4 navigation destinations and facility identity (`WTP-01 · Sector 4 · 45 MLD`) accessible on mobile without horizontal overflow.

---

## 9. Exact Stage 01 Files Expected to Change
1. `frontend/src/app/globals.css` — Cinematic Industrial Design System tokens (Carbon `#151719`, Graphite `#25282B`, Copper `#B87343`, Amber `#E4A45D`, Ivory `#F0EEE8`, Slate `#737A80`, semantic colors, typography, radii, shadows, focus/transition utilities).
2. `frontend/src/app/layout.tsx` — Load `IBM_Plex_Sans`, `IBM_Plex_Mono`, and `IBM_Plex_Serif` via `next/font/google`; update page `metadata` (`AquaMonitor — Water Treatment Process Monitoring`).
3. `frontend/src/components/ui/LayoutPrimitives.tsx` *(new)* — Reusable Stage 01 layout primitives (`PageHeader`, `SectionHeader`, `ContentSurface`, `FilterBarSurface`, `StatusIndicator`, `IndustrialHeroBanner` with configurable `imageSrc`).
4. `frontend/src/components/AquaMonitorShell.tsx` — Redesign horizontal topbar (Carbon/Graphite surface, Copper active indicator, left brand + `"Water Treatment Intelligence"`, middle 4-destination horizontal nav, right `WTP-01 · Sector 4 · 45 MLD` + live system status indicator, responsive mobile treatment, Warm Ivory `#F0EEE8` workspace).
