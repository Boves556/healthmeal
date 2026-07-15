from __future__ import annotations

import csv
from pathlib import Path


BASE_MEALS = [
    ("Berry Oat Bowl", "breakfast", 360, 12, 58, 9, 10, 14, 12, True, True, True, True, True, ["oats", "berries", "chia seeds", "oat drink"], [], ["whole_grain", "fruit"]),
    ("Greek Yogurt Fruit Bowl", "breakfast", 310, 22, 39, 7, 6, 18, 8, True, False, True, False, True, ["Greek yogurt", "berries", "banana", "pumpkin seeds"], ["dairy"], ["fruit", "calcium_source"]),
    ("Egg and Spinach Wrap", "breakfast", 390, 24, 38, 15, 7, 5, 15, True, False, False, False, True, ["eggs", "spinach", "whole-wheat wrap", "cheese"], ["eggs", "gluten", "dairy"], ["vegetables", "whole_grain"]),
    ("Tofu Vegetable Scramble", "breakfast", 330, 25, 24, 16, 8, 6, 18, True, True, True, True, True, ["tofu", "spinach", "pepper", "tomato", "olive oil"], ["soy"], ["vegetables", "plant_protein"]),
    ("Chicken Quinoa Salad", "lunch", 480, 42, 45, 15, 9, 7, 25, False, False, True, True, True, ["chicken breast", "quinoa", "cucumber", "tomato", "lemon"], [], ["lean_protein", "vegetables"]),
    ("Lentil Tomato Soup", "lunch", 370, 21, 57, 8, 16, 9, 35, True, True, True, True, True, ["lentils", "tomato", "carrot", "celery", "herbs"], [], ["legumes", "high_fibre"]),
    ("Chickpea Vegetable Curry", "dinner", 520, 19, 72, 18, 15, 11, 40, True, True, True, True, True, ["chickpeas", "tomato", "spinach", "coconut milk", "brown rice"], [], ["legumes", "vegetables"]),
    ("Salmon Brown Rice Bowl", "dinner", 590, 39, 61, 21, 8, 7, 30, False, False, True, True, True, ["salmon", "brown rice", "broccoli", "carrot"], ["fish"], ["fish", "whole_grain"]),
    ("Turkey Avocado Wrap", "lunch", 510, 35, 48, 20, 9, 6, 15, False, False, False, True, True, ["turkey", "whole-wheat wrap", "avocado", "lettuce", "tomato"], ["gluten"], ["lean_protein", "vegetables"]),
    ("Beef Vegetable Stir-Fry", "dinner", 560, 38, 55, 21, 9, 10, 30, False, False, False, True, True, ["lean beef", "mixed vegetables", "brown rice", "soy sauce"], ["soy", "gluten"], ["vegetables", "protein"]),
    ("Tempeh Quinoa Bowl", "lunch", 500, 31, 57, 18, 13, 8, 28, True, True, True, True, True, ["tempeh", "quinoa", "kale", "carrot", "lime"], ["soy"], ["plant_protein", "high_fibre"]),
    ("Black Bean Corn Tacos", "dinner", 470, 20, 70, 13, 16, 8, 25, True, True, True, True, True, ["black beans", "corn tortillas", "tomato salsa", "lettuce", "avocado"], [], ["legumes", "high_fibre"]),
    ("Tuna Potato Salad", "lunch", 440, 34, 43, 14, 7, 5, 22, False, False, True, True, True, ["tuna", "potato", "green beans", "egg", "mustard"], ["fish", "eggs"], ["fish", "protein"]),
    ("Shrimp Rice Noodles", "dinner", 530, 32, 72, 13, 7, 9, 25, False, False, True, True, True, ["shrimp", "rice noodles", "pepper", "bok choy", "lime"], ["shellfish"], ["seafood", "vegetables"]),
    ("Cottage Cheese Cucumber Pot", "snack", 240, 25, 15, 9, 3, 8, 7, True, False, True, False, True, ["cottage cheese", "cucumber", "tomato", "herbs"], ["dairy"], ["protein", "quick"]),
    ("Peanut Tofu Noodles", "dinner", 610, 29, 74, 24, 11, 12, 30, True, True, False, True, False, ["tofu", "whole-wheat noodles", "peanut sauce", "carrot", "cabbage"], ["soy", "peanuts", "gluten"], ["plant_protein", "vegetables"]),
    ("Mushroom Pea Risotto", "dinner", 540, 18, 78, 17, 8, 7, 40, True, False, True, False, True, ["rice", "mushrooms", "peas", "parmesan", "vegetable stock"], ["dairy"], ["vegetables", "comfort_food"]),
    ("Tomato Bean Pasta", "dinner", 510, 24, 86, 9, 15, 10, 30, True, True, False, True, True, ["whole-wheat pasta", "white beans", "tomato", "spinach", "herbs"], ["gluten"], ["legumes", "whole_grain"]),
    ("Chicken Vegetable Soup", "lunch", 350, 36, 31, 9, 8, 7, 35, False, False, True, True, True, ["chicken breast", "carrot", "celery", "potato", "herbs"], [], ["lean_protein", "vegetables"]),
    ("Falafel Salad Plate", "lunch", 490, 19, 58, 21, 14, 8, 30, True, True, True, True, True, ["chickpeas", "lettuce", "tomato", "cucumber", "tahini"], ["sesame"], ["legumes", "vegetables"]),
]

