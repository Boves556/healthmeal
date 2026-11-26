import { FormEvent, useMemo, useState } from "react"
import { fetchRecommendations, sendFeedback } from "./api"
import type { Allergy, FeedbackType, Preferences, Recommendation, RecommendationResponse } from "./types"

const initialPreferences: Preferences = {
  health_goal: "balanced",
  diet_type: "omnivore",
  allergies: [],
  meal_type: "any",
  max_preparation_time_minutes: 30,
  min_protein_g: null,
  max_calories: null
}

const goalLabels = {
  weight_loss: "Weight-loss friendly",
  balanced: "Balanced eating",
  high_protein: "High protein",
  low_sugar: "Low sugar"
}

const dietLabels = {
  omnivore: "No specific diet",
  vegetarian: "Vegetarian",
  vegan: "Vegan",
  gluten_free: "Gluten-free",
  lactose_free: "Lactose-free"
}

const allergyOptions: { value: Allergy; label: string }[] = [
  { value: "nuts", label: "Tree nuts" },
  { value: "peanuts", label: "Peanuts" },
  { value: "dairy", label: "Dairy" },
  { value: "eggs", label: "Eggs" },
  { value: "soy", label: "Soy" },
  { value: "gluten", label: "Gluten" },
  { value: "fish", label: "Fish" },
  { value: "shellfish", label: "Shellfish" },
  { value: "sesame", label: "Sesame" }
]

type View = "home" | "form" | "results" | "about"

function App() {
  const [view, setView] = useState<View>("home")
  const [preferences, setPreferences] = useState<Preferences>(initialPreferences)
  const [result, setResult] = useState<RecommendationResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState("")
  const [feedback, setFeedback] = useState<Record<number, FeedbackType>>(() => {
    const saved = localStorage.getItem("healthmeal-feedback")
    return saved ? JSON.parse(saved) : {}
  })

  const selectedSummary = useMemo(() => {
    const goal = goalLabels[preferences.health_goal]
    const diet = dietLabels[preferences.diet_type]
    return `${goal} · ${diet} · up to ${preferences.max_preparation_time_minutes} minutes`
  }, [preferences])

  function navigate(next: View) {
    setError("")
    setView(next)
    window.scrollTo({ top: 0, behavior: "smooth" })
  }

  function toggleAllergy(allergy: Allergy) {
    setPreferences((current) => ({
      ...current,
      allergies: current.allergies.includes(allergy)
        ? current.allergies.filter((item) => item !== allergy)
        : [...current.allergies, allergy]
    }))
  }

  async function submitPreferences(event: FormEvent) {
    event.preventDefault()
    setError("")
    if (preferences.max_preparation_time_minutes < 5 || preferences.max_preparation_time_minutes > 120) {
      setError("Preparation time must be between 5 and 120 minutes.")
      return
    }
    if (preferences.min_protein_g !== null && (preferences.min_protein_g < 0 || preferences.min_protein_g > 100)) {
      setError("Minimum protein must be between 0 and 100 grams.")
      return
    }
    if (preferences.max_calories !== null && (preferences.max_calories < 100 || preferences.max_calories > 1500)) {
      setError("Maximum calories must be between 100 and 1,500 kcal.")
      return
    }
    setLoading(true)
    try {
      const response = await fetchRecommendations(preferences)
      setResult(response)
      setView("results")
      window.scrollTo({ top: 0 })
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Recommendations are unavailable right now.")
    } finally {
      setLoading(false)
    }
  }

  async function recordFeedback(mealId: number, feedbackType: FeedbackType) {
    setError("")
    const next = { ...feedback, [mealId]: feedbackType }
    setFeedback(next)
    localStorage.setItem("healthmeal-feedback", JSON.stringify(next))
    try {
      await sendFeedback(mealId, feedbackType)
    } catch {
      setError("Your feedback was saved in this browser. The service did not confirm it.")
    }
  }

  return (
    <div className="app-shell">
      <header className="site-header">
        <button className="brand" onClick={() => navigate("home")} aria-label="HealthMeal home">
          <span className="brand-mark" aria-hidden="true">H</span>
          <span>HealthMeal</span>
        </button>
        <nav aria-label="Primary navigation">
          <button className={view === "home" ? "nav-active" : ""} onClick={() => navigate("home")}>Home</button>
          <button className={view === "about" ? "nav-active" : ""} onClick={() => navigate("about")}>About</button>
          <button className="nav-cta" onClick={() => navigate("form")}>Find a meal</button>
        </nav>
      </header>

      <main>
        {view === "home" && <Home onStart={() => navigate("form")} />}
        {view === "form" && (
          <PreferenceForm
            preferences={preferences}
            loading={loading}
            error={error}
            onChange={setPreferences}
            onToggleAllergy={toggleAllergy}
            onSubmit={submitPreferences}
          />
        )}
        {view === "results" && result && (
          <Results
            result={result}
            summary={selectedSummary}
            feedback={feedback}
            error={error}
            onEdit={() => navigate("form")}
            onFeedback={recordFeedback}
          />
        )}
        {view === "about" && <About />}
      </main>

      <footer>
        <span>HealthMeal Recommender</span>
        <span>Student prototype · Synthetic data · Not medical advice</span>
      </footer>
    </div>
  )
}

