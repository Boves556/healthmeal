# PostgreSQL design

PostgreSQL gives the Compose stack durable feedback storage and lets it read the catalogue from the same database. The CSV remains the seed source and the catalogue for local development. The ranker works the same way in both modes.

## Schema and permissions

Revision `0001_meals_feedback` creates the tables in the `healthmeal` schema. `meals` uses `meal_id` as its primary key and stores nutrition values, prep time, diet and goal flags, and ordered arrays for ingredients, allergens, and tags. `feedback` stores a generated ID, an indexed meal reference, a rating, an optional session identifier, and a timestamp. Many feedback rows can reference one meal. The foreign key prevents deleting a meal that still has feedback.

| Role | Access |
|---|---|
| Administrator | Provisions the logins and schema; handles backups and restores |
| Migrator | Owns the schema and tables; applies Alembic revisions and seeds the catalogue |
| Application | Reads meals, inserts feedback, and can read feedback IDs for the response count. Cannot read session identifiers or modify the catalogue or schema |

The API only receives the application credentials. The frontend receives none. PostgreSQL has no published host port. Use dedicated role names; provisioning does not replace a review of existing role memberships and grants on a reused cluster.

## Initialization and catalogue

Compose waits for PostgreSQL, runs `db-provision`, then runs `db-prepare` to apply migrations and seed the catalogue. Both jobs must succeed before the API starts. The API does not migrate or seed on startup.

The seed validates the CSV, locks the meals table against competing writes for the transaction, and inserts only missing records. A fresh seed inserts 80 meals. Repeating it on the unchanged catalogue inserts none. A conflicting row aborts the seed without overwriting data. Migration and seed are separate transactions; if seeding fails, an already applied migration stays applied. Run only one initialization workflow per database at a time.

## Connections, feedback, and outages

FastAPI loads a validated catalogue snapshot at startup and releases the connection before serving requests. Each worker uses its own snapshot; restart all workers after a catalogue change. A new worker cannot start without the database, but a running worker can still serve recommendations from its snapshot during an outage.

SQLAlchemy uses a per-process pool of five connections with no overflow, a five-second pool wait, a five-second connection timeout, and pre-ping before reuse. Each feedback request inserts the row and counts visible feedback IDs in one transaction. Success is returned only after commit; exceptions roll back and release the connection. Concurrent requests can report the same count. The browser does not use it, and counting on every insert may get slower as the table grows.

During a database outage, feedback returns a sanitized `503`. The browser can keep the selection locally and warns that the service did not confirm it. The API does not retry writes automatically: a connection lost during commit can hide a successful write. Feedback has no automatic retention or abuse controls.

## Upgrades and credentials

Back up first. Keep the existing Compose project name, database name, and role names. Stop the frontend and API, remove their stopped containers and the two completed initialization containers, then rebuild and start:

```bash
docker compose stop frontend backend
docker compose rm -f frontend backend db-provision db-prepare
docker compose build
docker compose up -d --wait --wait-timeout 120
```

This forces initialization to rerun for future migrations or after correcting a failed job. A plain backend restart does not rerun it or reload container credentials. To rotate the migrator or API password, update the corresponding value in `.env` before rerunning the sequence; provisioning updates the stored role passwords. To rotate the administrator password, change it in an authorized interactive `psql` session with `\password` first, then update `.env`. Changing that variable alone does not update an initialized database. Docker operators can inspect container environment variables.

## Backup and restore

A named volume survives container replacement but is not a backup. Use the database administrator and a restricted location outside version control. The custom-format archive contains the catalogue, feedback, migration revision, and schema grants. It may contain session identifiers, but does not contain cluster roles or passwords.

```bash
mkdir -p backups
umask 077
set -o noclobber
docker compose exec -T db sh -ec 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc -n healthmeal' > backups/healthmeal-YYYYMMDD.dump
```

**Restore only into a new, empty database in an isolated project.** Do not use the normal application database or pass `--clean`. The original role names must exist on the target cluster so ownership and grants can be restored. On a replacement cluster, provision the roles before creating the empty restore target.

```bash
docker compose exec -T db sh -ec 'createdb -U "$POSTGRES_USER" healthmeal_restore_test' &&
  docker compose exec -T db sh -ec 'pg_restore -U "$POSTGRES_USER" -d healthmeal_restore_test --single-transaction --exit-on-error' < backups/healthmeal-YYYYMMDD.dump
```

Compare ordered meal and feedback data and the Alembic revision. Verify grants and start the isolated app against the restore target by setting `POSTGRES_DB` and following the upgrade steps. Keep the source database and archive until the restored instance is verified. Never use `docker compose down -v` on a volume you need.
