# HealthMeal WebApp

HealthMeal Recommender is a small web application developed for my Data Analysis course. It demonstrates how a transparent content-based recommender can turn a short preference profile into a ranked list of meal suggestions.

The application asks about the user's general goal, diet, allergies, preferred meal type, preparation time, and optional nutrition limits. It first removes incompatible records and then ranks the remaining meals using cosine similarity and documented preference weights. Each result includes a compatibility score and a short explanation of the strongest matches.

This is an educational wellness prototype. It does not diagnose conditions, prescribe treatment, verify product safety, or replace advice from a physician or registered dietitian.

## Project status

The synthetic dataset, recommendation engine, FastAPI service, React interface, automated tests, local browser integration, and offline prototype evaluation are implemented. The backend currently passes 25 tests, the frontend passes 6 tests, and the frontend production build completes successfully. The research-paper drafting and final quality review remain separate project phases.

## Main features

- Preference form covering goal, diet, allergies, meal type, preparation time, protein, and calories
- Strict filtering for declared allergens, diet requirements, preparation time, and optional calorie limits
- Content-based ranking using scaled meal features, cosine similarity, and fixed documented weights
- Five ranked recommendation cards with nutrition summaries and plain-language explanations
- Like, Dislike, and Not relevant feedback stored in the browser and temporarily in backend memory
- Responsive home, form, results, and About views
- Explicit synthetic-data, privacy, allergy, and medical-safety limitations

## Technology

The frontend uses React, TypeScript, Vite, responsive CSS, Vitest, and React Testing Library. The backend uses Python, FastAPI, Pydantic, pandas, NumPy, scikit-learn, and pytest. Meals are stored in a local CSV file, so the project does not require authentication, a database, Docker, cloud deployment, or an external API.

## Repository layout

```text
healthmeal-recommender/
├── backend/
│   ├── app/
│   │   ├── data/meals.csv
│   │   ├── models/
│   │   ├── routes/
│   │   ├── services/
│   │   └── utils/
│   ├── tests/
│   └── requirements.txt
├── frontend/
│   ├── src/
│   ├── tests/
│   └── package.json
├── docs/
├── research-paper/
│   ├── figures/
│   ├── tables/
│   ├── evidence-log.md
│   └── source-matrix.md
└── README.md
```

## Running the backend

Python 3.9 or newer is required. From the project root:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
pytest -q
uvicorn app.main:app --reload
```

The API will be available at `http://127.0.0.1:8000`. FastAPI's interactive API documentation is available at `http://127.0.0.1:8000/docs`.

## Running the frontend

Node.js and pnpm are required. Open a second terminal and run:

```bash
cd frontend
pnpm install
pnpm test
pnpm run build
pnpm run dev --host 127.0.0.1
```

The interface will be available at `http://127.0.0.1:5173`. The backend must remain running on port 8000 for recommendations and feedback to work.

## API endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Confirms that the service is running |
| GET | `/meals` | Returns meals with optional meal-type and diet filters |
| POST | `/recommendations` | Validates a preference profile and returns ranked meals |
| POST | `/feedback` | Stores temporary anonymous feedback for an existing meal |
| GET | `/metadata` | Returns supported goals, diets, meal types, and allergy categories |

## Dataset

The catalogue contains 80 synthetic records generated deterministically from 20 base meals and four variants. Nutrition values and ingredient information are plausible demonstration values rather than verified food-composition measurements.
To rebuild the CSV from the generator:

```bash
cd backend
python -m app.utils.generate_dataset
```

## Testing

The backend suite covers dataset consistency, dietary and allergy filtering, preparation-time and calorie limits, ordering, determinism, explanation generation, malformed requests, missing meal identifiers, empty results, metadata, feedback, and safe server errors.

The frontend suite covers validation, successful rendering, loading, API errors, preference editing, and feedback storage. 

## Safety and privacy

The application does not request a name, account, contact detail, or medical record. Submitted preferences are sent to the local backend, while feedback is stored in browser local storage and in backend memory for the current process.

Allergen and ingredient fields are simplified and cannot account for incomplete labels, manufacturing processes, or cross-contamination. A recommendation only means that a synthetic record passed the selected filters and ranked relatively well against the submitted profile.

## Repository and research materials

