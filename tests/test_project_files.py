"""Guards against the file problems that broke the Streamlit Cloud deploy."""
import importlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

TEXT_FILES = sorted(
    p for pattern in ("**/*.py", "*.txt", ".gitignore", "static/*.css", ".streamlit/*.toml")
    for p in ROOT.glob(pattern)
    if ".venv" not in p.parts
)


@pytest.mark.parametrize("path", TEXT_FILES, ids=lambda p: str(p.relative_to(ROOT)))
def test_text_files_are_utf8(path):
    data = path.read_bytes()

    assert b"\x00" not in data, "file contains NUL bytes (probably saved as UTF-16)"
    assert not data.startswith((b"\xff\xfe", b"\xfe\xff")), "file has a UTF-16 byte-order mark"
    data.decode("utf-8")


def test_requirements_are_pinned():
    lines = [l.strip() for l in (ROOT / "requirements.txt").read_text().splitlines() if l.strip()]
    names = {l.split("==")[0].lower() for l in lines}

    assert all("==" in l for l in lines)
    assert {"streamlit", "streamlit-webrtc", "mediapipe", "groq", "gtts", "pandas", "python-dotenv"} <= names


def test_packages_txt_uses_portable_names():
    # OpenCV needs libGL and glib (libgthread-2.0.so.0). The glib library package is named
    # libglib2.0-0 or libglib2.0-0t64 depending on the Streamlit Cloud image, and the wrong one
    # fails the apt step. libglib2.0-bin has the same name everywhere and pulls in the right one.
    assert (ROOT / "packages.txt").read_text().split() == ["libgl1", "libglib2.0-bin"]


def test_pose_model_present():
    assert (ROOT / "ml_models" / "pose_landmarker_full.task").stat().st_size > 1_000_000


@pytest.mark.parametrize("module", [
    "core.base_exercise", "detectors.squat", "detectors.pushup", "detectors.biceps_curl",
    "detectors.shoulder_press", "detectors.lunges", "services.auth.login_wall",
    "services.coaching.llm", "services.coaching.tts", "services.coaching.voice_pipeline",
    "services.config.workout_config", "services.persistence.exercise_repository",
    "services.state.session_defaults", "services.tracking.metrics", "services.ui.style_loader",
    "services.vision.exercise_video_processor",
])
def test_module_imports(module):
    importlib.import_module(module)
