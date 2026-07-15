from __future__ import annotations

from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator


class HealthGoal(str, Enum):
    WEIGHT_LOSS = "weight_loss"
    BALANCED = "balanced"
    HIGH_PROTEIN = "high_protein"
    LOW_SUGAR = "low_sugar"


class DietType(str, Enum):
    OMNIVORE = "omnivore"
    VEGETARIAN = "vegetarian"
    VEGAN = "vegan"
    GLUTEN_FREE = "gluten_free"
    LACTOSE_FREE = "lactose_free"


class MealType(str, Enum):
    ANY = "any"
    BREAKFAST = "breakfast"
    LUNCH = "lunch"
    DINNER = "dinner"
    SNACK = "snack"


class Allergy(str, Enum):
    NUTS = "nuts"
    PEANUTS = "peanuts"
    DAIRY = "dairy"
    EGGS = "eggs"
    SOY = "soy"
    GLUTEN = "gluten"
    FISH = "fish"
    SHELLFISH = "shellfish"
    SESAME = "sesame"


class UserPreferences(BaseModel):
    health_goal: HealthGoal
    diet_type: DietType = DietType.OMNIVORE
    allergies: list[Allergy] = Field(default_factory=list)
    meal_type: MealType = MealType.ANY
    max_preparation_time_minutes: int = Field(ge=5, le=120)
    min_protein_g: Optional[float] = Field(default=None, ge=0, le=100)
    max_calories: Optional[int] = Field(default=None, ge=100, le=1500)

    @field_validator("allergies")
    @classmethod
    def allergies_must_be_unique(cls, values: list[Allergy]) -> list[Allergy]:
        if len(values) != len(set(values)):
            raise ValueError("Allergy selections must be unique")
        return values


class Meal(BaseModel):
    meal_id: int
    name: str
    description: str
    meal_type: str
    calories: int
    protein_g: float
    carbohydrates_g: float
    fat_g: float
    fibre_g: float
    sugar_g: float
    preparation_time_minutes: int
    vegetarian: bool
    vegan: bool
    gluten_free: bool
    lactose_free: bool
    nut_free: bool
    low_sugar: bool
    high_protein: bool
    weight_loss_friendly: bool
    balanced: bool
    ingredients: list[str]
    allergens: list[str]
    tags: list[str]


class Recommendation(Meal):
    recommendation_score: float = Field(ge=0, le=1)
    explanation: str
    matching_features: list[str]


class RecommendationResponse(BaseModel):
    recommendations: list[Recommendation]
    eligible_meal_count: int
    message: str


class FeedbackRequest(BaseModel):
    meal_id: int = Field(gt=0)
    feedback_type: Literal["like", "dislike", "not_relevant"]
    anonymous_session_id: Optional[str] = Field(default=None, max_length=100)


class FeedbackResponse(BaseModel):
    status: str
    stored_feedback_count: int


class MetadataResponse(BaseModel):
    health_goals: list[str]
    diet_types: list[str]
    meal_types: list[str]
    allergy_options: list[str]
