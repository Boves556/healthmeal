# PostgreSQL schema proposal

Phase 2.1 provisions PostgreSQL. The application still reads the original CSV and stores feedback in process memory. The following tables are proposed for Phase 2.2.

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

Use the primary-key index for lookups and `ORDER BY meal_id` for catalogue reads. The later repository should reproduce the CSV loader's column names, numeric and Boolean dtypes, and Python lists. PostgreSQL arrays preserve element order. No array or meal-type index is proposed because the ranker consumes a catalogue snapshot and filters in pandas. Preserve the existing score and ID tie-break and verify all ten profiles before switching storage.

## Feedback

| Column | PostgreSQL type | Meaning and constraints |
|---|---|---|
| feedback_id | bigint GENERATED ALWAYS AS IDENTITY | Primary key for each submission |
| meal_id | integer | Required foreign key to meals, indexed, ON DELETE RESTRICT |
| feedback_type | text | Required, constrained to like, dislike, or not_relevant |
| anonymous_session_id | varchar(100) | Optional existing session field |
| created_at | timestamptz | Required, defaults to CURRENT_TIMESTAMP |

Each meal can have multiple feedback rows. RESTRICT prevents an accidental catalogue deletion from erasing feedback. The initial schema needs only the primary-key indexes and the feedback meal_id index. Keep catalogue seeding and schema migrations explicit. Use a least-privilege application role when the backend starts connecting, and keep synchronous database work in synchronous FastAPI handlers or equivalent worker threads.
