"""Second safety layer: even if the AI ignores the allergy rule, unsafe recipes are removed."""
import json


class UnsafeResult(Exception):
    """The AI changed a recipe so that it now contains a declared allergen."""


def _stem(word: str) -> str:
    word = word.strip().lower()
    return word[:-1] if len(word) > 3 and word.endswith("s") else word  # peanuts -> peanut


def violates(recipe: dict, allergies: list) -> bool:
    text = json.dumps(recipe, ensure_ascii=False).lower()
    return any(_stem(a) in text for a in allergies if a.strip())


def filter_allergens(recipes: list, allergies: list) -> list:
    if not allergies:
        return recipes
    return [r for r in recipes if not violates(r, allergies)]
