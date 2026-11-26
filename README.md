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

The frontend uses React, TypeScript, Vite, Vitest, and React Testing Library. The FastAPI backend uses pandas, NumPy, and scikit-learn to rank meals. The default Docker stack uses PostgreSQL for the catalogue and feedback; the standalone development workflow uses the original CSV and in-memory feedback. Neither mode requires accounts, cloud deployment, or an external API.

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

## Standalone CSV development

Use Python 3.12, as in the Docker image. Run these commands from the repository root. No PostgreSQL credentials are needed:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-test.txt
pytest -q
CATALOGUE_SOURCE=csv uvicorn app.main:app --reload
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
| POST | `/feedback` | Stores anonymous feedback for an existing meal, persistently in PostgreSQL mode |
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

For a temporary CSV-mode container run without PostgreSQL credentials, build the backend image from the preceding section, then start it before Nginx. On the shared Docker network, Nginx refreshes the `backend` network alias through Docker's embedded DNS.

```bash
docker network create healthmeal-local
docker run -d --name healthmeal-local-backend --network healthmeal-local --network-alias backend -e CATALOGUE_SOURCE=csv healthmeal-backend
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

## Default PostgreSQL stack

Install Docker Engine with Compose or start Docker Desktop. From the repository root, copy the template on first setup only, then fill the three password fields in the ignored `.env`. Generate three distinct values (for example, run `openssl rand -hex 24` once per password and save the outputs privately). Keep the existing database name, administrator and project name if upgrading an existing volume; use the administrator password actually stored there.

```bash
cp -n .env.example .env
docker compose config --quiet
docker compose build
docker compose up -d --wait --wait-timeout 120
docker compose ps -a
docker compose logs db-provision db-prepare
```

Open http://127.0.0.1:8080. Set `HEALTHMEAL_PORT=8081` in the shell or `.env` to change the loopback port. Only Nginx publishes a port. It serves the frontend and proxies same-origin `/api/` requests to the non-root FastAPI container. PostgreSQL has no host port and shares an internal network only with the API and initialization jobs. `/healthz` checks Nginx and `/api/health` checks the API path. The latter is a liveness check, not a database write-readiness check.

Once PostgreSQL is healthy, `db-provision` authenticates as the administrator and provisions the two restricted logins. Then `db-prepare` uses only migration credentials to run `alembic upgrade head` followed by the transactional seed. The API starts only after successful preparation and reads its snapshot using only the app login. Nginx starts after the API is healthy. The two jobs exit without restart loops. Use `docker compose ps -a` and `docker compose logs db db-provision db-prepare backend` to investigate failures. Do not share rendered Compose output or container inspection dumps: they can contain credentials.

On revision `0001_meals_feedback`, a fresh seed inserts 80 meals. Repeating preparation on an unchanged catalogue inserts zero and leaves all 80 unchanged. A conflicting ID aborts without overwriting existing records. An already-running API can serve recommendations during a database outage, but a new API will not start without a valid PostgreSQL snapshot. There is no CSV fallback.

### Existing volumes and upgrades

Run the new commands with the same Compose project name. If needed, set it with `docker compose -p EXISTING_PROJECT` consistently. PostgreSQL still mounts the project-scoped `postgres_data` at the same path. Back up before upgrading. Schedule downtime, stop the old frontend and backend, and remove only the stopped app and initialization containers before running the build and startup commands above. This forces the gates to rerun rather than relying on Compose's reuse of completed job containers:

```bash
docker compose stop frontend backend
docker compose rm -f frontend backend db-provision db-prepare
docker compose build
docker compose up -d --wait --wait-timeout 120
```

Use the same sequence after correcting initialization errors or for future migrations. A plain backend restart does not rerun preparation; neither does it refresh credentials held by the container. Run only one initialization workflow per database at a time. The previous database profile and PostgreSQL overlay are no longer needed. `docker compose down` retains the named volume; never use `down -v` on a database you need.

To rotate the migration or application passwords, stop the application, update the corresponding values in `.env`, and run the upgrade sequence. Provisioning changes those stored role passwords; Compose recreates the API with the new application password. For the administrator, change the stored password first using `\\password` in an authorized interactive `psql` session, then update `.env` and rerun startup. Merely changing `POSTGRES_PASSWORD` in `.env` does not update an initialized PostgreSQL volume. Do not change role names on an existing volume without a separate ownership and grants migration.

### Feedback storage and recovery

CSV mode stores feedback in backend process memory. PostgreSQL mode commits each submission to the existing feedback table and returns HTTP 201 with `status: stored_in_database` and the count visible to that transaction. Concurrent requests can report the same count. PostgreSQL validates the meal reference at write time. Unknown meal IDs return 404, invalid payloads return 422, temporary database failures return a sanitized 503, and unexpected failures return 500.

Verify persistence in a disposable database by submitting feedback through `/api/feedback`, checking the row with the migration role, then restarting the backend or recreating the database container with the named volume retained. The opt-in backend test uses `HEALTHMEAL_FEEDBACK_DB_TEST=1` on an isolated seeded database whose name ends in `_test`. To verify recovery, stop only `db`, check that recommendations still work and feedback returns 503, then start `db` and submit again.

Feedback has no effect on ranking or model training. The endpoint accepts anonymous submissions, so duplicate requests, abuse and unbounded growth remain possible. A lost connection during commit can leave an ambiguous outcome. The backend performs no automatic write retries. Browser storage can retain a selection during an outage, with a warning that the service did not confirm it.

### Backup and restore

A named volume keeps data across container replacement. It does not protect against volume deletion, host failure, or accidental writes. Use a logical custom-format archive (`pg_dump -Fc`) to back up the `healthmeal` schema, including the Alembic revision, catalogue, feedback, and object grants. The database administrator can read all three tables and restore their owners and grants. The runtime role cannot make a full backup. The following example uses local PostgreSQL authentication inside the database container and does not put passwords in arguments.

From the repository root, use a protected storage path outside Git. Replace the example archive name with a new name for each backup:

```bash
mkdir -p backups
umask 077
set -o noclobber
docker compose exec -T db sh -ec 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc -n healthmeal' > backups/healthmeal-YYYYMMDD.dump
```

Treat the archive as sensitive: it contains feedback and any submitted session identifiers. Restrict access, protect it at rest and in transit, and delete an incomplete archive if a dump fails. The archive does not contain role passwords or cluster-wide roles. On a replacement cluster, provision the original role names and new distinct passwords in its designated application database before restoring to an additional empty database. The archive restores schema ownership and table grants; the separate database's connection and public-schema grants must also be set by role provisioning after restore.

Restore only into a new empty database, never over the normal database without a separately approved recovery plan. Do not use `--clean`, `--create`, or the existing application database name in this exercise. Run the following in the isolated Compose project. `createdb` must succeed; the sequence deliberately stops if the target already exists:

```bash
docker compose exec -T db sh -ec 'createdb -U "$POSTGRES_USER" healthmeal_restore_test' &&
  docker compose exec -T db sh -ec 'pg_restore -U "$POSTGRES_USER" -d healthmeal_restore_test --single-transaction --exit-on-error' < backups/healthmeal-YYYYMMDD.dump
