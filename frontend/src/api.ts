import type { FeedbackType, Preferences, RecommendationResponse } from "./types"

const API_BASE_URL = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000"

async function parseResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    let message = "The service could not complete the request."
    try {
      const body = await response.json()
      if (typeof body.detail === "string") message = body.detail
    } catch {
      message = "The service returned an unreadable response."
    }
    throw new Error(message)
  }
  return response.json() as Promise<T>
}

export async function fetchRecommendations(preferences: Preferences): Promise<RecommendationResponse> {
  const response = await fetch(`${API_BASE_URL}/recommendations`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(preferences)
  })
  return parseResponse<RecommendationResponse>(response)
}

export async function sendFeedback(mealId: number, feedbackType: FeedbackType): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/feedback`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ meal_id: mealId, feedback_type: feedbackType })
  })
  await parseResponse(response)
}
