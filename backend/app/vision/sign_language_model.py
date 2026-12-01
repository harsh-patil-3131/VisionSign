"""SignLanguageModel: Stage 2 sequence classifier interface (report §4.5, §5.1, §5.6).

Input: float32 array of shape (T=30, 1662) MediaPipe Holistic keypoints.
Loads an ONNX export of the LSTM if present; otherwise falls back to a mock model so the rest of the
system can be integrated and tested.
"""
import json
import logging
import os

import numpy as np

log = logging.getLogger("visionsign.vision.model")

DEFAULT_LABELS = ["HELLO", "THANK YOU", "YES"]  # the 3-sign Stage 2 dataset (labels.json overrides)


class InvalidInput(ValueError):
    pass


def softmax(z: np.ndarray) -> np.ndarray:
    z = z - np.max(z)
    e = np.exp(z)
    return e / e.sum()


class SignLanguageModel:
    def __init__(self, model_path: str, labels_path: str, seq_len: int = 30, features: int = 1662):
        self.seq_len = seq_len
        self.features = features
        self.labels = self._load_labels(labels_path)
        self.session = None
        self.is_mock = True
        if os.path.exists(model_path):
            try:
                import onnxruntime as ort

                self.session = ort.InferenceSession(model_path, providers=["CPUExecutionProvider"])
                self.input_name = self.session.get_inputs()[0].name
                self.is_mock = False
                log.info("Loaded ONNX sign model from %s", model_path)
            except Exception as exc:  # noqa: BLE001 - any load failure -> mock
                log.error("Could not load ONNX model %s (%s); using mock model", model_path, exc)
        else:
            log.warning("ONNX model %s not found; using mock model", model_path)

    @staticmethod
    def _load_labels(path: str) -> list[str]:
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                labels = json.load(f)
            if isinstance(labels, list) and labels and all(isinstance(x, str) for x in labels):
                return labels
        return list(DEFAULT_LABELS)

    def validate(self, seq: np.ndarray) -> np.ndarray:
        if not isinstance(seq, np.ndarray):
            raise InvalidInput("Input must be a numpy array")
        if seq.shape != (self.seq_len, self.features):
            raise InvalidInput(f"Expected shape ({self.seq_len}, {self.features}), got {seq.shape}")
        if seq.dtype != np.float32:
            raise InvalidInput(f"Expected float32, got {seq.dtype}")
        return seq

    def _scores(self, seq: np.ndarray) -> np.ndarray:
        self.validate(seq)
        if self.session is not None:
            out = self.session.run(None, {self.input_name: seq[np.newaxis, ...]})[0][0]
            out = np.asarray(out, dtype=np.float64)
            # accept either probabilities or logits from the exported graph
            return out if np.all(out >= 0) and abs(out.sum() - 1.0) < 1e-3 else softmax(out)
        # Mock: deterministic scores derived from the input so equal inputs give equal outputs
        logits = np.array([float(np.sum(seq[:, i :: len(self.labels)])) for i in range(len(self.labels))])
        return softmax(logits / (np.abs(logits).max() + 1e-6) * 3.0)

    def predict(self, seq: np.ndarray) -> tuple[str, float]:
        scores = self._scores(seq)
        i = int(np.argmax(scores))
        return self.labels[i], float(scores[i])

    def predict_top_k(self, seq: np.ndarray, k: int = 3) -> list[tuple[str, float]]:
        scores = self._scores(seq)
        order = np.argsort(scores)[::-1][:k]
        return [(self.labels[i], float(scores[i])) for i in order]
