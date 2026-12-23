# CURRENT TASK

## v1.0 complete — polish and publish

**Status**: All seven phases implemented (see PROJECT_STATUS.md).

**Suggested next steps** (optional):
1. Build the `.pbix` in Power BI Desktop following `src/powerbi/README.md` and add screenshots to `docs/`.
2. Run `docker compose up --build` on a machine with Docker and record a short demo of `/` and `/app`.
3. Deploy: API image to Fly.io/Railway with a managed PostgreSQL, frontend to Vercel (`BACKEND_URL`, `API_TOKEN`).
4. Add Playwright end-to-end tests for the main flows in docs/TESTING.md §7.
5. Improve the demand model (holiday-proximity interactions, weather feed) — LightGBM currently ties linear regression.
