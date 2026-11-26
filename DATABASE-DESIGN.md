# PostgreSQL schema proposal

Phase 2.1 provisions PostgreSQL. Phase 2.2 implements the tables below in revision `0001_meals_feedback`, inside the dedicated `healthmeal` schema. Phase 2.4 adds opt-in PostgreSQL catalogue reads. Phase 2.5 persists feedback in PostgreSQL mode. CSV remains the default and keeps feedback in process memory.

## Meals

All columns are NOT NULL. The CSV contains 80 unique IDs. Only allergens have blank cells (24), which the current loader maps to empty lists.

| Columns | PostgreSQL type | Meaning and constraints |
|---|---|---|
| meal_id | integer | Existing positive catalogue ID, primary key |
| name, description | text | Display name and description, nonblank |
| meal_type | text | breakfast, lunch, dinner, or snack |
| calories | integer | Energy in kcal, nonnegative |
| protein_g, carbohydrates_g, fat_g, fibre_g, sugar_g | numeric(8,3) | Grams of each nutrient, nonnegative. Current values are whole grams. Validate input scale before insertion to avoid silent rounding. |
| preparation_time_minutes | integer | Preparation duration in minutes, positive |
| vegetarian, vegan, gluten_free, lactose_free, nut_free | boolean | Five dietary compatibility flags |
| low_sugar, high_protein, weight_loss_friendly, balanced | boolean | Four curated recommendation goal flags |
| ingredients, allergens, tags | text[] | Ordered ingredient names, allergen categories, and descriptive tags. Use an empty array for an empty list. Validate one-dimensional lists with nonblank, non-null elements during seeding. |

Use the primary-key index for lookups and `ORDER BY meal_id` for catalogue reads. The PostgreSQL repository returns the existing column order, numeric and Boolean dtypes, and ordered Python lists. Whole nutrient columns use int64 like the existing CSV. Fractional columns use float64 after a decimal round-trip check. No array or meal-type index is needed because the ranker consumes a catalogue snapshot and filters in pandas.

## Feedback

| Column | PostgreSQL type | Meaning and constraints |
|---|---|---|
| feedback_id | bigint GENERATED ALWAYS AS IDENTITY | Primary key for each submission |
| meal_id | integer | Required foreign key to meals, indexed, ON DELETE RESTRICT |
| feedback_type | text | Required, constrained to like, dislike, or not_relevant |
| anonymous_session_id | varchar(100) | Optional existing session field |
| created_at | timestamptz | Required, defaults to CURRENT_TIMESTAMP |

Each meal can have multiple feedback rows. RESTRICT prevents an accidental catalogue deletion from erasing feedback. The initial schema needs only the primary-key indexes and the feedback meal_id index. Keep catalogue seeding and schema migrations explicit. Use a least-privilege application role when the backend starts connecting, and keep synchronous database work in synchronous FastAPI handlers or equivalent worker threads.

## Database identity and sessions

The initialization administrator provisions two dedicated logins. The migration login owns the schema and tables and applies explicit Alembic revisions. The application login has schema USAGE, catalogue SELECT, feedback INSERT on the three input columns, and SELECT on feedback_id for INSERT RETURNING and counts. PostgreSQL generates the identity value during INSERT without a separate sequence grant. Session IDs and feedback contents are outside the application's read grants. Future migrations must explicitly review and grant access to new objects.

SQLAlchemy 2.0.44 provides the synchronous engine, ORM and session factory. Psycopg 3.2.12 uses its binary wheel to avoid compiler and libpq development packages. Alembic 1.17.2 manages migration revisions. The application engine and session factory are lazy and cached per process. A session scope commits on success, rolls back on an exception, and closes in either case. The bounded pool checks connections before reuse with `pool_pre_ping`. Connection and pool waits are each five seconds. Alembic uses a separate, unpooled migration connection. FastAPI startup currently opens zero database connections.

Runtime credentials come from separate environment settings and SQLAlchemy builds a URL object directly, including passwords with URL punctuation. Use dedicated role names on a dedicated HealthMeal database. The provisioning command rotates the two role passwords to match the supplied values each time it runs. The application role receives the explicit grants above. Review pre-existing memberships or grants before reusing a database cluster. Local environment variables are visible to Docker operators.

## Catalogue seed

The seed command reads the version-controlled CSV, preserving text, Booleans, ordered lists, and exact decimal grams. Its parser shares list normalization and catalogue field groups with the existing loader. It checks the header, record width, unique positive IDs, integer bounds, decimal scale, and required fields before using the database. Blank allergen values become empty arrays.

The migration role takes a transaction-scoped table lock that allows ordinary catalogue reads and serializes writers. The command compares complete rows for matching IDs and inserts only missing records. Conflicts or database errors abort the transaction. Existing rows outside the input and existing feedback are preserved. Migrations and seeding run as explicit commands.

## Catalogue snapshot

The FastAPI lifespan loads PostgreSQL through the application role on a worker thread and releases the session before serving requests. Each process holds its own validated snapshot. Callers receive copies, including copies of ingredient, allergen and tag lists. Restart all backend workers after changing the catalogue. Once loaded, a snapshot can serve reads during a database outage. Startup fails if a fresh snapshot cannot be loaded.

## Feedback writes

The synchronous feedback route uses the pooled application session in PostgreSQL mode. The repository inserts and counts feedback IDs in one transaction. Success reaches the caller after commit. Exceptions roll back the transaction and release the session. The foreign key resolves stale snapshot membership at write time. Concurrent submissions receive distinct generated IDs. The count is a transaction observation and can repeat across concurrent responses.

The existing grants cover insert and count. The API role cannot read session IDs, update or delete feedback, or change the catalogue or schema. During an outage, the endpoint responds with a sanitized 503 and performs no fallback write. Pool pre-ping supports connection recovery when PostgreSQL returns. A commit connection loss can be ambiguous, so submissions are never retried automatically. Retention and abuse controls remain future work.