function Home({ onStart }: { onStart: () => void }) {
  return (
    <>
      <section className="hero">
        <div className="hero-copy">
          <span className="eyebrow">Simple choices, clearer suggestions</span>
          <h1>Meals that fit the preferences you choose.</h1>
          <p>Tell us what matters to you and explore five transparent meal suggestions from our small synthetic catalogue.</p>
          <div className="hero-actions">
            <button className="primary-button" onClick={onStart}>Start my preferences</button>
            <span>No account needed</span>
          </div>
        </div>
        <div className="hero-panel" aria-label="How recommendations are created">
          <div className="panel-top">
            <span className="panel-number">01</span>
            <span>Choose your needs</span>
          </div>
          <div className="panel-line" />
          <div className="panel-top">
            <span className="panel-number">02</span>
            <span>We filter incompatible meals</span>
          </div>
          <div className="panel-line" />
          <div className="panel-top">
            <span className="panel-number">03</span>
            <span>Review ranked suggestions</span>
          </div>
        </div>
      </section>

      <section className="disclaimer-band">
        <strong>Wellness information, not medical guidance.</strong>
        <p>HealthMeal does not diagnose conditions or guarantee that a meal is safe for you. Always check complete product labels and consult a qualified professional for personal dietary advice.</p>
      </section>

      <section className="home-details">
        <div>
          <span className="section-number">What it considers</span>
          <h2>A small profile, used with care</h2>
        </div>
        <div className="feature-grid">
          <article><span>01</span><h3>Diet and allergies</h3><p>Selected restrictions remove incompatible synthetic records before ranking begins.</p></article>
          <article><span>02</span><h3>Nutrition preferences</h3><p>Goals, protein, calories, and preparation time shape the compatibility score.</p></article>
          <article><span>03</span><h3>Clear reasons</h3><p>Every suggestion states which submitted preferences contributed to its position.</p></article>
        </div>
      </section>
    </>
  )
}

interface FormProps {
  preferences: Preferences
  loading: boolean
  error: string
  onChange: (preferences: Preferences) => void
  onToggleAllergy: (allergy: Allergy) => void
  onSubmit: (event: FormEvent) => void
}

