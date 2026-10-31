import html
import os
import time
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from groq import Groq
from streamlit_webrtc import webrtc_streamer, WebRtcMode

from services.auth.login_wall import render_login_wall
from services.coaching.llm import LLMCoach
from services.coaching.tts import TextToSpeech
from services.coaching.voice_pipeline import VoicePipeline, autoplay_audio
from services.config.workout_config import EXERCISE_OPTIONS, EXERCISE_GUIDES
from services.persistence.exercise_repository import init_db, add_exercise, get_users_exercises
from services.state.session_defaults import initial_session_defaults
from services.tracking.metrics import sync_metrics_update
from services.ui.style_loader import load_css, inject_local_font, inject_webrtc_styles
from services.vision.exercise_video_processor import VideoProcessorClass

ROOT_DIR = Path(__file__).resolve().parent

load_dotenv(ROOT_DIR / ".env")

WEBRTC_KEY = "exercise-analysis"

# (label, session_state key, unit) shown in the live panel for each exercise
EXERCISE_METRICS = {
    "Squats": [("Knee Angle", "knee_angle", "°"), ("Back Angle", "back_angle", "°"), ("Depth", "depth_status", "")],
    "Push-ups": [("Elbow Angle", "elbow_angle", "°"), ("Body Alignment", "body_alignment", ""), ("Hips", "hip_status", "")],
    "Biceps Curls (Dumbbell)": [("Elbow Angle", "elbow_angle", "°"), ("Elbow Position", "shoulder_status", ""), ("Swing", "swing_status", "")],
    "Shoulder Press": [("Elbow Angle", "elbow_angle", "°"), ("Extension", "extension_status", ""), ("Back", "back_arch_status", "")],
    "Lunges": [("Front Knee", "front_knee_angle", "°"), ("Torso Angle", "torso_angle", "°"), ("Balance", "balance_status", "")],
}

PROGRESS_KEYS = ["reps", "sets_completed", "current_set_reps", "workout_completed",
                 "last_saved_sets_completed", "last_notified_workout_complete"]


def get_secret(name):
    value = os.environ.get(name)

    if value:
        return value

    try:
        return st.secrets.get(name)
    except Exception:
        # No secrets.toml present (normal for local runs that use .env)
        return None


def create_voice_pipeline():
    api_key = get_secret("GROQ_API_KEY")

    if not api_key:
        return None

    try:
        return VoicePipeline(LLMCoach(Groq(api_key=api_key)), TextToSpeech())
    except Exception:
        return None


def coach_event(event, exercise):
    pipeline = st.session_state.get("voice_pipeline")

    if not pipeline:
        return

    with st.spinner("Coach is thinking..."):
        result = pipeline.process_event(event=event, exercise=exercise, metrics={})

    if result:
        st.session_state.audio_to_play, st.session_state.coach_feedback = result


def format_duration(seconds):
    seconds = int(seconds or 0)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)

    if hours:
        return f"{hours}h {minutes:02d}m"

    return f"{minutes}m {seconds:02d}s"


def reset_progress():
    for key in PROGRESS_KEYS:
        st.session_state[key] = 0 if key not in ("workout_completed", "last_notified_workout_complete") else False

    st.session_state.celebrated = False
    st.session_state.pose_detected = True


def start_workout(exercise, sets, reps):
    reset_progress()

    st.session_state.exercise_type = exercise
    st.session_state.target_sets = int(sets)
    st.session_state.reps_per_set = int(reps)
    st.session_state.workout_started = True
    st.session_state.set_cycle_started_at = time.time()
    st.session_state.coach_feedback = None
    st.session_state.audio_to_play = None

    coach_event("workout_started", exercise)


def end_workout():
    exercise = st.session_state.get("exercise_type")
    leftover_reps = st.session_state.get("current_set_reps", 0)

    # Completed sets are saved as they happen; keep the reps of an unfinished set too
    if leftover_reps and not st.session_state.get("workout_completed"):
        elapsed = int(round(time.time() - st.session_state.get("set_cycle_started_at", time.time())))
        add_exercise(st.session_state.user_id, exercise, leftover_reps, 0, elapsed)

    st.session_state.workout_started = False

    coach_event("workout_completed", exercise)


def logout():
    for key in list(st.session_state.keys()):
        del st.session_state[key]


