# HealthMeal Recommender

HealthMeal Recommender is a small web application developed for the FWP-3 Data Analysis and Data Mining module. It demonstrates how a transparent content-based recommender can turn a short preference profile into a ranked list of meal suggestions.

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

The catalogue contains 80 synthetic records generated deterministically from 20 base meals and four variants. Nutrition values and ingredient information are plausible demonstration values rather than verified food-composition measurements. The generation rules, field definitions, and limitations are described in [docs/dataset.md](docs/dataset.md).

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