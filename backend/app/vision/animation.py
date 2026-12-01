"""VisionSign skeleton animation format ("visionsign-anim/1").

A lightweight, licence-free alternative to video: a list of keyframes giving the 2-D position, hand shape
and rotation of each hand on a 100 x 100 canvas (signer facing the viewer, so the signer's RIGHT hand
appears on the viewer's LEFT, x < 50). The browser player interpolates between keyframes.

    {
      "format": "visionsign-anim/1",
      "sign": "HELLO",
      "schematic": true,
      "note": "...",
      "keyframes": [
        {"t": 0.0, "right": {"x": 34, "y": 78, "shape": "flat", "rot": 0}, "left": null},
        ...
      ]
    }

Animations can be authored by hand (schematic) or converted from recorded MediaPipe keypoints
with `keypoints_to_animation` (see ml/keypoints_to_animation.py).
"""
import numpy as np

FORMAT = "visionsign-anim/1"
HAND_SHAPES = {
    "flat", "fist", "point", "o", "w", "x", "a", "bent", "thumb", "five", "c", "v", "y", "unknown",
}
MAX_KEYFRAMES = 600
MAX_DURATION = 30.0


class AnimationError(ValueError):
    pass


def _check_hand(hand, where: str) -> None:
    if hand is None:
        return
    if not isinstance(hand, dict):
        raise AnimationError(f"{where}: hand must be an object or null")
    for key in ("x", "y"):
        v = hand.get(key)
        if not isinstance(v, (int, float)) or not 0 <= v <= 100:
            raise AnimationError(f"{where}: '{key}' must be a number between 0 and 100")
    if hand.get("shape", "unknown") not in HAND_SHAPES:
        raise AnimationError(f"{where}: unknown hand shape '{hand.get('shape')}'")
    rot = hand.get("rot", 0)
    if not isinstance(rot, (int, float)) or not -360 <= rot <= 360:
        raise AnimationError(f"{where}: 'rot' must be between -360 and 360")


def validate_animation(data) -> dict:
    """Raise AnimationError if `data` is not a valid animation; return it otherwise."""
    if not isinstance(data, dict):
        raise AnimationError("Animation must be a JSON object")
    if data.get("format") != FORMAT:
        raise AnimationError(f"'format' must be '{FORMAT}'")
    frames = data.get("keyframes")
    if not isinstance(frames, list) or not 1 <= len(frames) <= MAX_KEYFRAMES:
        raise AnimationError(f"'keyframes' must be a list of 1-{MAX_KEYFRAMES} items")
    prev = -1.0
    for i, kf in enumerate(frames):
        where = f"keyframe {i}"
        if not isinstance(kf, dict):
            raise AnimationError(f"{where}: must be an object")
        t = kf.get("t")
        if not isinstance(t, (int, float)) or t < 0 or t > MAX_DURATION:
            raise AnimationError(f"{where}: 't' must be between 0 and {MAX_DURATION} seconds")
        if t <= prev:
            raise AnimationError(f"{where}: times must be strictly increasing")
        prev = float(t)
        _check_hand(kf.get("right"), where + " right")
        _check_hand(kf.get("left"), where + " left")
    return data


# MediaPipe Holistic pose landmark indices (person's left / right)
_L_SHOULDER, _R_SHOULDER, _L_WRIST, _R_WRIST = 11, 12, 15, 16


def keypoints_to_animation(seq: np.ndarray, fps: float = 5.0, sign: str = "") -> dict:
    """Convert a recorded (T, 1662) MediaPipe keypoint sequence into a visionsign-anim/1 animation.

    Positions are normalised so the shoulders sit at (36, 42) and (64, 42). The camera image is not
    mirrored, so the person's right wrist already appears on the viewer's left. Hand shapes are not
    classified ("unknown"); only hand positions are animated.
    """
    seq = np.asarray(seq, dtype=np.float32)
    if seq.ndim != 2 or seq.shape[1] != 1662 or seq.shape[0] < 1:
        raise AnimationError("Expected an array of shape (T, 1662)")
    if fps <= 0:
        raise AnimationError("fps must be positive")
    pose = seq[:, : 33 * 4].reshape(-1, 33, 4)
    frames = []
    for i, p in enumerate(pose):
        ls, rs = p[_L_SHOULDER, :2], p[_R_SHOULDER, :2]
        width = float(np.linalg.norm(ls - rs))
        if width < 1e-4:  # shoulders not detected in this frame
            continue
        center = (ls + rs) / 2
        scale = 28.0 / width

        def to_canvas(pt, visible):
            if not visible:
                return None
            x = 50 + (pt[0] - center[0]) * scale
            y = 42 + (pt[1] - center[1]) * scale
            return {"x": round(float(np.clip(x, 0, 100)), 2), "y": round(float(np.clip(y, 0, 100)), 2), "shape": "unknown", "rot": 0}

        frames.append(
            {
                "t": round(i / fps, 3),
                "right": to_canvas(p[_R_WRIST, :2], p[_R_WRIST, 3] > 0.5),
                "left": to_canvas(p[_L_WRIST, :2], p[_L_WRIST, 3] > 0.5),
            }
        )
    if not frames:
        raise AnimationError("No frames with visible shoulders")
    return validate_animation(
        {"format": FORMAT, "sign": sign, "schematic": False, "note": "Converted from recorded MediaPipe keypoints", "keyframes": frames}
    )
