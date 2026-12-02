# HealthMeal Recommender

HealthMeal is a meal recommendation prototype built for the FWP-3 Data Analysis and Data Mining course. It ranks a catalogue of 80 synthetic meals against a user's goals and preferences. It is an educational project, not a nutrition or medical advice tool.

Users can set dietary and allergy exclusions, a preparation-time limit, and preferences for meal type, protein, and calories. The app returns up to five meals with nutrition summaries and a short explanation for each match. Users can mark a result Like, Dislike, or Not relevant. Feedback does not change the ranking.

## Architecture

React, TypeScript, and Vite provide the interface. In Docker Compose, Nginx serves the frontend and proxies same-origin requests under `/api` to FastAPI. The backend ranks meals with pandas, NumPy, and scikit-learn. PostgreSQL stores the catalogue and feedback; only Nginx publishes a host port, bound to loopback. Standalone development uses the same ranker with a CSV catalogue and in-memory feedback. See [PostgreSQL design and recovery](DATABASE-DESIGN.md) for initialization, roles, pooling, and backups.

## Getting started

Install Docker with Compose. At the repository root, copy the example and fill the three blank password fields in the ignored `.env`. Use a different strong password for the administrator, migration role, and application role. You can generate each with `openssl rand -hex 24`.

```bash
cp -n .env.example .env
```

Keep the default database and role names for a fresh local setup. Set `HEALTHMEAL_PORT` to use a different frontend port. Do not share the rendered output of `docker compose config` or commit real environment files.

### Docker Compose

```bash
docker compose config --quiet
docker compose build
docker compose up -d --wait --wait-timeout 120
```

Open http://127.0.0.1:8080. `/healthz` checks Nginx; `/api/health` checks that the API is responding, not whether feedback writes are available. If startup fails, check `docker compose ps -a` and `docker compose logs db db-provision db-prepare backend`.