function PreferenceForm({ preferences, loading, error, onChange, onToggleAllergy, onSubmit }: FormProps) {
  return (
    <section className="form-page">
      <div className="page-heading">
        <span className="eyebrow">Your meal profile</span>
        <h1>What would suit you today?</h1>
        <p>Diet and allergy selections are treated as strict filters. Nutrition fields help order the remaining meals.</p>
      </div>
      <form onSubmit={onSubmit} noValidate>
        <fieldset>
          <legend><span>1</span> Main goal</legend>
          <div className="choice-grid four-columns">
            {Object.entries(goalLabels).map(([value, label]) => (
              <label className={`choice-card ${preferences.health_goal === value ? "selected" : ""}`} key={value}>
                <input type="radio" name="goal" value={value} checked={preferences.health_goal === value} onChange={() => onChange({ ...preferences, health_goal: value as Preferences["health_goal"] })} />
                <span>{label}</span>
              </label>
            ))}
          </div>
        </fieldset>

        <fieldset>
          <legend><span>2</span> Diet and allergies</legend>
          <div className="field-row">
            <label className="field-label">Diet type
              <select value={preferences.diet_type} onChange={(event) => onChange({ ...preferences, diet_type: event.target.value as Preferences["diet_type"] })}>
                {Object.entries(dietLabels).map(([value, label]) => <option value={value} key={value}>{label}</option>)}
              </select>
            </label>
            <div className="field-label allergy-field">
              <span>Allergies to exclude</span>
              <div className="checkbox-grid">
                {allergyOptions.map((allergy) => (
                  <label key={allergy.value}>
                    <input type="checkbox" checked={preferences.allergies.includes(allergy.value)} onChange={() => onToggleAllergy(allergy.value)} />
                    <span>{allergy.label}</span>
                  </label>
                ))}
              </div>
            </div>
          </div>
          <p className="field-note">The dataset cannot account for cross-contamination or incomplete ingredient information.</p>
        </fieldset>

        <fieldset>
          <legend><span>3</span> Meal and nutrition</legend>
          <div className="input-grid">
            <label>Meal type
              <select value={preferences.meal_type} onChange={(event) => onChange({ ...preferences, meal_type: event.target.value as Preferences["meal_type"] })}>
                <option value="any">Any meal type</option>
                <option value="breakfast">Breakfast</option>
                <option value="lunch">Lunch</option>
                <option value="dinner">Dinner</option>
                <option value="snack">Snack</option>
              </select>
            </label>
            <label>Maximum preparation time
              <div className="input-with-unit"><input aria-label="Maximum preparation time" type="number" min="5" max="120" value={preferences.max_preparation_time_minutes} onChange={(event) => onChange({ ...preferences, max_preparation_time_minutes: Number(event.target.value) })} /><span>min</span></div>
            </label>
            <label>Minimum protein <small>optional</small>
              <div className="input-with-unit"><input aria-label="Minimum protein" type="number" min="0" max="100" placeholder="No minimum" value={preferences.min_protein_g ?? ""} onChange={(event) => onChange({ ...preferences, min_protein_g: event.target.value === "" ? null : Number(event.target.value) })} /><span>g</span></div>
            </label>
            <label>Maximum calories <small>optional</small>
              <div className="input-with-unit"><input aria-label="Maximum calories" type="number" min="100" max="1500" placeholder="No limit" value={preferences.max_calories ?? ""} onChange={(event) => onChange({ ...preferences, max_calories: event.target.value === "" ? null : Number(event.target.value) })} /><span>kcal</span></div>
            </label>
          </div>
        </fieldset>

        {error && <div className="error-message" role="alert">{error}</div>}
        <div className="form-submit">
          <p>Recommendations come from 80 synthetic records and should be reviewed critically.</p>
          <button className="primary-button" type="submit" disabled={loading}>{loading ? "Finding suitable meals…" : "Show my recommendations"}</button>
        </div>
      </form>
    </section>
  )
}

interface ResultsProps {
  result: RecommendationResponse
  summary: string
  feedback: Record<number, FeedbackType>
  error: string
  onEdit: () => void
  onFeedback: (mealId: number, feedback: FeedbackType) => void
}

function Results({ result, summary, feedback, error, onEdit, onFeedback }: ResultsProps) {
  return (
    <section className="results-page">
      <div className="results-heading">
        <div><span className="eyebrow">Your results</span><h1>Meals matched to your choices</h1><p>{summary}</p></div>
        <button className="secondary-button" onClick={onEdit}>Edit preferences</button>
      </div>
      <div className="result-summary"><span>{result.message}</span><span>Scores show relative profile compatibility, not health quality.</span></div>
      {error && <div className="error-message" role="alert">{error}</div>}
      {result.recommendations.length === 0 ? (
        <div className="empty-state"><h2>No compatible meals found</h2><p>{result.message}</p><button className="primary-button" onClick={onEdit}>Review preferences</button></div>
      ) : (
        <div className="recommendation-list">
          {result.recommendations.map((meal, index) => <MealCard key={meal.meal_id} meal={meal} position={index + 1} selectedFeedback={feedback[meal.meal_id]} onFeedback={onFeedback} />)}
        </div>
      )}
    </section>
  )
}

