"""Stage 2 recogniser plugged into the provider interface (report §5.6).

Live (real-time) path: the browser extracts MediaPipe keypoints at ~30 FPS and sends only the coordinates
-> rolling buffer of T=30 -> SignLanguageModel (LSTM/ONNX, a few ms per prediction).
Legacy path: JPEG frames -> server-side MediaPipe (Python) -> the same buffer.
No prediction is made until 30 frames are buffered.
"""
import asyncio
from collections import deque

import numpy as np

from app.core.config import get_settings
from app.vision.base import ProviderUnavailable, RecognitionStream, SignPrediction, SignRecognitionProvider
from app.vision.keypoints import KeypointExtractor
from app.vision.sign_language_model import SignLanguageModel


class _LSTMStream(RecognitionStream):
    def __init__(self, provider: "LSTMProvider", candidates: list[str]):
        super().__init__(provider, candidates)
        self.buffer: deque[np.ndarray] = deque(maxlen=provider.model.seq_len)
        self.extractor: KeypointExtractor | None = None
        self.hands_visible = False

    async def predict(self, image: np.ndarray) -> SignPrediction:
        p: LSTMProvider = self.provider  # type: ignore[assignment]
        if self.extractor is None:
            try:
                self.extractor = KeypointExtractor(get_settings().mediapipe_holistic_model)
            except ImportError as exc:
                raise ProviderUnavailable(f"MediaPipe is not available: {exc}") from exc
        vec = await asyncio.to_thread(self.extractor.extract, image)
        self.buffer.append(vec)
        return await self._classify()

    def push_keypoints(self, vec: np.ndarray, hands_visible: bool) -> None:
        self.buffer.append(vec)
        self.hands_visible = hands_visible

    async def predict_keypoints(self) -> SignPrediction:
        if not self.hands_visible:
            return SignPrediction(None, 0.0, status="no_sign", detail="No hands detected")
        return await self._classify()

    async def _classify(self) -> SignPrediction:
        p: LSTMProvider = self.provider  # type: ignore[assignment]
        if len(self.buffer) < p.model.seq_len:
            return SignPrediction(None, 0.0, status="buffering", detail=f"{len(self.buffer)}/{p.model.seq_len} frames")
        seq = np.stack(self.buffer).astype(np.float32)
        top = await asyncio.to_thread(p.model.predict_top_k, seq, 3)
        label, conf = top[0]
        if self.candidates and label not in self.candidates:
            return SignPrediction(None, 0.0, top_k=top, status="no_sign", detail=f"{label} is not a known sign")
        return SignPrediction(label, conf, top_k=top)

    def reset(self) -> None:
        self.buffer.clear()
        self.hands_visible = False


class LSTMProvider(SignRecognitionProvider):
    name = "lstm"
    description = "Live keypoint mode - MediaPipe hand/pose tracking in the browser + trained LSTM recogniser"
    input_mode = "keypoints"

    def __init__(self, model: SignLanguageModel | None = None):
        s = get_settings()
        self.model = model or SignLanguageModel(
            s.lstm_model_path, s.lstm_labels_path, s.lstm_sequence_length, s.lstm_feature_size
        )

    async def predict(self, image: np.ndarray, candidates: list[str] | None = None) -> SignPrediction:
        # A single frame is not enough for a sequence model.
        return SignPrediction(None, 0.0, status="buffering", detail="use a stream: the LSTM needs 30 frames")

    def open_stream(self, candidates: list[str], target: str | None = None) -> RecognitionStream:
        return _LSTMStream(self, candidates)

    async def health_check(self) -> dict:
        # Live mode extracts keypoints in the browser, so only the trained model is required.
        # Server-side (Python) MediaPipe is needed only for the legacy JPEG-frame path.
        status = "degraded" if self.model.is_mock else "ok"
        detail = (
            "ONNX model file not found - using an untrained mock model. Record data (admin > Training data) "
            "and run ml/train_lstm.py" if self.model.is_mock else None
        )
        return {"status": status, "labels": self.model.labels, "input": self.input_mode, "detail": detail}
