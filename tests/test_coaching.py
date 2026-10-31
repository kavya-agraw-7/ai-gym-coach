from types import SimpleNamespace

from services.coaching.llm import LLMCoach
from services.coaching.voice_pipeline import VoicePipeline


class FakeLLM:
    def __init__(self, fail=False):
        self.calls = []
        self.fail = fail

    def give_feedback(self, event, issue):
        if self.fail:
            raise ConnectionError("network down")
        self.calls.append((event, issue))
        return f"cue for {event}"


class FakeTTS:
    def __init__(self, fail=False):
        self.fail = fail

    def speak(self, text):
        if self.fail:
            raise RuntimeError("tts down")
        return b"mp3"


def test_major_events_always_speak():
    pipeline = VoicePipeline(FakeLLM(), FakeTTS())
    assert pipeline.process_event("workout_started", "Squats", {}) == (b"mp3", "cue for workout_started")
    assert pipeline.process_event("set_completed", "Squats", {}) is not None


def test_form_check_without_issue_is_silent():
    llm = FakeLLM()
    assert VoicePipeline(llm, FakeTTS()).process_event("ongoing_form_check", "Squats", {"depth_status": "GOOD DEPTH"}) is None
    assert llm.calls == []


def test_form_issue_is_throttled():
    llm = FakeLLM()
    pipeline = VoicePipeline(llm, FakeTTS())
    metrics = {"hip_status": "SAGGING"}
    assert pipeline.process_event("ongoing_form_check", "Push-ups", metrics) is not None
    assert pipeline.process_event("ongoing_form_check", "Push-ups", metrics) is None
    assert "sagging" in llm.calls[0][1]


def test_llm_failure_does_not_raise():
    assert VoicePipeline(FakeLLM(fail=True), FakeTTS()).process_event("workout_started", "Squats", {}) is None


def test_tts_failure_still_returns_text():
    assert VoicePipeline(FakeLLM(), FakeTTS(fail=True)).process_event("workout_started", "Squats", {}) == (None, "cue for workout_started")


def test_llm_coach_keeps_short_history():
    class Client:
        def __init__(self):
            self.chat = SimpleNamespace(completions=self)
            self.last_messages = None

        def create(self, **kwargs):
            self.last_messages = kwargs["messages"]
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=" Go! "))])

    client = Client()
    coach = LLMCoach(client)

    for _ in range(12):
        assert coach.give_feedback("set_completed", None) == "Go!"

    assert len(coach.history) == 10
    assert client.last_messages[0]["role"] == "system"
    assert [m["role"] for m in coach.history[:2]] == ["user", "assistant"]
