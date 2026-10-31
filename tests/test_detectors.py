import math

import pytest

from core.base_exercise import BaseExercise
from detectors.biceps_curl import BicepsCurlDetector
from detectors.lunges import LungesDetector
from detectors.pushup import PushUpDetector
from detectors.shoulder_press import ShoulderPressDetector
from detectors.squat import SquatDetector
from tests.conftest import make_landmarks


def joint(center, angle_deg, length=0.2):
    """Return (a, c) so that the angle a-center-c equals angle_deg."""
    cx, cy = center
    a = (cx, cy - length)
    rad = math.radians(angle_deg)
    c = (cx + length * math.sin(rad), cy - length * math.cos(rad))
    return a, c


class _Angle(BaseExercise):
    def process(self, landmarks):
        pass

    def reset(self):
        pass


@pytest.mark.parametrize("angle", [30, 90, 120, 179])
def test_calculate_angle(angle):
    a, c = joint((0.5, 0.5), angle)
    assert _Angle().calculate_angle(a, (0.5, 0.5), c) == pytest.approx(angle, abs=0.01)


def test_calculate_angle_degenerate_points():
    assert _Angle().calculate_angle((0, 0), (0, 0), (1, 1)) == 0.0


def leg_pose(knee_angle, side="left"):
    hip, knee, ankle = (23, 25, 27) if side == "left" else (24, 26, 28)
    a, c = joint((0.5, 0.6), knee_angle)
    return make_landmarks({hip: a, knee: (0.5, 0.6), ankle: c})


def lunge_pose(front_knee_angle):
    pose = leg_pose(front_knee_angle)
    back_hip, back_knee, back_ankle = (24, 26, 28)
    pose[back_hip].x, pose[back_hip].y = 0.6, 0.4
    pose[back_knee].x, pose[back_knee].y = 0.6, 0.6
    pose[back_ankle].x, pose[back_ankle].y = 0.6, 0.8
    return pose


def arm_pose(elbow_angle, side="left"):
    shoulder, elbow, wrist = (11, 13, 15) if side == "left" else (12, 14, 16)
    a, c = joint((0.5, 0.5), elbow_angle)
    return make_landmarks({shoulder: a, elbow: (0.5, 0.5), wrist: c})


def run(detector, poses):
    result = None
    for pose in poses:
        result = detector.process(pose)
    return result


class TestSquat:
    def test_counts_full_rep(self):
        result = run(SquatDetector(), [leg_pose(175), leg_pose(80), leg_pose(175)])
        assert result["reps"] == 1
        assert result["depth_status"] == "STANDING"

    def test_good_depth_stays_good_while_rising(self):
        d = SquatDetector()
        run(d, [leg_pose(175), leg_pose(80)])
        assert d.process(leg_pose(95))["depth_status"] == "GOOD DEPTH"

    def test_shallow_squat_flagged(self):
        result = run(SquatDetector(), [leg_pose(175), leg_pose(95)])
        assert result["depth_status"] == "TOO HIGH"
        assert result["reps"] == 0

    def test_returns_metrics_when_legs_hidden(self):
        result = SquatDetector().process(make_landmarks(visibility=0.1))
        assert result is not None
        assert result["depth_status"] == "LEGS NOT VISIBLE"
        assert result["reps"] == 0

    def test_reset(self):
        d = SquatDetector()
        run(d, [leg_pose(80), leg_pose(175)])
        d.reset()
        assert d.reps == 0 and d.stage is None


class TestPushUp:
    def test_counts_rep(self):
        result = run(PushUpDetector(), [arm_pose(170), arm_pose(70), arm_pose(170)])
        assert result["reps"] == 1

    def test_no_rep_without_full_lockout(self):
        assert run(PushUpDetector(), [arm_pose(70), arm_pose(140)])["reps"] == 0


class TestBicepsCurl:
    def test_counts_rep(self):
        result = run(BicepsCurlDetector(), [arm_pose(170), arm_pose(30), arm_pose(170)])
        assert result["reps"] == 1

    def test_uses_more_visible_arm(self):
        pose = arm_pose(30, side="right")
        pose[13].visibility = 0.1
        assert abs(BicepsCurlDetector().process(pose)["elbow_angle"] - 30) <= 1


class TestShoulderPress:
    def test_counts_rep(self):
        result = run(ShoulderPressDetector(), [arm_pose(80), arm_pose(170), arm_pose(80)])
        assert result["reps"] == 1

    @pytest.mark.parametrize("angle,status", [(170, "FULL EXTENSION"), (140, "NEARLY EXTENDED"),
                                              (100, "PRESSING"), (60, "START POSITION")])
    def test_extension_status(self, angle, status):
        assert ShoulderPressDetector().process(arm_pose(angle))["extension_status"] == status


class TestLunges:
    def test_counts_rep(self):
        result = run(LungesDetector(), [lunge_pose(175), lunge_pose(85), lunge_pose(175)])
        assert result["reps"] == 1

    def test_balance(self):
        assert LungesDetector().process(lunge_pose(175))["balance_status"] == "BALANCED"
