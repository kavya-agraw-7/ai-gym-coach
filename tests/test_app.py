"""End-to-end UI flow using Streamlit's AppTest."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

MAIN = str(Path(__file__).resolve().parent.parent / "main.py")


@pytest.fixture
def app(temp_db, monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setattr("dotenv.load_dotenv", lambda *a, **k: False)
    # The WebRTC component needs a real browser session; AppTest has none
    monkeypatch.setattr("streamlit_webrtc.webrtc_streamer", lambda **kwargs: None)
    at = AppTest.from_file(MAIN, default_timeout=30)
    at.run()
    assert not at.exception
    return at


def login(at, name="kavya"):
    at.text_input[0].input(name)
    at.button[0].click()
    at.run()
    assert not at.exception


def test_login_rejects_empty_name(app):
    app.button[0].click()
    app.run()
    assert app.error[0].value == "Name cannot be empty."


def test_login_rejects_invalid_name(app):
    app.text_input[0].input("<script>")
    app.button[0].click()
    app.run()
    assert "letters" in app.error[0].value


def test_login_shows_planner_and_empty_history(app):
    login(app, "  kavya  ")
    assert app.session_state.username == "kavya"
    assert app.sidebar.selectbox[0].value == "Squats"
    assert any("No workouts yet" in i.value for i in app.info)
    assert any("Voice coaching is off" in c.value for c in app.sidebar.caption)


def test_start_and_end_workout(app, temp_db):
    login(app)
    app.sidebar.selectbox[0].select("Lunges")
    app.sidebar.number_input[0].set_value(2)
    app.sidebar.number_input[1].set_value(4)
    app.run()
    app.sidebar.button(key="start_session_button").click()
    app.run()
    assert not app.exception
    assert app.session_state.workout_started is True
    assert (app.session_state.exercise_type, app.session_state.target_sets, app.session_state.reps_per_set) == ("Lunges", 2, 4)
    assert app.sidebar.button(key="logout_button").disabled

    app.session_state.current_set_reps = 3
    app.sidebar.button(key="end_session_button").click()
    app.run()
    assert not app.exception
    assert app.session_state.workout_started is False

    rows = temp_db.get_users_exercises(app.session_state.user_id)
    assert [(r["exercise_name"], r["reps"], r["sets"]) for r in rows] == [("Lunges", 3, 0)]
    assert app.metric[0].value == "3"


def test_sign_out(app):
    login(app)
    app.sidebar.button(key="logout_button").click()
    app.run()
    assert "user_id" not in app.session_state
    assert app.text_input[0].label == "Your name"
