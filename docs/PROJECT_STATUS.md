# PROJECT STATUS

## Current Phase: v1.0 complete

All seven roadmap phases are implemented and verified locally (2026-12-23).

| Phase | Status | Evidence |
|---|---|---|
| 1. Foundation & data layer | ✅ Done | Schema loads with FKs/CHECKs enforced; dev dataset (1.34M rows) passes 123/123 validator checks; loader verifies counts |
| 2. Backend API | ✅ Done | 52 endpoints; every endpoint smoke-tested against the dev DB; API integration tests assert KPI values equal Data Dictionary SQL |
| 3. Machine learning | ✅ Done | 3 models trained and compared with baselines on chronological splits; outputs in ML tables; `docs/ML_RESULTS.md` |
| 4. Analytics frontend | ✅ Done | Next.js `/app` with 11 sections, global date filter, CSV export, dark mode |
| 5. Cinematic public site | ✅ Done | `/` with 3D/2D hero, network map, live stats, Ask VOLTERRA |
| 6. Power BI + AI Analyst | ✅ Done (Power BI: source files) | Grounded analyst with evidence + executed query; DAX/M/theme/build guide — the `.pbix` itself must be built in Power BI Desktop |
| 7. Docker, CI, docs | ✅ Done | Compose (dev/prod), Dockerfiles, GitHub Actions, docs updated |

### Verification snapshot (dev profile)

- Operations: occupancy 51.2%, on-time 74.9%, booking cancellations 2.2%, margin 41.3%, energy 1.52 kWh/km.
- Tests: 97 passed (`pytest` with `TEST_DATABASE_URL`).
- ML (test split): demand MAE −21% vs persistence, 97% interval coverage; maintenance ROC-AUC 0.645 vs 0.589 baseline;
  anomaly F1 0.98 vs injected truth.

### Known Issues / limitations

- Synthetic data is cleaner than reality; ML numbers are an upper bound on real-world performance.
- Demand: LightGBM ties linear regression (planned >15% gain not reached); see ML.md implementation notes.
- Maintenance alerts at the 0.70 threshold have high precision (0.73) but low recall (0.16); the ranking is the useful signal.
- `.pbix` not committed (binary); `docker compose` stack written but not run in this environment (no Docker available here).

### Next Recommended Tasks

See [CURRENT_TASK.md](./CURRENT_TASK.md).

## Last Updated

2026-12-23
