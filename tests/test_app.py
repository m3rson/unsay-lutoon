"""Run from the project folder:  python -m pytest tests -q   (or: python tests/test_app.py)
Uses a fake Gemini and fake database, so no keys or internet are needed."""
import copy
import os
import sys
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from streamlit.testing.v1 import AppTest

from prompts import templates as P
from services import gemini
from services.gemini import AIUnavailable
from services.samples import SAMPLE_RECIPES

os.environ["AI_COOLDOWN_SECONDS"] = "0"  # tests click quickly
APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app.py")
RECIPE = copy.deepcopy(SAMPLE_RECIPES[0])


def new_app():
    at = AppTest.from_file(APP, default_timeout=30)
    at.secrets["GEMINI_API_KEY"] = "x"
    at.secrets["GEMINI_MODEL"] = "m"
    return at.run()


def click(at, label):
    next(b for b in at.button if b.label == label).click()
    return at.run()


# ---------------- AI service ----------------
def test_retry_once_then_success():
    calls = []

    def flaky():
        calls.append(1)
        if len(calls) == 1:
            raise Exception("429 RESOURCE_EXHAUSTED")
        return "ok"

    with patch("time.sleep"):
        assert gemini._run(flaky, lambda r: r) == "ok"
    assert len(calls) == 2


def test_gives_up_after_two_failures():
    def bad():
        raise ValueError("invalid json")

    with patch("time.sleep"):
        try:
            gemini._run(bad, lambda r: r)
            assert False, "should raise"
        except AIUnavailable:
            pass


# ---------------- prompts ----------------
def test_prompt_rules():
    p = P.recipes_prompt(["itlog"], 30, 2, "None", ["peanuts"], ["stove", "rice cooker"], "Cebuano")
    assert "NEVER suggest" in p and "peanuts" in p          # allergen exclusion
    assert "food_safety_note" in p                           # food safety note rule
    assert "rice cooker" in p and "ONLY the equipment" in p  # equipment
    assert "NOT Tagalog" in p                                # Cebuano vocabulary rule


# ---------------- app flows ----------------
def test_generate_and_refine():
    refined = {**RECIPE, "name": "Tortang Itlog (6 people)"}
    with patch("db.enabled", return_value=False), patch("db.cache_get", return_value=None), \
         patch("db.cache_put") as put, \
         patch("services.gemini.generate_recipes", return_value=[RECIPE]) as gen, \
         patch("services.gemini.refine_recipe", return_value=refined):
        at = new_app()
        at.multiselect[0].set_value(["itlog"]).run()
        at = click(at, "Generate recipes")
        assert not at.exception
        assert "Tortang Itlog" in at.expander[1].label
        opts = gen.call_args.args[0]
        assert opts["ingredients"] == ["itlog"] and opts["equipment"] == ["stove"]
        assert put.called                                    # result cached
        next(t for t in at.text_input if t.label == "Change this recipe").set_value("for 6 people").run()
        at = click(at, "Update recipe")
        assert "6 people" in at.expander[1].label            # card itself changed


def test_cached_result_skips_ai():
    with patch("db.enabled", return_value=False), patch("db.cache_get", return_value=[RECIPE]), \
         patch("services.gemini.generate_recipes") as gen:
        at = new_app()
        at.multiselect[0].set_value(["itlog"]).run()
        at = click(at, "Generate recipes")
        assert not gen.called and "Tortang Itlog" in at.expander[1].label


def test_ai_failure_shows_samples():
    with patch("db.enabled", return_value=False), patch("db.cache_get", return_value=None), \
         patch("services.gemini.generate_recipes", side_effect=AIUnavailable("x")):
        at = new_app()
        at.multiselect[0].set_value(["itlog"]).run()
        at = click(at, "Generate recipes")
        assert len(at.error) == 1 and len(at.expander) >= 3


def test_cebuano_interface():
    with patch("db.enabled", return_value=False):
        at = new_app()
        at.selectbox[0].set_value("Cebuano").run()
        assert any(b.label == "Himoa ang mga resipe" for b in at.button)


