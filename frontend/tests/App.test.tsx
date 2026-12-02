import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import App from "../src/App"

const meal = {
  meal_id: 1,
  name: "Classic Chicken Quinoa Salad",
  description: "A synthetic lunch option based on chicken, quinoa, cucumber.",
  meal_type: "lunch",
  calories: 480,
  protein_g: 42,
  carbohydrates_g: 45,
  fat_g: 15,
  fibre_g: 9,
  sugar_g: 7,
  preparation_time_minutes: 25,
  vegetarian: false,
  vegan: false,
  gluten_free: true,
  lactose_free: true,
  nut_free: true,
  low_sugar: true,
  high_protein: true,
  weight_loss_friendly: false,
  balanced: true,
  ingredients: ["chicken", "quinoa", "cucumber"],
  allergens: [],
  tags: ["lean_protein"],
  recommendation_score: 0.91,
  explanation: "Recommended because it matches your balanced goal, lunch meal type, preparation-time limit (25 minutes).",
  matching_features: ["balanced goal", "lunch meal type", "preparation-time limit (25 minutes)"]
}

function successResponse() {
  return Promise.resolve({
    ok: true,
    json: () => Promise.resolve({ recommendations: [meal], eligible_meal_count: 12, message: "Returned 1 recommendation from 12 eligible meals." })
  } as Response)
}

async function openForm() {
  const user = userEvent.setup()
  render(<App />)
  await user.click(screen.getByRole("button", { name: "Start my preferences" }))
  return user
}

test("validates preparation time before requesting recommendations", async () => {
  const user = await openForm()
  const time = screen.getByLabelText("Maximum preparation time")
  await user.clear(time)
  await user.type(time, "2")
  await user.click(screen.getByRole("button", { name: "Show my recommendations" }))
  expect(screen.getByRole("alert")).toHaveTextContent("between 5 and 120 minutes")
})

test("renders a successful recommendation with its explanation", async () => {
  vi.spyOn(globalThis, "fetch").mockImplementation(successResponse)
  const user = await openForm()
  await user.selectOptions(screen.getByLabelText("Meal type"), "lunch")
  await user.click(screen.getByRole("button", { name: "Show my recommendations" }))
  expect(await screen.findByText("Classic Chicken Quinoa Salad")).toBeInTheDocument()
  expect(screen.getByText(/matches your balanced goal/i)).toBeInTheDocument()
  expect(screen.getByText("91")).toBeInTheDocument()
})

test("shows a loading state while the API response is pending", async () => {
  let resolveRequest: ((value: Response) => void) | undefined
  vi.spyOn(globalThis, "fetch").mockImplementation(() => new Promise((resolve) => { resolveRequest = resolve }))
  const user = await openForm()
  await user.click(screen.getByRole("button", { name: "Show my recommendations" }))
  expect(screen.getByRole("button", { name: "Finding suitable meals…" })).toBeDisabled()
  resolveRequest?.(await successResponse())
  expect(await screen.findByText("Classic Chicken Quinoa Salad")).toBeInTheDocument()
})

test("shows a readable API error and keeps the form available", async () => {
  vi.spyOn(globalThis, "fetch").mockResolvedValue({ ok: false, json: () => Promise.resolve({ detail: "Recommendation service is unavailable." }) } as Response)
  const user = await openForm()
  await user.click(screen.getByRole("button", { name: "Show my recommendations" }))
  expect(await screen.findByRole("alert")).toHaveTextContent("Recommendation service is unavailable")
  expect(screen.getByRole("button", { name: "Show my recommendations" })).toBeEnabled()
})

test("returns to the populated preference form from results", async () => {
  vi.spyOn(globalThis, "fetch").mockImplementation(successResponse)
  const user = await openForm()
  await user.selectOptions(screen.getByLabelText("Diet type"), "vegan")
  await user.click(screen.getByRole("button", { name: "Show my recommendations" }))
  await screen.findByText("Classic Chicken Quinoa Salad")
  await user.click(screen.getByRole("button", { name: "Edit preferences" }))
  expect(screen.getByLabelText("Diet type")).toHaveValue("vegan")
})

test("lets users revise their choices when no meals match", async () => {
  const message = "No meals match these preferences."
  vi.spyOn(globalThis, "fetch").mockResolvedValue({
    ok: true,
    json: async () => ({ recommendations: [], eligible_meal_count: 0, message })
  } as Response)
  const user = await openForm()
  await user.selectOptions(screen.getByLabelText("Diet type"), "vegan")
  await user.click(screen.getByRole("button", { name: "Show my recommendations" }))
  expect(await screen.findByRole("heading", { name: "No compatible meals found" })).toBeInTheDocument()
  expect(screen.getByText(message, { selector: "p" })).toBeInTheDocument()
  await user.click(screen.getByRole("button", { name: "Review preferences" }))
  expect(screen.getByLabelText("Diet type")).toHaveValue("vegan")
})

test("stores feedback selection in local storage", async () => {
  vi.spyOn(globalThis, "fetch").mockImplementation(successResponse)
  const user = await openForm()
  await user.click(screen.getByRole("button", { name: "Show my recommendations" }))
  await screen.findByText("Classic Chicken Quinoa Salad")
  fireEvent.click(screen.getByRole("button", { name: "Like Classic Chicken Quinoa Salad" }))
  await waitFor(() => expect(localStorage.getItem("healthmeal-feedback")).toContain('"1":"like"'))
})

test("warns when feedback only reaches browser storage", async () => {
  vi.spyOn(globalThis, "fetch").mockImplementationOnce(successResponse).mockResolvedValue({
    ok: false,
    json: () => Promise.resolve({ detail: "Feedback storage is temporarily unavailable." })
  } as Response)
  const user = await openForm()
  await user.click(screen.getByRole("button", { name: "Show my recommendations" }))
  await user.click(await screen.findByRole("button", { name: "Like Classic Chicken Quinoa Salad" }))
  expect(await screen.findByRole("alert")).toHaveTextContent("The service did not confirm it.")
})
