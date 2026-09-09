# PRODUCT REQUIREMENTS DOCUMENT — VOLTERRA

## Product Concept

**VOLTERRA** is an EV Mobility Intelligence Platform that simulates a modern electric-bus/mobility operator and provides intelligence across operations, routes, fleet, depots, customers, finance, energy, maintenance, and AI-powered analytics.

**Tagline**: Every Trip. Every Bus. One Intelligent View.

## Product Layers

### Layer A — Cinematic Public Website

A recruiter-facing experience that showcases the platform's capabilities through a narrative-driven landing page. Designed to feel like a premium mobility/AI technology company.

**Visual Language**:
- Near-black background
- Off-white typography
- Electric green/lime/cyan accents
- Subtle gradients, glow, depth, transparency
- Telemetry particles
- Cinematic transitions
- Large typography
- Strong negative space

**Narrative Sections**:
1. **THE FLEET** — Electric bus visualization with animated statistics
2. **THE NETWORK** — Dynamic map/network visualization
3. **THE PASSENGER** — Passenger intelligence
4. **THE FLEET HEALTH** — Fleet utilization and health metrics
5. **THE PREDICTION** — ML-driven predictions
6. **INTELLIGENCE** — AI-powered analytics with "Ask VOLTERRA"

### Layer B — Analytics Application

A serious analytics application with comprehensive navigation and interactive dashboards.

**Main Navigation**:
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

## Core Features

### 1. Operations Analytics
- Trip counts and trends
- Passenger volumes
- Occupancy rates
- Utilization metrics
- Delay analysis
- Cancellation rates
- Peak demand identification

### 2. Route Analytics
- Route-level demand and revenue
- Occupancy and profitability
- Revenue per km and cost per km
- Reliability metrics
- Route performance comparisons

### 3. Fleet Management
- Availability and utilization
- Kilometer tracking
- Energy efficiency (energy/km)
- Downtime analysis
- Maintenance frequency

### 4. Depot Analytics
- Depot-level performance
- Bus allocation
- Charging patterns
- Operational efficiency

### 5. Customer Intelligence
- New vs. repeat customers
- Trip frequency analysis
- Revenue per customer
- Customer retention
- Customer Lifetime Value (CLV)
- RFM segmentation

### 6. Finance Analytics
- Revenue analysis
- Operating costs
- Revenue per km and cost per km
- Contribution margins
- Profitability analysis

### 7. Energy Analytics
- Charging session analysis
- Energy consumption patterns
- Energy efficiency metrics
- Cost per km
- Anomaly detection

### 8. Machine Learning Intelligence

#### Demand Forecasting
- Predict passenger demand by route, date, and hour
- Compare candidate models (XGBoost, LightGBM, Random Forest)
- Document baseline, features, validation, metrics

#### Predictive Maintenance
- Predict probability of maintenance within a future window
- Features: bus age, kilometers, maintenance history, downtime, breakdown count, energy/km, charging cycles, utilization
- Output: Health Score, Maintenance Risk, Probability

#### Energy Anomaly Detection
- Identify abnormal energy behavior
- Approaches: Isolation Forest, statistical thresholds, rolling baselines

### 9. AI Analyst

**Ask VOLTERRA** — Natural-language analytics that:
- Interprets user questions
- Retrieves data using SQL/API
- Provides evidence-backed answers
- Never invents metrics
- Shows supporting evidence

### 10. Power BI Integration

Deep BI layer with:
- Executive Overview
- Operations report
- Routes report
- Fleet report
- Customers report
- Finance report

**Key DAX Measures**:
- Revenue
- Revenue YoY %
- Average Booking Value
- Repeat Customer %
- Fleet Utilization %
- Fleet Availability %
- Revenue / KM
- Energy / KM
- Route Profitability
- Customer Lifetime Value

## Data Scale

Target data volumes:
- **5M+ bookings**
- **1M+ trips**
- **Hundreds of buses**
- **Dozens of routes**
- **10-25 depots**
- **Millions of energy/operational records**

Synthetic data must contain realistic relationships:
- Seasonality
- Route-level differences
- Peak hours
- Weekday/weekend differences
- Repeat customers
- Demand variation
- Maintenance events
- Energy patterns
- Anomalies

## Non-Functional Requirements

### Performance
- Database indexes on all foreign keys and frequently queried columns
- API pagination on all list endpoints
- Frontend lazy loading and code splitting
- Efficient chart rendering
- 3D elements optimized with fallback behavior

### Security
- Environment variables for all secrets
- Input validation on all endpoints
- CORS configuration
- Safe query parameters
- Secure dependency handling

### Testing
- Schema validation tests
- Null and range checks
- Unit tests for backend logic
- API tests
- ML feature validation
- Frontend critical component tests

### Documentation
- All KPIs have documented definitions
- No ambiguous relationships in the data model
- Every fact table has a clearly documented grain
- ML models documented with assumptions, validation, and limitations
- Consistent metric definitions across all layers

## Out of Scope

- Confidential or proprietary GreenCell Mobility data
- Real-time data ingestion (initially)
- Mobile application (initially)
- Multi-tenant architecture (initially)

## Success Criteria

The final product should feel like a real mobility intelligence company built the product, with:
- Visually polished cinematic website
- Modern frontend + backend + database
- Serious SQL + Power BI + DAX
- Meaningful ML + AI analytics
- Testing + documentation + Git + deployment
- Clear GitHub repository and live demo