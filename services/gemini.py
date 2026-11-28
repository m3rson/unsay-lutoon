"""All Gemini API calls (server side only). One retry, then AIUnavailable."""
import difflib
import time
import streamlit as st
from google import genai
from google.genai import types

import config
from prompts import templates as P
from .models import IngredientList, Recipe, RecipeList
from .safety import UnsafeResult, filter_allergens, violates


class AIUnavailable(Exception):
    """Raised when Gemini failed twice (rate limit, network, or invalid JSON)."""


@st.cache_resource
def _client():
    return genai.Client(api_key=config.get("GEMINI_API_KEY"))


def _model():
    return config.get("GEMINI_MODEL")


def _is_rate_limit(err):
    s = str(err)
    return "429" in s or "RESOURCE_EXHAUSTED" in s


def _run(call, parse):
    """Try once, wait if rate limited, try one more time, then give up."""
    last = None
    for attempt in range(2):
        try:
            return parse(call())
        except Exception as e:  # rate limit, network error or invalid JSON
            last = e
            if attempt == 0:
                time.sleep(4 if _is_rate_limit(e) else 0)
    raise AIUnavailable(str(last))


def _json_call(prompt, schema):
    cfg = types.GenerateContentConfig(
        response_mime_type="application/json", response_schema=schema, temperature=0.7)
    return lambda: _client().models.generate_content(model=_model(), contents=prompt, config=cfg)


def _parse(schema):
    return lambda resp: resp.parsed or schema.model_validate_json(resp.text)


def generate_recipes(opts: dict) -> list:
    out = _run(_json_call(P.recipes_prompt(**opts), RecipeList), _parse(RecipeList))
    recipes = [r.model_dump() for r in out.recipes]
    return filter_allergens(recipes, opts.get("allergies", []))


def refine_recipe(recipe: dict, instruction: str, lang: str, allergies: list) -> dict:
    prompt = P.refine_prompt(recipe, instruction, allergies, lang)
    new = _run(_json_call(prompt, Recipe), _parse(Recipe)).model_dump()
    if violates(new, allergies):
        raise UnsafeResult("allergen in refined recipe")
    return new


def answer_question(recipe: dict, history: list, question: str, lang: str) -> str:
    prompt = P.question_prompt(recipe, history, question, lang)

    def parse(resp):
        if not resp.text:
            raise ValueError("empty answer")
        return resp.text

    return _run(lambda: _client().models.generate_content(model=_model(), contents=prompt), parse)

def _snap(name: str) -> str:
    """Fix near-misspellings (for example sibuyan -> sibuyas) using the known ingredient list."""
    name = name.strip().lower()
    match = difflib.get_close_matches(name, P.KNOWN_INGREDIENTS, n=1, cutoff=0.8)
    return match[0] if match else name

def scan_ingredients(image_bytes: bytes, mime: str) -> list:
    part = types.Part.from_bytes(data=image_bytes, mime_type=mime)
    cfg = types.GenerateContentConfig(
        response_mime_type="application/json", response_schema=IngredientList, temperature=0.2)
    out = _run(lambda: _client().models.generate_content(
        model=_model(), contents=[part, P.SCAN_PROMPT], config=cfg), _parse(IngredientList))
    names = [_snap(i) for i in out.ingredients if i.strip()]
    return list(dict.fromkeys(names))[:15]
