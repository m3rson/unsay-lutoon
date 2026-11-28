"""Pydantic schemas: every AI answer must match these fields."""
from pydantic import BaseModel


class Ingredient(BaseModel):
    name: str
    amount: str


class Recipe(BaseModel):
    name: str
    description: str
    cooking_time_minutes: int
    difficulty: str
    ingredients: list[Ingredient]
    steps: list[str]
    substitutes: list[str]
    food_safety_note: str


class RecipeList(BaseModel):
    recipes: list[Recipe]


class IngredientList(BaseModel):
    ingredients: list[str]
