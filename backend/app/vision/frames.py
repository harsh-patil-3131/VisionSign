"""Decode base64 JPEG frames from the browser, optionally retain them, and re-encode for the VLM."""
import base64
import binascii
import os
import time

import cv2
import numpy as np

from app.core.config import get_settings


class FrameError(ValueError):
    pass


def decode_frame(data: str) -> np.ndarray:
    s = get_settings()
    if not isinstance(data, str) or not data:
        raise FrameError("Frame data is missing")
    if data.startswith("data:"):
        _, _, data = data.partition(",")
    if len(data) > s.max_frame_bytes * 4 // 3 + 4:
        raise FrameError("Frame is too large")
    try:
        raw = base64.b64decode(data, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise FrameError("Frame is not valid base64") from exc
    img = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
    if img is None or img.size == 0:
        raise FrameError("Frame is not a valid image")
    if s.retain_frames:
        _retain(raw)
    return img


def _retain(raw: bytes) -> None:
    folder = get_settings().frames_dir
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, f"{time.time_ns()}.jpg"), "wb") as f:
        f.write(raw)


def encode_jpeg_b64(img: np.ndarray, max_side: int | None = None, quality: int = 85) -> str:
    max_side = max_side or get_settings().vision_max_image_side
    h, w = img.shape[:2]
    scale = min(1.0, max_side / max(h, w))
    if scale < 1.0:
        img = cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        raise FrameError("Could not encode frame")
    return base64.b64encode(buf.tobytes()).decode("ascii")
