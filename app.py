"""Unsay Lutuon? - AI Powered Filipino Recipe Generator from Available Home Ingredients.
Run:  streamlit run app.py"""
import copy
import hashlib
import json
import time

import streamlit as st

import config
import db
from services import gemini
from services.gemini import AIUnavailable
from services.safety import UnsafeResult
from services.samples import SAMPLE_RECIPES
from ui import components as ui
from ui.i18n import LANGS, t
from ui.styles import inject_css

st.set_page_config(page_title="Unsay Lutuon?", page_icon="🍳", layout="centered")
inject_css()
if not (config.get("GEMINI_API_KEY") and config.get("GEMINI_MODEL")):
    st.warning("Setup needed: add GEMINI_API_KEY and GEMINI_MODEL in .streamlit/secrets.toml (see README).")

COMMON = ["itlog", "kamatis", "sibuyas", "bawang", "sardinas", "hotdog", "corned beef", "manok",
          "baboy", "isda", "kanin", "repolyo", "kangkong", "talong", "patatas", "tokwa", "pasta",
          "gatas", "luya", "sili"]
DIET_EN = {"none": "None", "no_pork": "No pork", "no_seafood": "No seafood", "vegetarian": "Vegetarian"}
EQUIP = ["stove", "rice_cooker", "oven", "microwave", "air_fryer", "steamer"]
ss = st.session_state


def clean(values):
    out = []
    for v in values:
        v = v.strip().lower()[:40]
        if v and v not in out:
            out.append(v)
    return out[:20]


def cache_key(opts):
    norm = {**opts, "ingredients": sorted(opts["ingredients"]), "allergies": sorted(opts["allergies"]),
            "equipment": sorted(opts["equipment"])}
    return hashlib.sha256(json.dumps(norm, sort_keys=True).encode()).hexdigest()


def throttled() -> bool:
    """Protects the free AI quota: one AI request every few seconds per visitor."""
    wait = float(config.get("AI_COOLDOWN_SECONDS", 5))
    if time.time() - ss.get("last_ai", 0) < wait:
        st.warning(t("cooldown"))
        return True
    ss.last_ai = time.time()
    return False


def run_generate(opts):
    key, recipes = cache_key(opts), None
    recipes = db.cache_get(key)  # saved answer? then no AI call and no quota used
    if recipes is None:
        try:
            with st.spinner(t("spinner")):
                recipes = gemini.generate_recipes(opts)
            if recipes:
                db.cache_put(key, recipes)
        except AIUnavailable:
            st.error(t("ai_busy"))
            recipes, key = copy.deepcopy(SAMPLE_RECIPES), None
    if not recipes:
        st.warning(t("no_safe"))
        ss.recipes = []
        return
    if key and ss.get("user"):
        db.add_history(", ".join(opts["ingredients"]), recipes)
    ss.recipes, ss.chat, ss.open, ss.allergies = recipes, {}, None, opts["allergies"]


# ------------------------------------------------------------------ header
st.title("🍳 Unsay Lutuon?")
st.selectbox(t("language"), LANGS, key="lang")
if ss.get("toast"):
    st.toast(ss.pop("toast"))

tab_cook, tab_saved, tab_hist, tab_acc = st.tabs(
    [t("tab_cook"), t("tab_saved"), t("tab_history"), t("tab_account")])