def render_coach_bubble():
    feedback = st.session_state.get("coach_feedback")

    if st.session_state.get("audio_to_play"):
        autoplay_audio(st.session_state.audio_to_play)

    if feedback:
        st.markdown(
            f"""
            <div class="coach-bubble">
                <div class="avatar">🤖</div>
                <div>
                    <div class="label">REPSENSE COACH</div>
                    <div class="text">{html.escape(feedback)}</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_sidebar(workout_started):
    with st.sidebar:
        st.title("🏋️ RepSense")
        st.caption(f"👤 Signed in as **{st.session_state.username}**")

        st.divider()

        if not workout_started:
            st.subheader("Plan your workout")

            plan_exercise = st.selectbox(
                "Exercise",
                options=EXERCISE_OPTIONS,
                key="plan_exercise",
                format_func=lambda name: f"{EXERCISE_GUIDES[name]['icon']}  {name}",
            )

            col1, col2 = st.columns(2)
            plan_sets = col1.number_input("Sets", min_value=1, max_value=20, key="plan_sets", step=1)
            plan_reps = col2.number_input("Reps / set", min_value=1, max_value=50, key="plan_reps", step=1)

            st.caption(f"Target: **{int(plan_sets) * int(plan_reps)} reps** in total")

            if st.button("▶  Start Workout", type="primary", width="stretch", key="start_session_button"):
                start_workout(plan_exercise, plan_sets, plan_reps)
                st.rerun()
        else:
            exercise = st.session_state.exercise_type
            sets_completed = st.session_state.sets_completed
            target_sets = st.session_state.target_sets

            st.subheader("Current workout")
            st.markdown(
                f"**{EXERCISE_GUIDES[exercise]['icon']} {exercise}**  \n"
                f"{target_sets} sets × {st.session_state.reps_per_set} reps"
            )
            st.progress(min(sets_completed / target_sets, 1.0), text=f"{sets_completed} / {target_sets} sets done")

            if st.button("⏹  End Workout", width="stretch", key="end_session_button"):
                end_workout()
                st.rerun()

        st.divider()

        if st.session_state.voice_pipeline:
            st.caption("🔊 Voice coaching is **on**. Keep your speakers up!")
        else:
            st.caption("🔇 Voice coaching is off. Add a `GROQ_API_KEY` secret to enable it.")

        if st.button("Sign out", width="stretch", key="logout_button", disabled=workout_started):
            logout()
            st.rerun()


def render_landing():
    st.markdown(
        """
        <div class="hero">
            <div class="hero-badge"><span class="pulse-dot"></span>AI-POWERED · REAL-TIME</div>
            <h1>Train smarter with your<br><span class="gradient-text">personal AI coach</span></h1>
            <p>Pose detection counts your reps and checks your form while a voice coach keeps you going.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    render_coach_bubble()

    steps = [
        ("Plan", "Pick an exercise, sets and reps in the sidebar."),
        ("Position", "Allow camera access and step back so your body is in frame."),
        ("Train", "Reps are counted automatically and the coach corrects your form."),
    ]

    for col, (index, (title, text)) in zip(st.columns(3), enumerate(steps, start=1)):
        col.markdown(
            f'<div class="card" style="animation-delay: {index * 0.09:.2f}s">'
            f'<div class="step-number">{index}</div><h4>{title}</h4><p>{text}</p></div>',
            unsafe_allow_html=True,
        )

    st.markdown("")

    exercise = st.session_state.get("plan_exercise", EXERCISE_OPTIONS[0])
    guide = EXERCISE_GUIDES[exercise]
    cues = "".join(f"<li>{cue}</li>" for cue in guide["cues"])

    st.markdown(
        f"""
        <div class="card">
            <h4>{guide['icon']} {exercise}: quick guide</h4>
            <p>📷 {guide['camera']}</p>
            <ul>{cues}</ul>
        </div>
        """,
        unsafe_allow_html=True,
    )


@st.fragment(run_every=0.5)
def render_live_panel():
    context = st.session_state.get(WEBRTC_KEY)

    if context is None or not st.session_state.get("workout_started"):
        return

    exercise = st.session_state.exercise_type
    previous_sets = st.session_state.get("sets_completed", 0)

    sync_metrics_update(context)

    if not context.state.playing:
        st.info("👆 Press **Start camera** above and allow camera access to begin tracking.")
    elif not st.session_state.get("pose_detected", True):
        st.markdown('<span class="status-pill waiting"><span class="pulse-dot"></span>Looking for you... step into the frame</span>', unsafe_allow_html=True)
    else:
        st.markdown('<span class="status-pill live"><span class="pulse-dot"></span>Tracking live</span>', unsafe_allow_html=True)

    target_sets = st.session_state.target_sets
    reps_per_set = st.session_state.reps_per_set
    total_target = target_sets * reps_per_set
    total_reps = st.session_state.reps

    st.progress(min(total_reps / total_target, 1.0) if total_target else 0.0,
                text=f"Workout progress: {min(total_reps, total_target)} / {total_target} reps")

    col1, col2, col3 = st.columns(3)
    col1.metric("Total Reps", total_reps)
    col2.metric("This Set", f"{st.session_state.current_set_reps} / {reps_per_set}")
    col3.metric("Sets Done", f"{st.session_state.sets_completed} / {target_sets}")

    form_cols = st.columns(3)

    for col, (label, key, unit) in zip(form_cols, EXERCISE_METRICS.get(exercise, [])):
        col.metric(label, f"{st.session_state.get(key, 'N/A')}{unit}")

    render_coach_bubble()

    if st.session_state.sets_completed > previous_sets:
        st.toast(f"✅ Set {st.session_state.sets_completed} complete!")

    if st.session_state.get("workout_completed") and not st.session_state.get("celebrated"):
        st.session_state.celebrated = True
        st.balloons()
        st.success("🎉 Workout complete! Press **End Workout** in the sidebar when you're done.")

    # A set was saved, so refresh the whole page to update the sidebar and history
    if st.session_state.sets_completed > previous_sets:
        st.rerun(scope="app")


def render_workout():
    exercise = st.session_state.exercise_type
    guide = EXERCISE_GUIDES[exercise]

    st.markdown(f"## {guide['icon']} {exercise}")
    st.caption(f"📷 {guide['camera']}")

    webrtc_streamer(
        key=WEBRTC_KEY,
        mode=WebRtcMode.SENDRECV,
        video_processor_factory=lambda: VideoProcessorClass(exercise),
        media_stream_constraints={
            "video": {"width": {"ideal": 640}, "height": {"ideal": 480}},
            "audio": False,
        },
        async_processing=True,
        translations={"start": "Start camera", "stop": "Stop camera"},
    )

    inject_webrtc_styles()

    render_live_panel()


def render_history(user_id):
    st.markdown("### 📈 Your progress")

    rows = get_users_exercises(user_id)

    if not rows:
        st.info("No workouts yet. Finish your first set and it will show up here.")
        return

    df = pd.DataFrame([dict(row) for row in rows])
    df["Date"] = pd.to_datetime(df["created_at"]).dt.date

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Reps", int(df["reps"].sum()))
    col2.metric("Total Sets", int(df["sets"].sum()))
    col3.metric("Active Days", df["Date"].nunique())
    col4.metric("Time Trained", format_duration(df["time"].sum()))

    daily = df.groupby("Date", as_index=False)["reps"].sum().rename(columns={"reps": "Reps"})
    daily["Date"] = pd.to_datetime(daily["Date"])

    st.markdown("##### Reps per day")
    st.bar_chart(daily, x="Date", y="Reps", color="#6E7FF3", height=220, x_label="", y_label="Reps")

    table = (
        df.groupby(["Date", "exercise_name"], as_index=False)
        .agg(Reps=("reps", "sum"), Sets=("sets", "sum"), Time=("time", "sum"))
        .rename(columns={"exercise_name": "Exercise"})
        .sort_values(["Date", "Exercise"], ascending=[False, True])
    )
    table["Time"] = table["Time"].map(format_duration)

    st.markdown("##### Workout log")
    st.dataframe(table, hide_index=True, width="stretch")


def main():
    st.set_page_config(
        page_icon="🏋️",
        page_title="RepSense — AI Powered Gym Trainer",
        initial_sidebar_state="expanded",
        layout="centered",
    )

    load_css(str(ROOT_DIR / "static" / "style.css"))
    inject_local_font(str(ROOT_DIR / "static" / "AdobeClean.otf"), "AdobeClean")

    init_db()

    if not render_login_wall():
        return

    initial_session_defaults()

    if "voice_pipeline" not in st.session_state:
        st.session_state.voice_pipeline = create_voice_pipeline()

    workout_started = st.session_state.get("workout_started", False)

    render_sidebar(workout_started)

    if workout_started:
        render_workout()
    else:
        render_landing()

    st.divider()

    render_history(st.session_state.user_id)


if __name__ == "__main__":
    main()
