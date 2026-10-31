from types import SimpleNamespace

import pytest
import streamlit as st

from services.tracking import metrics


class FakeProcessor:
    def __init__(self, latest):
        self.latest = latest

    def set_exercise(self, exercise):
        pass

    def get_latest_metrics(self):
        return self.latest


class FakeSessionState(dict):
    def __getattr__(self, key):
        return self.get(key)

    def __setattr__(self, key, value):
        self[key] = value


def context_for(latest, playing=True):
    return SimpleNamespace(state=SimpleNamespace(playing=playing), video_processor=FakeProcessor(latest))


@pytest.fixture
def session(monkeypatch):
    state = FakeSessionState(exercise_type="Squats", reps_per_set=5, target_sets=2, user_id=1,
                             last_saved_sets_completed=0, set_cycle_started_at=0.0, voice_pipeline=None)
    saved = []
    monkeypatch.setattr(st, "session_state", state)
    monkeypatch.setattr(metrics, "add_exercise", lambda *args: saved.append(args))
    return state, saved


def squat_metrics(reps):
    return {"reps": reps, "knee_angle": 170, "back_angle": 170, "depth_status": "STANDING", "pose_detected": True}


def test_updates_progress_and_saves_completed_set(session):
    state, saved = session
    metrics.sync_metrics_update(context_for(squat_metrics(7)))

    assert (state["reps"], state["sets_completed"], state["current_set_reps"]) == (7, 1, 2)
    assert len(saved) == 1 and saved[0][1:4] == ("Squats", 5, 1)

    metrics.sync_metrics_update(context_for(squat_metrics(8)))
    assert len(saved) == 1


def test_workout_completed(session):
    state, _ = session
    metrics.sync_metrics_update(context_for(squat_metrics(10)))
    assert state["workout_completed"] is True


def test_no_pose_keeps_previous_reps(session):
    state, _ = session
    metrics.sync_metrics_update(context_for(squat_metrics(3)))
    metrics.sync_metrics_update(context_for({"pose_detected": False}))
    assert state["reps"] == 3
    assert state["pose_detected"] is False


def test_pose_detected_with_voice_pipeline_does_not_crash(session):
    # Previously raised NameError: 'result' referenced before assignment
    state, _ = session
    state["voice_pipeline"] = SimpleNamespace(process_event=lambda **kwargs: None)
    metrics.sync_metrics_update(context_for(squat_metrics(1)))


def test_ignored_when_not_playing(session):
    state, saved = session
    metrics.sync_metrics_update(context_for(squat_metrics(7), playing=False))
    assert "reps" not in state and saved == []