The public project repository is available at [github.com/Boves556/healthmeal](https://github.com/Boves556/healthmeal). Research-paper materials, the source matrix, real interface figures, evidence records, and measured evaluation outputs are maintained under `research-paper/`.

## Backend container

The backend uses Python 3.12 on Debian Bookworm slim. The build installs binary wheels for the existing dependency pins. The runtime starts Uvicorn on port 8000 as an unprivileged user. The test target adds pytest, HTTPX, and the synthetic evaluation fixtures. For local backend testing outside Docker, install `backend/requirements-test.txt`, which also installs the runtime requirements.

Run these commands from the repository root with Docker Desktop running. The example publishes the backend only on loopback.

```bash
docker build --target runtime -t healthmeal-backend backend
docker run --name healthmeal-backend --publish 127.0.0.1:8000:8000 --detach healthmeal-backend
docker inspect --format '{{.State.Health.Status}}' healthmeal-backend
curl --fail http://127.0.0.1:8000/health
docker logs healthmeal-backend
docker stop healthmeal-backend
docker rm healthmeal-backend
```

```bash
docker build --target test -t healthmeal-backend-test backend
docker run --rm healthmeal-backend-test
```

The health check confirms the HTTP process is responding. To verify that the catalogue loads, send a recommendation request as well. If the published port is occupied, stop the existing local backend before starting the container. Feedback lives in process memory and is lost on restart. The frontend and TLS termination are outside this backend-only setup.

## Frontend container

The frontend builds on `node:24-bookworm-slim` with pnpm 11.13.0 and `pnpm install --frozen-lockfile`. The test target runs the React tests and TypeScript build checks. The production build copies the compiled assets into `nginxinc/nginx-unprivileged:stable-alpine`, which listens on port 8080.

```bash
docker build --target test -t healthmeal-frontend-test frontend
docker run --rm healthmeal-frontend-test
docker build --target runtime -t healthmeal-frontend frontend
```

For a temporary local integration run, build the backend image from the preceding section, then start it before Nginx. On the shared Docker network, Nginx refreshes the `backend` network alias through Docker's embedded DNS.

```bash
docker network create healthmeal-local
docker run -d --name healthmeal-local-backend --network healthmeal-local --network-alias backend healthmeal-backend
docker run -d --name healthmeal-local-frontend --network healthmeal-local -p 127.0.0.1:8080:8080 healthmeal-frontend
docker inspect --format '{{.State.Health.Status}}' healthmeal-local-frontend
curl --fail http://127.0.0.1:8080/healthz
curl --fail http://127.0.0.1:8080/api/health
docker stop healthmeal-local-frontend healthmeal-local-backend
docker rm healthmeal-local-frontend healthmeal-local-backend
docker network rm healthmeal-local
```

Open `http://127.0.0.1:8080` before shutting down the containers. The browser uses the same origin for the React app and API. Nginx removes the `/api` prefix before forwarding to `backend:8000`. The frontend health check covers Nginx itself. The separate API check exercises the proxy and backend. This setup serves HTTP on loopback.

Vite embeds `VITE_API_URL=/api` in the JavaScript during the image build. Setting the variable on a running Nginx container does not rewrite the bundle. Standalone development still uses the existing API default, and local frontend checks can be run from `frontend/` with Node 24, `pnpm install --frozen-lockfile`, `pnpm test`, and `pnpm run build`.

## Run both services with Docker Compose

Install Docker Engine with the Compose plugin, or start Docker Desktop. From the repository root, run:

```bash
docker compose config
docker compose up --build -d
docker compose ps
docker compose logs -f frontend backend
```

Open http://127.0.0.1:8080 once both services are healthy. If that port is in use, run `HEALTHMEAL_PORT=8081 docker compose up --build -d` and open port 8081.

Compose builds the runtime targets and puts both services on a dedicated bridge network. Only Nginx is published on the host. The browser sends same-origin requests under `/api/`, and Nginx strips that prefix before forwarding to `backend:8000`. The upstream uses Docker DNS at `127.0.0.11` with a five-second cache interval and a two-second upstream connection timeout. During backend downtime, API requests can return `502` or `504`. The frontend liveness endpoint `/healthz` checks Nginx, while `/api/health` exercises the proxy and backend. Compose waits for backend health before starting the frontend. The restart policy is `unless-stopped` so exited services can restart while deliberate stops remain respected.

```bash
curl --fail http://127.0.0.1:8080/healthz
curl --fail http://127.0.0.1:8080/api/health
docker compose restart backend
docker compose stop
docker compose down
```

Use `docker compose up --build -d` again to rebuild after changes. If the site loads but API calls fail, check `docker compose ps` and `docker compose logs frontend backend`. Allow a few seconds for Nginx to refresh DNS after backend replacement. Run the Docker test targets using the backend and frontend commands above. The setup uses local HTTP, and backend feedback is in memory.

### Optional PostgreSQL infrastructure

Copy `.env.example` to `.env` and set `POSTGRES_PASSWORD` to a unique strong password before running `docker compose --profile database up -d --wait db`. The database is on its own internal network and has no published port. The named volume preserves the PostgreSQL 17 data directory across container recreation. Keep the volume when stopping services. Changing the environment password after initialization does not rotate the stored database password.

Regular Compose startup still runs the CSV-backed application. See the [database design](DATABASE-DESIGN.md) for the schema, dependency versions, permissions and session lifecycle.

Set distinct values for `POSTGRES_PASSWORD`, `DB_MIGRATION_PASSWORD`, and `DB_APP_PASSWORD` in your ignored `.env`. Create an ignored `.env.migration` containing only `POSTGRES_DB`, `DB_HOST`, `DB_PORT`, `DB_MIGRATION_USER`, `DB_MIGRATION_PASSWORD`, and `DB_APP_USER` from that file. Run the following from the repository root using the default Compose project name `healthmeal-production-hardening`. Adjust the Docker network name if you use a different project name.

```bash
docker compose --profile database up -d --wait db
docker compose build backend
docker run --rm --network healthmeal-production-hardening_database --env-file .env healthmeal-backend:local python -m app.db_admin
docker run --rm --network healthmeal-production-hardening_database --env-file .env.migration healthmeal-backend:local alembic upgrade head
docker run --rm --network healthmeal-production-hardening_database --env-file .env.migration healthmeal-backend:local alembic current
```

Run role provisioning explicitly on new and previously initialized volumes. Existing volumes require the administrator password actually stored in PostgreSQL. Run Alembic once per deployment as a separate task. Revision `0001_meals_feedback` creates the empty tables and their grants. `alembic check` compares the ORM metadata against the migrated database. In a disposable database only, `alembic downgrade base` drops both application tables and their data while retaining the roles and schema.

After applying the migration, seed the PostgreSQL catalogue explicitly using the migration role:

```bash
docker run --rm --network healthmeal-production-hardening_database --env-file .env.migration healthmeal-backend:local python -m app.utils.seed_catalogue
```

An empty migrated database imports 80 meals. A repeat with identical records reports 0 inserted and 80 unchanged. The command validates all rows before opening a database connection. A conflicting ID aborts the import and lists the affected IDs. Review the existing rows and source data before retrying. If the command reports a database error, check the database health, migration revision, and migration credentials. A busy catalogue writer can cause a lock timeout. The seed remains on the named volume after container recreation.

The PostgreSQL seed test is opt-in. Run the backend test image on a disposable migrated database network with `HEALTHMEAL_SEED_DB_TEST=1`, migration environment settings, and a database name ending in `_test`. The test requires empty meals and feedback tables and writes synthetic test records.

### Optional PostgreSQL catalogue mode

After provisioning, migrating and seeding the database, set `DB_APP_USER` and `DB_APP_PASSWORD` in the ignored `.env`. Start the stack with:

```bash
docker compose --profile database -f compose.yaml -f compose.postgres.yaml up --build -d --wait
```

The override sets `CATALOGUE_SOURCE=postgres` and joins the backend to the private database network. The backend receives application credentials. Regular Compose and standalone startup default to `CATALOGUE_SOURCE=csv`. Unsupported values fail startup. In PostgreSQL mode, missing credentials, connection errors, a missing migration, or an invalid or empty catalogue prevent startup. Check `docker compose logs backend` for the diagnostic.

Each worker caches one startup snapshot. Restart the backend after an approved catalogue change using the same Compose files. An already running worker continues serving recommendations from its snapshot during database downtime. A new worker needs a reachable, seeded database.

### Feedback storage and recovery

CSV mode stores feedback in backend process memory. PostgreSQL mode commits each submission to the existing feedback table and returns HTTP 201 with `status: stored_in_database` and the count visible to that transaction. Concurrent requests can report the same count. PostgreSQL validates the meal reference at write time. Unknown meal IDs return 404, invalid payloads return 422, temporary database failures return a sanitized 503, and unexpected failures return 500.

Verify persistence in a disposable database by submitting feedback through `/api/feedback`, checking the row with the migration role, then restarting the backend or recreating the database container with the named volume retained. The opt-in backend test uses `HEALTHMEAL_FEEDBACK_DB_TEST=1` on an isolated seeded database whose name ends in `_test`. To verify recovery, stop only `db`, check that recommendations still work and feedback returns 503, then start `db` and submit again.

Feedback has no effect on ranking or model training. The endpoint accepts anonymous submissions, so duplicate requests, abuse and unbounded growth remain possible. A lost connection during commit can leave an ambiguous outcome. The backend performs no automatic write retries. Browser storage can retain a selection during an outage, with a warning that the service did not confirm it.

### Isolated database verification

Run these commands from the repository root in a fresh shell. Choose a new Compose project name for each migration round trip. The commands generate disposable test credentials and use a private database network.

```bash
project=healthmeal-db-check
export POSTGRES_DB=healthmeal_reliability_test
export HEALTHMEAL_TEST_DB_NAME="$POSTGRES_DB"
export POSTGRES_USER=healthmeal_admin DB_MIGRATION_USER=healthmeal_migrator DB_APP_USER=healthmeal_app
export POSTGRES_PASSWORD="$(openssl rand -hex 24)"
export DB_MIGRATION_PASSWORD="$(openssl rand -hex 24)"
export DB_APP_PASSWORD="$(openssl rand -hex 24)"
docker build --target test -t healthmeal-backend-test backend
docker run --rm healthmeal-backend-test
docker compose -p "$project" --profile database up -d --wait db
test_client() {
  docker run --rm --network "${project}_database" \
    -e POSTGRES_DB -e HEALTHMEAL_TEST_DB_NAME -e POSTGRES_USER \
    -e DB_MIGRATION_USER -e DB_APP_USER -e DB_MIGRATION_PASSWORD -e DB_APP_PASSWORD \
    healthmeal-backend-test "$@"
}
docker run --rm --network "${project}_database" \
  -e POSTGRES_DB -e POSTGRES_USER -e POSTGRES_PASSWORD -e DB_MIGRATION_USER \
  -e DB_APP_USER -e DB_MIGRATION_PASSWORD -e DB_APP_PASSWORD \
  healthmeal-backend-test python -m app.db_admin
test_client sh -c 'HEALTHMEAL_MIGRATION_DB_TEST=1 python -m pytest -q -p no:cacheprovider tests/test_database_migration.py'
test_client sh -c 'HEALTHMEAL_SEED_DB_TEST=1 python -m pytest -q -p no:cacheprovider'
test_client sh -c 'HEALTHMEAL_CATALOGUE_DB_TEST=1 HEALTHMEAL_FEEDBACK_DB_TEST=1 python -m pytest -q -p no:cacheprovider'
docker build --target test -t healthmeal-frontend-test frontend
docker run --rm healthmeal-frontend-test
```

The migration test starts in a schema with zero tables and leaves it migrated. The seed test requires empty meals and feedback tables. The last run uses the seeded catalogue and writes synthetic feedback. Each database test verifies the explicit test name, a `_test` suffix, and the connected database and role.

Run `python3 backend/tests/verify_live_catalogue.py http://127.0.0.1:8080/api` against the running CSV and PostgreSQL configurations and again after feedback. Compare the printed full-response hashes to check eligible counts, messages and empty-result parity. Adjust the URL for the selected frontend port.

The Phase 2.6 Compose check matched all 80 catalogue rows and all 49 recommendation results across ten frozen profiles. Browser feedback reached PostgreSQL when available. During a database outage, recommendations stayed visible, and the browser reported that the service could not confirm the feedback. The database and browser checks are described in [DATABASE-DESIGN.md](DATABASE-DESIGN.md).

Remove test containers and networks with `docker compose -p "$project" --profile database -f compose.yaml -f compose.postgres.yaml down`. That command retains volumes. Close the test shell when finished. Use a separate project and fresh test volume for another migration round trip.

### GitHub Codespaces

Use a Codespace with Docker Engine and the Compose plugin. After startup, run `curl --fail http://127.0.0.1:8080/api/health` from the Codespace terminal. In the Ports panel, forward the selected frontend port as **Private** and open the forwarded URL. If the terminal probe fails, check whether the Docker daemon publishes into the Codespace's network namespace. The browser uses same-origin `/api` requests, so forwarding the frontend port is sufficient. Actual Codespaces execution is pending. See [GitHub's port forwarding guide](https://docs.github.com/en/codespaces/developing-in-a-codespace/forwarding-ports-in-your-codespace).

### Container verification baseline

The committed container configuration was tested from a clean Git worktree on Docker Desktop. The runtime images built from scratch on Linux ARM64 after two combined builds failed during pip resolution. Sequential builds completed with the existing pins. On ARM64, both Docker test targets passed: 25 backend tests and six frontend tests, including a successful TypeScript check. The production Vite build succeeded.

The Python, Node.js, and Nginx base images publish ARM64 and AMD64 variants. Both runtime images built and ran under AMD64 emulation on the ARM64 host, and both test targets passed there as well. The proxied API matched all 49 saved results across ten profiles on both architectures. Native AMD64 execution remains pending.

The runtime images omit frontend build tooling and backend test dependencies. Application containers run without root privileges, host mounts, or a Docker socket. Nginx suppresses its version in HTTP responses. The service uses a synthetic catalogue and process-local feedback. Dependency vulnerability scanning and additional deployment security controls remain future work.
