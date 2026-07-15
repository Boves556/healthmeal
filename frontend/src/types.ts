export type HealthGoal = "weight_loss" | "balanced" | "high_protein" | "low_sugar"
export type DietType = "omnivore" | "vegetarian" | "vegan" | "gluten_free" | "lactose_free"
export type MealType = "any" | "breakfast" | "lunch" | "dinner" | "snack"
export type Allergy = "nuts" | "peanuts" | "dairy" | "eggs" | "soy" | "gluten" | "fish" | "shellfish" | "sesame"
export type FeedbackType = "like" | "dislike" | "not_relevant"

export interface Preferences {
  health_goal: HealthGoal
  diet_type: DietType
  allergies: Allergy[]
  meal_type: MealType
  max_preparation_time_minutes: number
  min_protein_g: number | null
  max_calories: number | null
}

export interface Recommendation {
  meal_id: number
  name: string
  description: string
  meal_type: string
  calories: number
  protein_g: number
  carbohydrates_g: number
  fat_g: number
  fibre_g: number
  sugar_g: number
  preparation_time_minutes: number
  vegetarian: boolean
  vegan: boolean
  gluten_free: boolean
  lactose_free: boolean
  nut_free: boolean
  low_sugar: boolean
  high_protein: boolean
  weight_loss_friendly: boolean
  balanced: boolean
  ingredients: string[]
  allergens: string[]
  tags: string[]
  recommendation_score: number
  explanation: string
  matching_features: string[]
}

export interface RecommendationResponse {
  recommendations: Recommendation[]
  eligible_meal_count: number
  message: string
}
