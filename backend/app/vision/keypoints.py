"""MediaPipe Holistic keypoint extraction (report §5.1, Eq. 5.1).

x_t = [pose 33x4 | face 468x3 | left hand 21x3 | right hand 21x3] -> 132 + 1404 + 63 + 63 = 1662 values.
Missing parts are zero-filled. MediaPipe is an optional dependency (pip install mediapipe).

Live mode extracts the keypoints in the browser (MediaPipe Tasks for Web: HandLandmarker + PoseLandmarker)
and sends only the coordinates; `keypoints_from_browser` builds the same 1662-value vector from them.
The browser does not track the face mesh (for speed), so that block is zero-filled; pose landmarks 0-10
(nose, eyes, ears, mouth) still give the hands' position relative to the face.
"""
import numpy as np

POSE, FACE, HAND = 33, 468, 21
FEATURE_SIZE = POSE * 4 + FACE * 3 + HAND * 3 * 2  # 1662


def _flat(landmarks, n: int, with_visibility: bool) -> np.ndarray:
    width = 4 if with_visibility else 3
    if landmarks is None:
        return np.zeros(n * width, dtype=np.float32)
    pts = landmarks.landmark if hasattr(landmarks, "landmark") else landmarks
    if with_visibility:
        arr = [[p.x, p.y, p.z, getattr(p, "visibility", 0.0) or 0.0] for p in pts]
    else:
        arr = [[p.x, p.y, p.z] for p in pts]
    out = np.asarray(arr, dtype=np.float32).reshape(-1)
    if out.size != n * width:  # e.g. face mesh with iris landmarks (478) -> keep first 468
        out = np.resize(out[: n * width], n * width) if out.size > n * width else np.pad(out, (0, n * width - out.size))
    return out


def keypoints_from_results(results) -> np.ndarray:
    """Convert a MediaPipe Holistic result (legacy solutions API) into a 1662-d float32 vector."""
    vec = np.concatenate(
        [
            _flat(getattr(results, "pose_landmarks", None), POSE, True),
            _flat(getattr(results, "face_landmarks", None), FACE, False),
            _flat(getattr(results, "left_hand_landmarks", None), HAND, False),
            _flat(getattr(results, "right_hand_landmarks", None), HAND, False),
        ]
    )
    assert vec.shape == (FEATURE_SIZE,)
    return vec


class KeypointError(ValueError):
    pass


def _browser_part(values, n: int, width: int, name: str) -> tuple[np.ndarray, bool]:
    size = n * width
    if values is None:
        return np.zeros(size, dtype=np.float32), False
    if not isinstance(values, list) or len(values) != size:
        raise KeypointError(f"'{name}' must be null or a list of {size} numbers")
    try:
        arr = np.asarray(values, dtype=np.float32)
    except (TypeError, ValueError) as exc:
        raise KeypointError(f"'{name}' must contain only numbers") from exc
    if arr.shape != (size,) or not np.all(np.isfinite(arr)) or np.any(np.abs(arr) > 10):
        raise KeypointError(f"'{name}' contains invalid values")
    return arr, True


def keypoints_from_browser(msg: dict) -> tuple[np.ndarray, bool]:
    """{"pose": 33x4 | null, "left": 21x3 | null, "right": 21x3 | null, "face"?: 468x3} -> (1662 vector, hands visible)."""
    pose, _ = _browser_part(msg.get("pose"), POSE, 4, "pose")
    face, _ = _browser_part(msg.get("face"), FACE, 3, "face")
    left, has_left = _browser_part(msg.get("left"), HAND, 3, "left")
    right, has_right = _browser_part(msg.get("right"), HAND, 3, "right")
    return np.concatenate([pose, face, left, right]), has_left or has_right


class KeypointExtractor:
    """MediaPipe Holistic wrapper supporting both MediaPipe APIs.

    * mediapipe <= 0.10.x: legacy `mediapipe.solutions.holistic` (as used in Stage 2) - no model file needed.
    * mediapipe >= 1.0:    Tasks `HolisticLandmarker`, which needs the `holistic_landmarker.task` model file
                           (path given by `model_path` / MEDIAPIPE_HOLISTIC_MODEL).
    Raises ImportError if MediaPipe (or the required model file) is not available.
    """

    def __init__(self, model_path: str | None = None):
        import mediapipe as mp  # optional dependency

        self._mp = mp
        holistic_mod = getattr(getattr(mp, "solutions", None), "holistic", None)
        if holistic_mod is not None:
            self._mode = "legacy"
            self._holistic = holistic_mod.Holistic(min_detection_confidence=0.5, min_tracking_confidence=0.5)
            return
        import os

        if not model_path or not os.path.exists(model_path):
            raise ImportError(
                "MediaPipe >= 1.0 needs the HolisticLandmarker model file 'holistic_landmarker.task'; "
                f"set MEDIAPIPE_HOLISTIC_MODEL (currently: {model_path!r})"
            )
        from mediapipe.tasks.python import BaseOptions, vision

        options = vision.HolisticLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=model_path), running_mode=vision.RunningMode.IMAGE
        )
        self._mode = "tasks"
        self._holistic = vision.HolisticLandmarker.create_from_options(options)

    def extract(self, bgr_image: np.ndarray) -> np.ndarray:
        import cv2

        rgb = cv2.cvtColor(bgr_image, cv2.COLOR_BGR2RGB)
        if self._mode == "legacy":
            rgb.flags.writeable = False
            return keypoints_from_results(self._holistic.process(rgb))
        image = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb))
        return keypoints_from_results(self._holistic.detect(image))

    def close(self) -> None:
        self._holistic.close()