# ------------------------------------------------------------------ cook
with tab_cook:
    st.caption(t("tagline"))

    with st.expander(t("scan_title")):  # runs before the "other" box so it can fill it in
        photo = st.file_uploader(t("scan_upload"), type=["png", "jpg", "jpeg"], key="photo")
        if photo and st.button(t("scan_btn")) and not throttled():
            try:
                found = gemini.scan_ingredients(*ui.prepare_image(photo))
                if found:
                    ss["extra"] = ", ".join(clean([*ss.get("extra", "").split(","), *found]))
                    st.success(t("scan_done") + ", ".join(found))
                else:
                    st.info(t("scan_none"))
            except AIUnavailable:
                st.error(t("ai_busy_short"))

    picked = st.multiselect(t("pick"), COMMON, key="picked")
    extra = st.text_input(t("other"), key="extra", placeholder="upo, tinapa")
    c1, c2 = st.columns(2)
    minutes = c1.select_slider(t("max_time"), options=[15, 30, 45, 60], value=30)
    servings = c2.number_input(t("servings"), min_value=1, max_value=12, value=2)
    diet = st.selectbox(t("diet"), list(DIET_EN), format_func=lambda k: t("diet_" + k))
    allergies_raw = st.text_input(t("allergies"), placeholder="peanuts, hipon")
    equipment = st.multiselect(t("equipment"), EQUIP, default=["stove"], format_func=lambda k: t("eq_" + k))
    st.caption("🔒 " + t("privacy"))

    if st.button(t("generate"), type="primary", use_container_width=True):
        items = clean([*picked, *extra.split(",")])
        if not items:
            st.warning(t("add_one"))
        elif not throttled():
            run_generate(dict(
                ingredients=items, minutes=int(minutes), servings=int(servings), diet=DIET_EN[diet],
                allergies=clean(allergies_raw.split(",")),
                equipment=[e.replace("_", " ") for e in equipment] or ["stove"], lang=ss.lang))

    recipes = ss.get("recipes", [])
    if recipes:
        st.subheader(t("suggestions"))
        for i, r in enumerate(recipes):
            with st.expander(ui.recipe_label(r), expanded=(ss.get("open") == i)):
                ui.recipe_body(r)
                st.download_button(t("download"), ui.recipe_text(r), file_name=ui.recipe_filename(r),
                                   key=f"dl{i}")
                if ss.get("user"):
                    if st.button(t("save"), key=f"save{i}"):
                        msg = {"ok": "saved_ok", "dup": "already"}.get(db.save_recipe(r), "save_err")
                        st.toast(t(msg))
                else:
                    st.caption(t("login_needed"))

                change = st.text_input(t("refine"), key=f"chg{i}", placeholder=t("refine_ph"))
                if st.button(t("refine_btn"), key=f"upd{i}") and change.strip() and not throttled():
                    try:
                        with st.spinner(t("spinner")):
                            ss.recipes[i] = gemini.refine_recipe(
                                r, change.strip()[:200], ss.lang, ss.get("allergies", []))
                        ss.open = i
                        st.rerun()
                    except UnsafeResult:
                        st.error(t("unsafe_change"))
                    except AIUnavailable:
                        st.error(t("ai_busy_short"))

                history = ss.chat.setdefault(i, [])
                for m in history:
                    st.chat_message(m["role"]).write(m["content"])
                q = st.text_input(t("ask"), key=f"q{i}", placeholder=t("ask_ph"))
                if st.button(t("ask_btn"), key=f"ask{i}") and q.strip() and not throttled():
                    try:
                        with st.spinner(t("spinner")):
                            answer = gemini.answer_question(r, history, q.strip()[:300], ss.lang)
                        history += [{"role": "user", "content": q.strip()[:300]},
                                    {"role": "assistant", "content": answer}]
                        ss.open = i
                        st.rerun()
                    except AIUnavailable:
                        st.error(t("ai_busy_short"))
        st.info(t("disclaimer"))

# ------------------------------------------------------------------ saved
with tab_saved:
    if not ss.get("user"):
        st.info(t("login_needed"))
    else:
        rows = db.list_saved()
        if not rows:
            st.info(t("no_saved"))
        for row in rows:
            with st.expander(ui.recipe_label(row["recipe"])):
                ui.recipe_body(row["recipe"])
                st.download_button(t("download"), ui.recipe_text(row["recipe"]),
                                   file_name=ui.recipe_filename(row["recipe"]), key=f"dls{row['id']}")
                if st.button(t("remove"), key=f"rm{row['id']}"):
                    db.delete_saved(row["id"])
                    st.rerun()

# ------------------------------------------------------------------ history
with tab_hist:
    if not ss.get("user"):
        st.info(t("login_needed"))
    else:
        rows = db.list_history()
        if not rows:
            st.info(t("no_history"))
        for row in rows:
            with st.expander(f"{row['ingredients']}  ·  {row['created_at'][:10]}"):
                for r in row["recipes"]:
                    st.write(f"- {r['name']}")
                if st.button(t("open"), key=f"h{row['id']}"):
                    ss.recipes, ss.chat, ss.open = row["recipes"], {}, None
                    ss.toast = t("loaded")
                    st.rerun()

# ------------------------------------------------------------------ account
with tab_acc:
    if not db.enabled():
        st.info(t("no_db"))
    elif ss.get("user"):
        st.write(f"{t('logged_as')} **{ss.user['email']}**")
        if st.button(t("logout")):
            db.sign_out()
            st.rerun()
    else:
        mode = st.radio("mode", ["login", "signup"], horizontal=True,
                        format_func=lambda m: t(m), label_visibility="collapsed")
        with st.form("auth"):
            email = st.text_input(t("email"))
            password = st.text_input(t("password"), type="password")
            if st.form_submit_button(t(mode), use_container_width=True):
                if mode == "login":
                    if db.sign_in(email.strip(), password):
                        st.rerun()
                    st.error(t("login_failed"))
                else:
                    result = db.sign_up(email.strip(), password)
                    if result == "in":
                        st.rerun()
                    elif result == "confirm":
                        st.success(t("signup_confirm"))
                    else:
                        st.error(t("signup_failed"))