def test_logged_in_can_save():
    with patch("db.enabled", return_value=True), patch("db.cache_get", return_value=[RECIPE]), \
         patch("db.add_history") as hist, patch("db.list_saved", return_value=[]), \
         patch("db.list_history", return_value=[]), patch("db.save_recipe", return_value="ok") as save:
        at = AppTest.from_file(APP, default_timeout=30)
        at.secrets["GEMINI_MODEL"] = "m"
        at.session_state["user"] = {"id": "u1", "email": "a@b.c"}
        at.run()
        at.multiselect[0].set_value(["itlog"]).run()
        at = click(at, "Generate recipes")
        assert hist.called
        at = click(at, "Save recipe")
        assert save.called and not at.exception


# ---------------- safety, quota, login refresh ----------------
def _peanut():
    return {**RECIPE, "name": "Peanut Sauce", "ingredients": [{"name": "peanuts", "amount": "1 cup"}]}


def test_allergen_filter_removes_unsafe_recipes():
    from services.models import Recipe, RecipeList
    from services.safety import filter_allergens, violates
    assert filter_allergens([RECIPE, _peanut()], ["peanut"]) == [RECIPE]
    assert filter_allergens([RECIPE], []) == [RECIPE]
    assert violates(_peanut(), ["peanuts"]) and violates(RECIPE, ["itlogs"])  # plural handled
    fake = RecipeList(recipes=[Recipe(**RECIPE), Recipe(**_peanut())])
    opts = dict(ingredients=["itlog"], minutes=30, servings=2, diet="None",
                allergies=["peanut"], equipment=["stove"], lang="English")
    with patch("services.gemini._run", return_value=fake):
        assert [r["name"] for r in gemini.generate_recipes(opts)] == [RECIPE["name"]]


def test_refine_rejects_allergen():
    from services.models import Recipe
    from services.safety import UnsafeResult
    with patch("services.gemini._run", return_value=Recipe(**_peanut())):
        try:
            gemini.refine_recipe(RECIPE, "add peanuts", "English", ["peanut"])
            assert False, "should raise"
        except UnsafeResult:
            pass


def test_no_safe_recipes_message():
    with patch("db.enabled", return_value=False), patch("db.cache_get", return_value=None), \
         patch("services.gemini.generate_recipes", return_value=[]):
        at = new_app()
        at.multiselect[0].set_value(["itlog"]).run()
        at = click(at, "Generate recipes")
        assert any("allergens" in w.value for w in at.warning)


def test_cooldown_blocks_fast_second_request():
    os.environ["AI_COOLDOWN_SECONDS"] = "60"
    try:
        with patch("db.enabled", return_value=False), patch("db.cache_get", return_value=None), \
             patch("services.gemini.generate_recipes", return_value=[RECIPE]) as gen:
            at = new_app()
            at.multiselect[0].set_value(["itlog"]).run()
            at = click(at, "Generate recipes")
            at = click(at, "Generate recipes")
            assert gen.call_count == 1 and any("wait" in w.value for w in at.warning)
    finally:
        os.environ["AI_COOLDOWN_SECONDS"] = "0"


def test_missing_keys_warning():
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert any("Setup needed" in w.value for w in at.warning)


def test_expired_login_is_refreshed_once():
    from unittest.mock import MagicMock
    from db import supabase_client as sc
    calls = []

    def fn():
        calls.append(1)
        if len(calls) == 1:
            raise Exception("JWT expired")
        return "ok"

    fake = MagicMock()
    with patch.object(sc, "_sb", return_value=fake):
        assert sc._user_call(fn) == "ok"
    assert fake.auth.refresh_session.called and len(calls) == 2


def test_download_text():
    from ui import components as ui
    txt = ui.recipe_text(RECIPE)
    assert RECIPE["name"] in txt and "Ingredients:" in txt
    assert ui.recipe_filename(RECIPE) == "tortang-itlog.txt"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