```

Compare ordered catalogue and feedback data and the Alembic revision with the source, then verify grants and start the API against the restored target in the isolated project. Point the app and preparation jobs to the restored database by setting `POSTGRES_DB` for that project and following the upgrade sequence. Keep the original database and archive until the restored instance is verified.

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
docker compose -p "$project" up -d --wait db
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

Remove test containers and networks with `docker compose -p "$project" down`. That command retains volumes. Close the test shell when finished. Use a separate project and fresh test volume for another migration round trip.

### GitHub Codespaces

Use a Codespace with Docker Engine and the Compose plugin. After startup, run `curl --fail http://127.0.0.1:8080/api/health` from the Codespace terminal. In the Ports panel, forward the selected frontend port as **Private** and open the forwarded URL. If the terminal probe fails, check whether the Docker daemon publishes into the Codespace's network namespace. The browser uses same-origin `/api` requests, so forwarding the frontend port is sufficient. Actual Codespaces execution is pending. See [GitHub's port forwarding guide](https://docs.github.com/en/codespaces/developing-in-a-codespace/forwarding-ports-in-your-codespace).

### PostgreSQL default verification

The Phase 2.7 stack was verified on Linux ARM64 containers on Docker Desktop, including from a clean Git source snapshot with the reviewed Phase 2.7 changes applied. Fresh startup seeded 80 meals. A volume created with the prior configuration kept its catalogue, synthetic feedback, and revision, and the seed reported zero inserted and 80 unchanged. Comparison of all ten frozen profiles returned the same 49 results in both modes. The current database stack was not verified on emulated or native AMD64 or on Codespaces. See [database verification details](DATABASE-DESIGN.md).

### Phase 1 container verification baseline

The committed container configuration was tested from a clean Git worktree on Docker Desktop. The runtime images built from scratch on Linux ARM64 after two combined builds failed during pip resolution. Sequential builds completed with the existing pins. On ARM64, both Docker test targets passed: 25 backend tests and six frontend tests, including a successful TypeScript check. The production Vite build succeeded.

The Python, Node.js, and Nginx base images publish ARM64 and AMD64 variants. Both runtime images built and ran under AMD64 emulation on the ARM64 host, and both test targets passed there as well. The proxied API matched all 49 saved results across ten profiles on both architectures. Native AMD64 execution remains pending.

The runtime images omit frontend build tooling and backend test dependencies. Application containers run without root privileges, host mounts, or a Docker socket. Nginx suppresses its version in HTTP responses. Dependency vulnerability scanning and additional deployment security controls remain future work.