VARIANTS = [
    ("Classic", 0, 0, 0, 0, 0, 0, 0),
    ("Light", -70, -1, -10, -3, 1, -2, -2),
    ("Protein Plus", 80, 9, 5, 3, 1, 0, 3),
    ("Quick", -20, 0, -3, -1, 0, -1, -5),
]

FIELDS = [
    "meal_id", "name", "description", "meal_type", "calories", "protein_g",
    "carbohydrates_g", "fat_g", "fibre_g", "sugar_g",
    "preparation_time_minutes", "vegetarian", "vegan", "gluten_free",
    "lactose_free", "nut_free", "low_sugar", "high_protein",
    "weight_loss_friendly", "balanced", "ingredients", "allergens", "tags",
]


def generate_rows() -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    meal_id = 1
    for base in BASE_MEALS:
        (name, meal_type, calories, protein, carbs, fat, fibre, sugar, prep,
         vegetarian, vegan, gluten_free, lactose_free, nut_free,
         ingredients, allergens, tags) = base
        for variant, dc, dp, dcarb, dfat, dfibre, dsugar, dprep in VARIANTS:
            adjusted_calories = max(150, calories + dc)
            adjusted_protein = max(3, protein + dp)
            adjusted_carbs = max(5, carbs + dcarb)
            adjusted_fat = max(2, fat + dfat)
            adjusted_fibre = max(1, fibre + dfibre)
            adjusted_sugar = max(1, sugar + dsugar)
            adjusted_prep = max(5, prep + dprep)
            low_sugar = adjusted_sugar <= 9
            high_protein = adjusted_protein >= 25
            weight_loss = adjusted_calories <= 450 and adjusted_fibre >= 5
            balanced = 300 <= adjusted_calories <= 650 and adjusted_protein >= 15 and adjusted_fibre >= 5
            variant_tag = variant.lower().replace(" ", "_")
            rows.append({
                "meal_id": meal_id,
                "name": f"{variant} {name}",
                "description": f"A synthetic {meal_type} option based on {', '.join(ingredients[:3])}.",
                "meal_type": meal_type,
                "calories": adjusted_calories,
                "protein_g": adjusted_protein,
                "carbohydrates_g": adjusted_carbs,
                "fat_g": adjusted_fat,
                "fibre_g": adjusted_fibre,
                "sugar_g": adjusted_sugar,
                "preparation_time_minutes": adjusted_prep,
                "vegetarian": vegetarian,
                "vegan": vegan,
                "gluten_free": gluten_free,
                "lactose_free": lactose_free,
                "nut_free": nut_free,
                "low_sugar": low_sugar,
                "high_protein": high_protein,
                "weight_loss_friendly": weight_loss,
                "balanced": balanced,
                "ingredients": "|".join(ingredients),
                "allergens": "|".join(allergens),
                "tags": "|".join([*tags, variant_tag]),
            })
            meal_id += 1
    return rows


def write_dataset(output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(generate_rows())


if __name__ == "__main__":
    write_dataset(Path(__file__).resolve().parents[1] / "data" / "meals.csv")
