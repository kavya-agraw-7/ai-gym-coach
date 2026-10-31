from core.base_exercise import BaseExercise


class SquatDetector(BaseExercise):
    DOWN_THRESHOLD = 100
    UP_THRESHOLD = 160
    DEPTH_THRESHOLD = 90
    MIN_VISIBILITY = 0.7

    LEFT_HIP = 23
    LEFT_KNEE = 25
    LEFT_ANKLE = 27
    LEFT_SHOULDER = 11
    RIGHT_HIP = 24
    RIGHT_KNEE = 26
    RIGHT_ANKLE = 28
    RIGHT_SHOULDER = 12

    def __init__(self):
        super().__init__()
        self._deepest_angle = 180.0

    def reset(self) -> None:
        self.reps = 0
        self.stage = None
        self._deepest_angle = 180.0

    def process(self, landmarks) -> dict:
        left_vis = landmarks[self.LEFT_KNEE].visibility
        right_vis = landmarks[self.RIGHT_KNEE].visibility

        if left_vis >= right_vis:
            hip_idx = self.LEFT_HIP
            knee_idx = self.LEFT_KNEE
            ankle_idx = self.LEFT_ANKLE
            shoulder_idx = self.LEFT_SHOULDER
        else:
            hip_idx = self.RIGHT_HIP
            knee_idx = self.RIGHT_KNEE
            ankle_idx = self.RIGHT_ANKLE
            shoulder_idx = self.RIGHT_SHOULDER

        knee_angle = self.calculate_angle(
            self.get_point(landmarks, hip_idx),
            self.get_point(landmarks, knee_idx),
            self.get_point(landmarks, ankle_idx),
        )

        back_angle = self.calculate_angle(
            self.get_point(landmarks, shoulder_idx),
            self.get_point(landmarks, hip_idx),
            self.get_point(landmarks, knee_idx),
        )

        key_landmarks_visible = landmarks[hip_idx].visibility > self.MIN_VISIBILITY and landmarks[knee_idx].visibility > self.MIN_VISIBILITY and landmarks[ankle_idx].visibility > self.MIN_VISIBILITY

        if key_landmarks_visible:
            if knee_angle < self.DOWN_THRESHOLD:
                if self.stage != "down":
                    self._deepest_angle = knee_angle
                self.stage = "down"

            if self.stage == "down":
                self._deepest_angle = min(self._deepest_angle, knee_angle)

            if knee_angle > self.UP_THRESHOLD and self.stage == "down":
                self.stage = "up"
                self.reps += 1

        if not key_landmarks_visible:
            depth_status = "LEGS NOT VISIBLE"
        elif self.stage == "down":
            depth_status = "GOOD DEPTH" if self._deepest_angle <= self.DEPTH_THRESHOLD else "TOO HIGH"
        elif self.stage == "up":
            depth_status = "STANDING"
        else:
            depth_status = "READY"

        return {
            "reps": self.reps,
            "knee_angle": int(knee_angle),
            "back_angle": int(back_angle),
            "depth_status": depth_status,
        }