function MealCard({ meal, position, selectedFeedback, onFeedback }: { meal: Recommendation; position: number; selectedFeedback?: FeedbackType; onFeedback: (mealId: number, feedback: FeedbackType) => void }) {
  const tags = [meal.vegan ? "Vegan" : meal.vegetarian ? "Vegetarian" : null, meal.gluten_free ? "Gluten-free" : null, meal.lactose_free ? "Lactose-free" : null].filter(Boolean)
  return (
    <article className="meal-card">
      <div className="meal-rank"><span>{String(position).padStart(2, "0")}</span><div className="score-ring"><strong>{Math.round(meal.recommendation_score * 100)}</strong><small>match</small></div></div>
      <div className="meal-main">
        <div className="meal-title"><div><span className="meal-type">{meal.meal_type}</span><h2>{meal.name}</h2></div><span className="prep-time">{meal.preparation_time_minutes} min</span></div>
        <p>{meal.description}</p>
        <div className="nutrition-row">
          <span><strong>{meal.calories}</strong> kcal</span><span><strong>{meal.protein_g}</strong> g protein</span><span><strong>{meal.fibre_g}</strong> g fibre</span><span><strong>{meal.sugar_g}</strong> g sugar</span>
        </div>
        <div className="reason"><strong>Why this meal</strong><p>{meal.explanation}</p></div>
        <div className="meal-footer">
          <div className="tag-row">{tags.map((tag) => <span key={tag}>{tag}</span>)}{meal.allergens.length > 0 && <span className="allergen-tag">Contains: {meal.allergens.join(", ")}</span>}</div>
          <div className="feedback-controls" aria-label={`Feedback for ${meal.name}`}>
            <span>Was this relevant?</span>
            <button className={selectedFeedback === "like" ? "feedback-selected" : ""} onClick={() => onFeedback(meal.meal_id, "like")} aria-label={`Like ${meal.name}`}>Like</button>
            <button className={selectedFeedback === "dislike" ? "feedback-selected" : ""} onClick={() => onFeedback(meal.meal_id, "dislike")} aria-label={`Dislike ${meal.name}`}>Dislike</button>
            <button className={selectedFeedback === "not_relevant" ? "feedback-selected" : ""} onClick={() => onFeedback(meal.meal_id, "not_relevant")}>Not relevant</button>
          </div>
        </div>
      </div>
    </article>
  )
}

function About() {
  return (
    <section className="about-page">
      <div className="page-heading"><span className="eyebrow">About the prototype</span><h1>Transparent by design, limited by design.</h1><p>HealthMeal is a university project that demonstrates a small content-based recommender without pretending to provide clinical nutrition guidance.</p></div>
      <div className="about-grid">
        <article><span>01</span><h2>How it works</h2><p>The service first removes synthetic records that conflict with selected diet, allergy, calorie, and preparation-time constraints. It then compares the remaining meal features with the submitted profile and applies documented preference weights.</p></article>
        <article><span>02</span><h2>Data limitations</h2><p>The catalogue contains 80 synthetic records. Nutrition values, ingredient lists, tags, and allergen categories were created for demonstration and have not been validated against clinical or food-composition data.</p></article>
        <article><span>03</span><h2>Privacy</h2><p>No account, name, medical record, or contact detail is requested. Recommendation preferences are sent to the local API. Feedback is kept in browser storage and sent to the backend, where PostgreSQL mode stores it persistently.</p></article>
        <article><span>04</span><h2>Health disclaimer</h2><p>The system cannot determine whether a meal is safe or appropriate for an individual. It does not diagnose, prescribe, prevent disease, or replace advice from a physician or registered dietitian.</p></article>
      </div>
    </section>
  )
}

export default App
