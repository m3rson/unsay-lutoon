"""Supabase: accounts (Auth), saved recipes, search history and the shared recipe cache.
One client per browser session so one user's login token is never shared with another."""
import streamlit as st
from supabase import create_client

import config


def enabled() -> bool:
    return bool(config.get("SUPABASE_URL") and config.get("SUPABASE_KEY"))


def _sb():
    if "sb" not in st.session_state:
        st.session_state.sb = create_client(config.get("SUPABASE_URL"), config.get("SUPABASE_KEY"))
    return st.session_state.sb


def _set_user(user):
    st.session_state.user = {"id": user.id, "email": user.email}


def sign_in(email, password) -> bool:
    try:
        res = _sb().auth.sign_in_with_password({"email": email, "password": password})
        _set_user(res.user)
        return True
    except Exception:
        return False


def sign_up(email, password) -> str:
    """Returns 'in' (logged in), 'confirm' (check email first) or 'error'."""
    try:
        res = _sb().auth.sign_up({"email": email, "password": password})
        if res.session and res.user:
            _set_user(res.user)
            return "in"
        return "confirm"
    except Exception:
        return "error"


def sign_out():
    try:
        _sb().auth.sign_out()
    except Exception:
        pass
    st.session_state.pop("user", None)
    st.session_state.pop("sb", None)


# ---- shared cache (no personal data) ----
def cache_get(key):
    if not enabled():
        return None
    try:
        res = _sb().table("recipe_cache").select("recipes").eq("cache_key", key).limit(1).execute()
        return res.data[0]["recipes"] if res.data else None
    except Exception:
        return None


def cache_put(key, recipes):
    if not enabled():
        return
    try:
        _sb().table("recipe_cache").upsert({"cache_key": key, "recipes": recipes}).execute()
    except Exception:
        pass


# ---- per user data (protected by Row Level Security) ----
def _user_call(fn):
    """Run a call for the logged in user. If the login token expired, refresh it once."""
    try:
        return fn()
    except Exception as e:
        if "jwt" in str(e).lower():
            _sb().auth.refresh_session()
            return fn()
        raise


def save_recipe(recipe) -> str:
    try:
        uid = st.session_state.user["id"]
        _user_call(lambda: _sb().table("saved_recipes").insert(
            {"user_id": uid, "name": recipe["name"], "recipe": recipe}).execute())
        return "ok"
    except Exception as e:
        return "dup" if "23505" in str(e) or "duplicate" in str(e).lower() else "error"


def list_saved():
    try:
        return _user_call(lambda: _sb().table("saved_recipes").select("*")
                          .order("created_at", desc=True).execute().data)
    except Exception:
        return []


def delete_saved(row_id):
    try:
        _user_call(lambda: _sb().table("saved_recipes").delete().eq("id", row_id).execute())
    except Exception:
        pass


def add_history(ingredients, recipes):
    try:
        uid = st.session_state.user["id"]
        _user_call(lambda: _sb().table("search_history").insert(
            {"user_id": uid, "ingredients": ingredients, "recipes": recipes}).execute())
    except Exception:
        pass


def list_history(limit=20):
    try:
        return _user_call(lambda: _sb().table("search_history").select("*")
                          .order("created_at", desc=True).limit(limit).execute().data)
    except Exception:
        return []
