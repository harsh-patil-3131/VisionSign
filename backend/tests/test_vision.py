"""Schema / parsing tests for the recognition layer, Stage 2 model interface and evaluation metrics."""
import asyncio
from types import SimpleNamespace

import numpy as np
import pytest

from app.pipeline.metrics import evaluate
from app.pipeline.sentence import rule_based
from app.vision.base import SignPrediction
from app.vision.keypoints import FEATURE_SIZE, keypoints_from_results
from app.vision.lstm_provider import LSTMProvider
from app.vision.parser import match_candidate, parse_confidence, parse_vision_response
from app.vision.sign_language_model import InvalidInput, SignLanguageModel

CANDIDATES = ["HELLO", "THANK YOU", "YES", "NO", "GOOD MORNING"]


@pytest.mark.parametrize(
    "text,label,conf",
    [
        ('{"sign": "HELLO", "confidence": 0.82}', "HELLO", 0.82),
        ('```json\n{"sign": "thank_you", "confidence": "91%"}\n```', "THANK YOU", 0.91),
        ('Sure! {"label": "Yes", "score": 75}', "YES", 0.75),
        ('{"sign": "good-morning", "confidence": 0.6}', "GOOD MORNING", 0.6),
        ("sign: NO, confidence: 0.7", "NO", 0.7),
    ],
)
def test_parser_valid_responses(text, label, conf):
    p = parse_vision_response(text, CANDIDATES)
    assert p.label == label
    assert p.confidence == pytest.approx(conf)


@pytest.mark.parametrize(
    "text",
    ['{"sign": "NONE", "confidence": 0.9}', '{"sign": "PIZZA", "confidence": 0.9}', "", "   ", "{not json", "I cannot tell."],
)
def test_parser_badly_formatted_or_unknown_gives_no_sign(text):
    p = parse_vision_response(text, CANDIDATES)
    assert p.label is None and p.confidence == 0.0 and p.status == "no_sign"


def test_parse_confidence_clamps_and_handles_garbage():
    assert parse_confidence(1.7) == pytest.approx(0.017)
    assert parse_confidence(250) == 1.0
    assert parse_confidence(-3) == 0.0
    assert parse_confidence("abc") == 0.0
    assert parse_confidence(None) == 0.0
    assert parse_confidence(float("nan")) == 0.0


def test_match_candidate_variants():
    assert match_candidate("THANKYOU", CANDIDATES) == "THANK YOU"
    assert match_candidate("The sign is hello.", CANDIDATES) == "HELLO"
    assert match_candidate("unknown", CANDIDATES) is None


def test_prediction_schema():
    d = SignPrediction("HELLO", 0.81234, top_k=[("HELLO", 0.81234)]).to_dict()
    assert set(d) == {"label", "confidence", "top_k", "status", "detail"}
    assert d["confidence"] == 0.8123 and d["top_k"][0] == {"label": "HELLO", "confidence": 0.8123}


def test_sign_language_model_validates_input(tmp_path):
    m = SignLanguageModel(str(tmp_path / "missing.onnx"), str(tmp_path / "labels.json"))
    assert m.is_mock
    with pytest.raises(InvalidInput):
        m.predict(np.zeros((29, 1662), dtype=np.float32))
    with pytest.raises(InvalidInput):
        m.predict(np.zeros((30, 1662), dtype=np.float64))
    seq = np.random.default_rng(0).random((30, 1662), dtype=np.float32)
    top = m.predict_top_k(seq, k=3)
    assert len(top) == 3 and top[0][1] >= top[1][1] >= top[2][1]
    assert m.predict(seq) == m.predict(seq)  # deterministic
    assert abs(sum(c for _, c in m.predict_top_k(seq, k=len(m.labels))) - 1.0) < 1e-6


def test_keypoint_vector_is_1662_and_zero_fills_missing_parts():
    lm = lambda n: SimpleNamespace(landmark=[SimpleNamespace(x=0.1, y=0.2, z=0.3, visibility=0.9)] * n)  # noqa: E731
    vec = keypoints_from_results(SimpleNamespace(pose_landmarks=lm(33), face_landmarks=None, left_hand_landmarks=lm(21), right_hand_landmarks=None))
    assert vec.shape == (FEATURE_SIZE,) == (1662,)
    assert vec.dtype == np.float32
    assert np.all(vec[132 : 132 + 1404] == 0)  # face missing
    assert np.all(vec[-63:] == 0)  # right hand missing
    assert vec[3] == pytest.approx(0.9)  # pose visibility kept


def test_lstm_stream_buffers_30_frames(tmp_path):
    model = SignLanguageModel(str(tmp_path / "x.onnx"), str(tmp_path / "l.json"))
    provider = LSTMProvider(model=model)
    stream = provider.open_stream(model.labels)
    stream.extractor = SimpleNamespace(extract=lambda img: np.full(1662, 0.5, dtype=np.float32))

    async def run():
        out = []
        for _ in range(30):
            out.append(await stream.predict(np.zeros((8, 8, 3), dtype=np.uint8)))
        return out

    preds = asyncio.run(run())
    assert all(p.status == "buffering" for p in preds[:29])
    assert preds[29].label in model.labels and preds[29].status == "ok"


def test_metrics_precision_recall_f1_and_confusion():
    y_true = ["A", "A", "B", "B", "B", "C"]
    y_pred = ["A", "B", "B", "B", "A", None]
    r = evaluate(y_true, y_pred, labels=["A", "B", "C"])
    assert r.accuracy == pytest.approx(3 / 6, abs=1e-4)
    a = next(c for c in r.per_class if c.label == "A")
    b = next(c for c in r.per_class if c.label == "B")
    assert a.precision == pytest.approx(0.5) and a.recall == pytest.approx(0.5)
    assert b.precision == pytest.approx(2 / 3, abs=1e-4) and b.recall == pytest.approx(2 / 3, abs=1e-4)
    assert r.labels[-1] == "<none>"
    assert r.confusion.sum() == 6 and r.confusion[2, 3] == 1  # C predicted as <none>
    assert "Confusion matrix" in r.to_markdown()
    with pytest.raises(ValueError):
        evaluate(["A"], [])


def test_rule_based_sentence_fallback():
    assert rule_based(["HELLO", "FRIEND"]) == "Hello friend."
    assert rule_based([]) == ""


def test_lstm_provider_reports_unavailable_without_mediapipe(tmp_path, monkeypatch):
    """If MediaPipe (or its model file) is missing, the provider raises ProviderUnavailable (sent to the client as an error event)."""
    from app.vision import ProviderUnavailable
    from app.vision import lstm_provider

    def boom(*_a, **_k):
        raise ImportError("mediapipe not installed")

    monkeypatch.setattr(lstm_provider, "KeypointExtractor", boom)
    model = SignLanguageModel(str(tmp_path / "x.onnx"), str(tmp_path / "l.json"))
    stream = LSTMProvider(model=model).open_stream(model.labels)
    with pytest.raises(ProviderUnavailable):
        asyncio.run(stream.predict(np.zeros((8, 8, 3), dtype=np.uint8)))
    # Live mode extracts keypoints in the browser, so health depends only on the trained model.
    health = asyncio.run(LSTMProvider(model=model).health_check())
    assert health["status"] == "degraded" and "onnx" in health["detail"].lower() and health["input"] == "keypoints"
