"""Custom CSS: warm card look and phone friendly layout (about 360 to 430 px wide)."""
import streamlit as st

CSS = """
<style>
.block-container {max-width: 760px; padding-top: 2rem;}
.stApp h1 {color: #C2410C !important; font-size: 2.2rem !important; margin-bottom: 0;}
div[data-testid="stExpander"] {border: 1px solid #F3D5C0; border-radius: 14px; background: #FFFBF7;}
.stButton > button, .stFormSubmitButton > button {border-radius: 10px; min-height: 44px;}
.stTabs [data-baseweb="tab"] {font-weight: 600;}
@media (max-width: 640px) {
  .block-container {padding: 1rem 0.75rem 3rem 0.75rem;}
  .stApp h1 {font-size: 1.7rem !important;}
  .stButton > button, .stFormSubmitButton > button {width: 100%;}
}
</style>
"""


def inject_css():
    st.markdown(CSS, unsafe_allow_html=True)
