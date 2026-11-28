"""Reusable UI pieces."""
import io
import re
import streamlit as st
from PIL import Image

from .i18n import t


def recipe_label(r: dict) -> str:
    return f"{r['name']}  ·  {r['cooking_time_minutes']} {t('min')}  ·  {r['difficulty']}"


def recipe_body(r: dict):
    st.write(r["description"])
    st.markdown(f"**{t('ingredients')}**")
    for ing in r["ingredients"]:
        st.write(f"- {ing['amount']} {ing['name']}")
    st.markdown(f"**{t('steps')}**")
    for n, step in enumerate(r["steps"], 1):
        st.write(f"{n}. {step}")
    if r.get("substitutes"):
        st.markdown(f"**{t('substitutes')}**")
        for s in r["substitutes"]:
            st.write(f"- {s}")
    if r.get("food_safety_note"):
        st.info(f"**{t('safety')}:** {r['food_safety_note']}")


def prepare_image(uploaded):
    """Shrink the photo before sending it to the AI (faster, smaller, saves quota)."""
    img = Image.open(uploaded).convert("RGB")
    img.thumbnail((1024, 1024))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=85)
    return buf.getvalue(), "image/jpeg"


def recipe_text(r: dict) -> str:
    lines = [r["name"], "", r["description"], "", f"{t('ingredients')}:"]
    lines += [f"- {i['amount']} {i['name']}" for i in r["ingredients"]]
    lines += ["", f"{t('steps')}:"] + [f"{n}. {s}" for n, s in enumerate(r["steps"], 1)]
    if r.get("substitutes"):
        lines += ["", f"{t('substitutes')}:"] + [f"- {s}" for s in r["substitutes"]]
    if r.get("food_safety_note"):
        lines += ["", f"{t('safety')}: {r['food_safety_note']}"]
    return "\n".join(lines)


def recipe_filename(r: dict) -> str:
    return (re.sub(r"[^a-z0-9]+", "-", r["name"].lower()).strip("-") or "recipe") + ".txt"