If upgrading an existing database, back it up and keep the original Compose project name so the stack reuses the same volume. Follow the [upgrade and password rotation steps](DATABASE-DESIGN.md#upgrades-and-credentials). `docker compose down` retains the volume; do not use `down -v` if you need the data.

### Local development without PostgreSQL

Use Python 3.12 and run this from the repository root:

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-test.txt
CATALOGUE_SOURCE=csv python -m app.server --reload
```

In a second terminal at the repository root, use Node.js 24 and pnpm:

```bash
cd frontend
pnpm install --frozen-lockfile
pnpm run dev --host 127.0.0.1
```

The Vite UI runs on port 5173 and talks to the API on port 8000. No database or database credentials are needed. Backend feedback is lost when the process restarts; browser selections remain in local storage.

## API

For Compose, prefix each route below with `/api`. In standalone development, interactive API docs are available at http://127.0.0.1:8000/docs.

| Method | Route | Purpose |
|---|---|---|
| GET | `/health` | Check API liveness |
| GET | `/ready` | Check startup, catalogue availability, and PostgreSQL connectivity when used |
| GET | `/meals` | List meals, with optional meal type and diet filters |
| GET | `/metadata` | List supported goals, diets, meal types, and allergens |
| POST | `/recommendations` | Validate a preference profile and return ranked meals |
| POST | `/feedback` | Record a rating for a meal |

## Testing

From the repository root, build and run the test images:

```bash
docker build --target test -t healthmeal-backend-test backend
docker run --rm healthmeal-backend-test
docker build --target test -t healthmeal-frontend-test frontend
docker run --rm healthmeal-frontend-test
```

The backend defaults to tests that do not need PostgreSQL. The frontend image runs Vitest and the TypeScript check. For migrations, seeding, and persistence, use the [isolated database tests](#postgresql-integration-tests).

Run the quality checks from the repository root:

```bash
docker run --rm healthmeal-backend-test sh tests/run_coverage_matrix.sh csv
docker run --rm healthmeal-backend-test ruff check --no-cache app migrations tests
docker run --rm healthmeal-frontend-test pnpm run test:coverage
docker run --rm healthmeal-frontend-test pnpm exec tsc -b
docker compose build
```

The backend coverage script prints missing lines and branches and writes JUnit XML, coverage XML, and coverage JSON to `reports/backend-csv/`. The frontend command writes JUnit XML to `reports/junit.xml` and Cobertura XML, a JSON summary and HTML to `reports/frontend-coverage/`. Reports generated inside a disposable container are lost when it exits. To retain them, omit `--rm`, give the container a name with `--name`, then use `docker cp` before removing it. Reports are ignored by Git.

To check a running Compose stack against the frozen baseline, run `python3 backend/tests/verify_live_catalogue.py http://127.0.0.1:8080/api`. Adjust the port if needed. The script checks the ranked IDs, scores, and explanations and includes the empty-result response in its full-response hash. Compare hashes across runs to detect other response changes.

### PostgreSQL integration tests

Use a fresh Compose project and a database name ending in `_test`. The migration test starts with no tables, the seed test starts with empty migrated tables, and the final run uses the seeded catalogue. Run these commands from the repository root in a separate shell:

```bash
project=healthmeal-db-check
export POSTGRES_DB=healthmeal_reliability_test HEALTHMEAL_TEST_DB_NAME=healthmeal_reliability_test
export POSTGRES_USER=healthmeal_admin DB_MIGRATION_USER=healthmeal_migrator DB_APP_USER=healthmeal_app
export POSTGRES_PASSWORD="$(openssl rand -hex 24)"
export DB_MIGRATION_PASSWORD="$(openssl rand -hex 24)"
export DB_APP_PASSWORD="$(openssl rand -hex 24)"
docker compose -p "$project" build backend db
docker compose -p "$project" up -d --wait db
docker compose -p "$project" run --rm --no-deps db-provision

db_test() {
  docker run --rm --network "${project}_database" \
    -e POSTGRES_DB -e HEALTHMEAL_TEST_DB_NAME -e DB_MIGRATION_USER -e DB_APP_USER \
    -e DB_MIGRATION_PASSWORD -e DB_APP_PASSWORD "$@"
}
db_test -e HEALTHMEAL_MIGRATION_DB_TEST=1 healthmeal-backend-test python -m pytest -q -p no:cacheprovider tests/test_database_migration.py
db_test -e HEALTHMEAL_SEED_DB_TEST=1 healthmeal-backend-test
db_test -e HEALTHMEAL_CATALOGUE_DB_TEST=1 -e HEALTHMEAL_FEEDBACK_DB_TEST=1 healthmeal-backend-test
docker compose -p "$project" down
```

Use a new project name for each migration round trip. The teardown leaves the test volume intact.

For combined coverage, replace the three `db_test` commands above with `db_test healthmeal-backend-test sh tests/run_coverage_matrix.sh combined` on a fresh provisioned database. The script runs the CSV baseline, migration round trip, seed checks and PostgreSQL integration in that order, then combines their coverage data. It requires an explicitly named `_test` database; do not point it at a development or production database.

The measured CSV suite covered 67.59% of backend statements and 63.10% of branches. With PostgreSQL and migrations, those figures were 74.86% and 71.43%. The frontend covered 78.02% of statements, 67.12% of branches, 63.15% of functions and 78.65% of lines. Backend coverage includes operational modules even when they run outside the instrumented tests: for example, Compose starts the real provisioning and server commands, but their subprocess execution is not merged into the report. Frontend coverage comes from component tests, not a full browser run.

## CI and container publication

GitHub Actions checks pushes to `main` and `feature/production-hardening`, pull requests to `main`, and manual runs. The backend gate requires 74% statement and 70% branch coverage across CSV and PostgreSQL. The frontend gate requires 77% statements and 66% branches, plus TypeScript and a production build. The image job builds and tests the three runtime images on Linux AMD64 with a fresh Compose database and checks the frozen recommendation responses through Nginx.

Open the failing job in the Actions tab to see the command output. Test XML, coverage and security reports are available as short-lived artifacts. Gitleaks findings and scanner failures block the gate. Python advisories, high or critical npm advisories, and high or critical image findings also block it. Existing backend and PostgreSQL findings are not exempted; the reports distinguish Python and npm advisories from OS and container findings.

CI does not publish. The separate manual release workflow requires explicit approval, `HEALTHMEAL_PRIVATE_GHCR_ENABLED=true`, and three existing private packages linked to this repository. Before enabling it, configure required reviewers for the `ghcr-private-release` environment. GitHub requires the workflow on the default branch before it can be dispatched. The release reruns CI at the selected revision and publishes those same image artifacts under new version and commit-SHA tags, recording their digests. It refuses to overwrite an existing version or SHA tag. Use the recorded digest to pin an image. No workflow deploys the application; the stack remains restricted to isolated development and testing with synthetic data.

## Recommendation and evaluation

The [CSV catalogue](backend/app/data/meals.csv) contains four variants of each of 20 base meals. The ranker first excludes meals that conflict with selected allergies, diet, preparation time, or a supplied calorie limit. It then scores eligible meals using cosine similarity over categorical and min–max-scaled numeric features, plus fixed weights for goal, meal type, protein, calories, and preparation time. Meal ID breaks score ties. No model is trained on user feedback.

The offline evaluation used [10 predefined profiles](backend/evaluation/profiles.json) and returned 49 recommendations. All returned items passed the configured constraints, and all explanations met the evaluation's consistency checks. Of the returned items, 77.55% met the predefined relevance criteria; goal relevance was 97.96%, and the scenarios covered 45 of 80 catalogue records (56.25%). See the [per-result fixture](backend/tests/fixtures/evaluation-results.csv) and [full metrics](backend/tests/fixtures/evaluation-summary.json) for the frozen results. Timing figures were measured locally through FastAPI's TestClient, not over a deployed network. To rerun the analysis, use `CATALOGUE_SOURCE=csv python -m app.utils.run_evaluation` from `backend/`. It writes to the ignored `research-paper/tables/` directory, not the test fixtures.

## Limitations

The ingredient, allergen, and nutrition records are synthetic. Filters cannot account for incomplete labels or cross-contamination. The evaluation checks a small, fixed set of profiles; it does not demonstrate clinical safety, user satisfaction, or real-world performance.

The app does not require an account or request medical records. Feedback is unauthenticated, and PostgreSQL mode retains submissions without an automatic retention policy. Do not enter personal information in an optional API session identifier.

## Health checks and reliability

`/api/health` checks that the API responds. `/api/ready` checks startup and catalogue availability, then runs an authenticated `SELECT 1` in PostgreSQL mode with a three-second deadline. CSV mode does not contact PostgreSQL. Readiness does not prove that the write path has spare pool capacity or that a transaction will commit.

Docker uses API liveness, Nginx's `/healthz`, and PostgreSQL's `pg_isready`. Startup still waits for both initialization jobs. During a database outage the API stays live, readiness and feedback return `503`, and recommendations use the loaded catalogue. An unhealthy Docker status does not itself restart a container.

The application pool keeps five connections with no overflow, five-second checkout and connect timeouts, and a 15-second server-side limit per statement. TCP keepalives help detect silent failures; these settings are not one end-to-end request deadline. Nginx allows two seconds to connect and 60 seconds between upstream reads. On shutdown, Uvicorn allows 20 seconds for in-flight work; Compose gives the backend 30 seconds before forcing it to stop. The backend disposes the PostgreSQL pool on normal shutdown. An uncertain write is never retried automatically.

## Logging

The backend and database initialization jobs write one JSON record per line to stdout. Set `LOG_LEVEL` to `DEBUG`, `INFO` (default), `WARNING`, `ERROR`, or `CRITICAL`. View records with `docker compose logs backend db-provision db-prepare frontend`. Compose uses Docker's `json-file` driver with up to three 10 MB files per container. PostgreSQL keeps its native diagnostics and does not log statements during normal operation.

Every API response includes a server-generated `X-Request-ID`. Look up that ID in the backend log for the route template, status, and elapsed time. Successful API health checks are logged at `DEBUG`. Logs omit payloads, query strings, credentials, and raw exception text. Nginx only logs sanitized API proxy failures; these may have no request ID because the backend never responded. Nginx request-level error diagnostics are suppressed to prevent them from exposing the URL. This setup has no centralized retention or tracing.

## Security and feedback data

Compose publishes only Nginx on loopback. Nginx sets a same-origin content policy, blocks framing, and sends `Cache-Control: no-store` on API responses. API bodies over 16 KiB return `413`. Per peer IP, recommendation POSTs allow 4 requests/sec with 24 excess bursts, and feedback POSTs allow 2 requests/sec with 10 excess bursts. Excess requests return `429`. Shared IPs share a limit, and this is not protection against distributed abuse. Standalone development bypasses these proxy limits; keep it on loopback.

Compose disables Swagger, ReDoc, and OpenAPI routes. Standalone keeps them enabled unless `API_DOCS=0` is set. CORS allows only the two local Vite origins and does not allow credentials. App containers and initialization jobs drop Linux capabilities and disallow privilege escalation. The backend has a read-only root and a writable temporary mount; Nginx and PostgreSQL retain the write access they need.

PostgreSQL stores the synthetic catalogue and feedback rows: meal ID, rating, timestamp, generated ID, and an optional caller-supplied session identifier. Recommendation profiles, selected allergies, and goals are not stored in PostgreSQL. Feedback has no automatic expiry and is not necessarily anonymous. To remove feedback, an authorized database operator should review the targeted IDs and backup retention, then delete only the approved rows in a transaction. The API role cannot delete them.

On a fresh isolated stack, run `python3 backend/tests/verify_live_security.py http://127.0.0.1:8080` to check the proxy controls. For scans, run `pip-audit --local` against the backend runtime environment, `pnpm audit` from `frontend/`, `trivy image` against the three runtime images, and `gitleaks git --redact=100` against the feature history. This stack is HTTP-only; review TLS and HSTS before publishing it on a network.

The backend pins its Python 3.12 Trixie base by digest. The database image pins PostgreSQL 17 on Bookworm and applies selected Debian security updates without changing the data format or collation provider. A base digest freezes the starting image, not packages pulled from the signed Debian repositories. Review new upstream digests, rebuild with `docker compose build --pull --no-cache backend db`, rescan, and test the database update on a copy before replacing a live container. The ARM64 runtime scan found no critical records in the backend but still flagged PostgreSQL base packages and its bundled startup helper. Review those findings and their reachability before public exposure.
