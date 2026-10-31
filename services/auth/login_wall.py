import re
import streamlit as st
from services.persistence.exercise_repository import get_or_create_user

USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_.\- ]{2,30}$")


def validate_username(username):
    cleaned = (username or "").strip()

    if not cleaned:
        return None, "Name cannot be empty."

    if not USERNAME_PATTERN.match(cleaned):
        return None, "Use 2-30 letters, numbers, spaces, dots, dashes or underscores."

    return cleaned, None


def render_login_wall():
    if st.session_state.get("user_id") is not None:
        return True

    st.markdown(
        """
        <div class="hero">
            <div class="hero-badge"><span class="pulse-dot"></span>AI-POWERED · REAL-TIME</div>
            <h1>Rep<span class="gradient-text">Sense</span></h1>
            <p>Your AI-powered gym trainer — live pose tracking, automatic rep counting and voice coaching, right in your browser.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.form("login_form", clear_on_submit=False):
        st.markdown("##### Sign in to track your progress")
        username = st.text_input("Your name", placeholder="e.g. kavya", max_chars=30)
        submit_button = st.form_submit_button("Let's go", type="primary", width="stretch")

    if submit_button:
        cleaned, error = validate_username(username)

        if error:
            st.error(error)
            return False

        user = get_or_create_user(cleaned)

        st.session_state["user_id"] = user["id"]
        st.session_state["username"] = user["username"]

        st.rerun()

    st.caption("🔒 Your camera feed is processed live and never stored. Only rep counts are saved.")

    return False
