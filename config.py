"""Reads settings from Streamlit Secrets first, then from environment variables / .env."""
import os
import streamlit as st
from dotenv import load_dotenv

load_dotenv()


def get(name, default=None):
    try:
        if name in st.secrets:
            return st.secrets[name]
    except Exception:
        pass
    return os.environ.get(name, default)
