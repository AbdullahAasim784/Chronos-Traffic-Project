# Loads the stylesheets in Assets/styles.
import streamlit as st

from utils.config import STYLES_DIR


def load_css(*names, public=False):
    css = "\n".join((STYLES_DIR / name).read_text(encoding="utf-8") for name in names)
    marker = '<span class="ct-public-page"></span>' if public else ""
    st.markdown(f"<style>{css}</style>{marker}", unsafe_allow_html=True)