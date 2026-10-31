import numpy as np

from services.vision.exercise_video_processor import VideoProcessorClass


class FakeFrame:
    def __init__(self, image):
        self.image = image

    def to_ndarray(self, format):
        return self.image


def test_processor_handles_frame_without_person():
    processor = VideoProcessorClass("Lunges")
    assert processor.get_exercise() == "Lunges"

    out = processor.recv(FakeFrame(np.zeros((480, 640, 3), dtype=np.uint8)))

    assert out.to_ndarray(format="bgr24").shape == (480, 640, 3)
    assert processor.get_latest_metrics() == {"pose_detected": False}
