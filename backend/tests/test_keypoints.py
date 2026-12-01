"""Live keypoint input (browser MediaPipe -> /ws/asl, /ws/practice) and the training-data recorder API."""
import asyncio
import os

import numpy as np
import pytest

from app.core.config import get_settings
from app.vision.keypoints import FEATURE_SIZE, KeypointError, keypoints_from_browser
from app.vision.lstm_provider import LSTMProvider
from app.vision.sign_language_model import SignLanguageModel
from tests.test_admin import admin  # noqa: F401 - fixture
from tests.test_websockets import connect, until

POSE = [0.5] * 132
HAND = [0.4] * 63
WITH_HANDS = {"type": "keypoints", "pose": POSE, "left": None, "right": HAND}
NO_HANDS = {"type": "keypoints", "pose": POSE, "left": None, "right": None}


def test_keypoints_from_browser_builds_the_1662_vector():
    vec, hands = keypoints_from_browser({"pose": POSE, "left": HAND, "right": None})
    assert vec.shape == (FEATURE_SIZE,) and vec.dtype == np.float32 and hands
    assert np.allclose(vec[:132], 0.5)  # pose
    assert np.all(vec[132 : 132 + 1404] == 0)  # face block is zero-filled (not tracked in the browser)
    assert np.allclose(vec[1536:1599], 0.4) and np.all(vec[1599:] == 0)  # left hand, then empty right hand
    vec, hands = keypoints_from_browser({"pose": None, "left": None, "right": None})
    assert not hands and not vec.any()


@pytest.mark.parametrize(
    "bad",
    [{"pose": [0.1] * 10}, {"left": "x"}, {"right": ["a"] * 63}, {"right": [float("nan")] * 63}, {"left": [99.0] * 63}, {"pose": [[0.1]] * 132}],
)
def test_keypoints_from_browser_rejects_bad_input(bad):
    with pytest.raises(KeypointError):
        keypoints_from_browser(bad)


def test_ws_asl_ready_announces_keypoint_input(client, user):
    ws, conn, ready = connect(client, "/ws/asl", user["token"])
    assert ready["input"] == "keypoints"
    s = get_settings()
    assert ready["config"]["window"] == s.keypoint_smoother_window and ready["config"]["min_votes"] == s.keypoint_smoother_min_votes
    ws.__exit__(None, None, None)


def test_ws_asl_keypoints_only_recognise_with_hands_and_build_a_sequence(client, user):
    s = get_settings()
    every, need = s.keypoint_predict_every, s.keypoint_smoother_min_votes
    ws, conn, _ = connect(client, "/ws/asl", user["token"])
    for _ in range(every):  # no hands -> no sign
        conn.send_json(NO_HANDS)
    p = until(conn, "prediction")
    assert p["input"] == "keypoints" and p["raw"]["status"] == "no_sign" and p["sign"] is None
    for _ in range(every * need):
        conn.send_json(WITH_HANDS)
    seq = until(conn, "sequence_updated", limit=need + 2)
    assert seq["sequence"] == ["HELLO"]
    conn.send_json({"type": "keypoints", "pose": [1.0] * 5})
    assert until(conn, "error")["code"] == "invalid_keypoints"
    ws.__exit__(None, None, None)


def test_ws_practice_with_keypoints_completes_lesson(client, user):
    units = client.get("/api/units", headers=user["headers"]).json()
    lesson = client.get(f"/api/lessons/{units[0]['lessons'][0]['id']}", headers=user["headers"]).json()
    ws, conn, ready = connect(client, "/ws/practice", user["token"])
    assert ready["input"] == "keypoints"
    conn.send_json({"type": "keypoints", **WITH_HANDS})  # ignored: no check started yet
    conn.send_json({"type": "start", "sign_id": lesson["signs"][0]["id"], "mode": "lesson"})
    started = until(conn, "started")
    assert started["max_frames"] == get_settings().keypoint_practice_max_predictions
    s = get_settings()
    for _ in range(s.keypoint_predict_every * s.keypoint_smoother_min_votes):
        conn.send_json(WITH_HANDS)
    result = until(conn, "practice_result", limit=20)
    assert result["correct"] and result["predicted"] == "HELLO" and result["lesson_completed"]
    ws.__exit__(None, None, None)


def test_lstm_stream_keypoints_buffer_then_predict(tmp_path):
    model = SignLanguageModel(str(tmp_path / "missing.onnx"), str(tmp_path / "labels.json"))  # mock model
    stream = LSTMProvider(model=model).open_stream(model.labels)
    vec, _ = keypoints_from_browser({"pose": POSE, "left": None, "right": HAND})
    stream.push_keypoints(vec, False)
    assert asyncio.run(stream.predict_keypoints()).status == "no_sign"
    for _ in range(model.seq_len - 2):
        stream.push_keypoints(vec, True)
    assert asyncio.run(stream.predict_keypoints()).status == "buffering"
    stream.push_keypoints(vec, True)
    pred = asyncio.run(stream.predict_keypoints())
    assert pred.status == "ok" and pred.label in model.labels and len(pred.top_k) == 3


def _sequence(hands: int, total: int = 30) -> list[dict]:
    return [{"pose": POSE, "left": None, "right": HAND if i < hands else None} for i in range(total)]


def test_dataset_recorder_saves_sequences_for_training(client, admin, user):  # noqa: F811
    body = {"label": "hello", "split": "train", "signer": "s1", "frames": _sequence(30)}
    assert client.post("/api/admin/dataset/sequences", json=body, headers=user["headers"]).status_code == 403
    r = client.post("/api/admin/dataset/sequences", json=body, headers=admin["headers"])
    assert r.status_code == 201, r.text
    assert r.json() == {"file": "train/HELLO/s1_0.npy", "label": "HELLO", "split": "train", "hand_frames": 30, "count": 1}
    arr = np.load(os.path.join(get_settings().dataset_dir, "train", "HELLO", "s1_0.npy"))
    assert arr.shape == (30, FEATURE_SIZE) and arr.dtype == np.float32
    assert client.post("/api/admin/dataset/sequences", json=body, headers=admin["headers"]).json()["file"] == "train/HELLO/s1_1.npy"

    summary = client.get("/api/admin/dataset", headers=admin["headers"]).json()
    hello = next(x for x in summary["labels"] if x["label"] == "HELLO")
    assert (hello["train"], hello["test"], summary["total"], summary["feature_size"]) == (2, 0, 2, FEATURE_SIZE)
    assert len(summary["labels"]) == 15  # every recognition-supported sign

    r = client.delete("/api/admin/dataset/last", params={"label": "HELLO"}, headers=admin["headers"])
    assert r.status_code == 200 and r.json()["count"] == 1


@pytest.mark.parametrize(
    "change, code",
    [
        ({"frames": _sequence(10)}, "too_few_hands"),
        ({"frames": _sequence(30, total=12)}, "invalid_length"),
        ({"label": "PIZZA"}, "invalid_label"),
        ({"split": "valid"}, "invalid_split"),
        ({"signer": "../x"}, "invalid_signer"),
        ({"frames": [{"pose": [1] * 3}] * 30}, "invalid_keypoints"),
    ],
)
def test_dataset_recorder_rejects_bad_takes(client, admin, change, code):  # noqa: F811
    body = {"label": "HELLO", "split": "train", "signer": "s1", "frames": _sequence(30), **change}
    r = client.post("/api/admin/dataset/sequences", json=body, headers=admin["headers"])
    assert r.status_code == 400 and r.json()["error"] == code, r.text
