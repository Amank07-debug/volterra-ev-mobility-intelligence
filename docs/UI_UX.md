# UI/UX SPECIFICATION — VOLTERRA

## Purpose

This document defines the visual design system and user experience for both the VOLTERRA product layers:

- **Layer A — Cinematic Public Website**: Recruiter-facing landing page with narrative-driven storytelling
- **Layer B — Analytics Application**: Production-quality internal tool for mobility intelligence

## Design Principles

1. **Purpose-driven**: Every visual element serves a functional or narrative purpose
2. **Performance**: All 3D/WebGL elements have graceful degradation fallbacks
3. **Accessibility**: WCAG 2.1 AA compliance across all interactive elements
4. **Responsive**: Seamless experience from desktop to mobile
5. **Consistency**: Single design system shared between layers where appropriate

## Visual Language

### Layer A — Cinematic Public Website

| Element | Specification |
|---------|---------------|
| Background | Near-black (`#050505` or `#000000`) |
| Typography | Off-white (`#F8F8F8`), primary font: Inter or Space Grotesk |
| Accents | Electric green (`#00FF88` or `#32FF7E`), cyan (`#00FFFF`), lime (`#CCFF33`) |
| Style | Subtle gradients, glow effects, depth, transparency |
| Effects | Telemetry particles, cinematic transitions, large typography |
| Spacing | Strong negative space |

### Layer B — Analytics Application

| Element | Specification |
|---------|---------------|
| Background | Light neutral (`#FAFAFA`) with dark mode toggle |
| Typography | Dark text (`#212121`), supporting text (`#666666`) |
| Accents | Same electric palette as Layer A for consistency |
| Style | Clean, card-based, data-dense |
| Interaction | Immediate feedback, keyboard navigation, ARIA labels |

## Navigation Structure

### Layer A — Cinematic Website

Single-page scroll narrative with sections:

1. **THE FLEET** — Electric bus visualization with animated statistics
2. **THE NETWORK** — Dynamic map/network visualization
3. **THE PASSENGER** — Passenger intelligence
4. **THE FLEET HEALTH** — Fleet utilization and health metrics
5. **THE PREDICTION** — ML-driven predictions
6. **INTELLIGENCE** — AI-powered analytics with "Ask VOLTERRA"

Navigation is anchor-link based with smooth scroll.

### Layer B — Analytics Application

Persistent sidebar navigation:

```
Overview
Operations
Routes
Fleet
Depots
Customers
Finance
Energy
ML Intelligence
AI Analyst
Power BI
```

- Sidebar collapses to icons on mobile
- Top bar shows page title, date range picker, and user menu
- Breadcrumb navigation on secondary pages

## User Experience Flows

### Overview Dashboard

- Default landing page for analytics application
- Shows high-level KPIs with trends over selected time period
- Date range picker with presets (Today, Last 7 days, Last 30 days, Custom)
- Export to PDF/CSV buttons
- Quick filters for route, depot, bus type

### Route Analysis Flow

1. User navigates to **Routes** from sidebar
2. Map visualization shows all routes with color-coded performance
3. User clicks a route to drill into:
   - Route detail page with demand trends
   - Revenue/km breakdown
   - Occupancy heatmap by hour
   - Delay analysis with table view
4. User can export route data or link to Power BI embedded report

### Fleet Health Flow

1. User navigates to **Fleet** from sidebar
2. Grid view of all buses with status, mileage, battery health, last maintenance
3. User clicks a bus to drill into:
   - Bus detail page with trip history
   - Energy consumption time series
   - Maintenance history timeline
   - AI Analyst quick question: "Why is bus EV-042's energy usage high?"
4. Color coding: green = healthy, yellow = attention, red = action required

### AI Analyst Interaction

- "Ask VOLTERRA" chat-style interface accessible from any page
- Natural language input with autocomplete suggestions
- Results display with:
  - Answer text
  - Supporting data evidence (table or metric)
  - Source table/column references
  - Confidence indicator
- Example prompts pre-populated:
  - "What was the total revenue last week?"
  - "Which route has the highest delay rate?"
  - "Show me buses with battery health below 80%"

### ML Intelligence Exploration

1. User navigates to **ML Intelligence** from sidebar
2. Three tabs:
   - **Demand Forecast** — Interactive chart showing forecast vs. actual, with confidence intervals
   - **Predictive Maintenance** — Bus health scores and risk table with filtering
   - **Energy Anomaly** — Timeline of detected anomalies with drill-in to readings
3. Each model page shows:
   - Model performance metrics (vs. baseline)
   - Key feature importances
   - Limitations and last retrained date

## Component Library

### Data Visualization Components

- **KPI Card**: Large metric with trend indicator, supporting text
- **Time Series Chart**: Line/bar with brush selection for date ranges
- **Heatmap**: Grid-based density visualization (occupancy by hour/day)
- **Bar Chart**: Horizontal or vertical, sortable
- **Pie/Donut**: For small category breakdowns (< 7 segments)
- **Map**: Interactive route/bus location with popups
- **Table**: Sortable, filterable, paginated with column pinning

### UI Components

- **Button**: Primary (electric accent), secondary (outline), disabled states
- **Input**: Text, number, date range pickers with validation
- **Select**: Dropdown with search for dimension lookups
- **Badge**: Status indicators (completed, cancelled, delayed, active, maintenance)
- **Modal**: For detailed views, confirmations
- **Toast**: Non-blocking success/error/info notifications

### 3D/WebGL Components (Layer A)

- **Bus Visualization**: Low-poly animated electric bus with floating stats
- **Network Map**: Animated route lines with particle flow representing passengers
- **Fleet Grid**: 3D grid of buses updating in real-time (simulated)

All 3D components degrade to 2D SVG equivalents on unsupported browsers.

## Responsive Breakpoints

| Device | Breakpoint | Behavior |
|--------|-----------|----------|
| Desktop | ≥ 1440px | Full layout, side-by-side panels |
| Laptop | 1024px–1439px | Collapsed sidebar, responsive grids |
| Tablet | 768px–1023px | Single column, stacked cards |
| Mobile | < 768px | Stack layout, drawer navigation, simplified interactions |

## Accessibility

- All interactive elements have visible focus states
- Keyboard navigation on all pages (Tab, Arrow keys, Enter)
- ARIA labels on all non-text elements
- Color contrast ratios meet WCAG 2.1 AA minimums
- Screen reader support for data table headers and chart descriptions

## Loading States

- Skeleton loaders for charts and tables during data fetch
- Progress indicators for exports and report generation
- Graceful empty states with helpful messaging

## Last Updated

2026-09-09
