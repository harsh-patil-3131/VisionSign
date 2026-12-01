"""Recognition provider interface (report §4.5).

Everything outside app/vision (REST API, WebSockets, UI) only sees SignRecognitionProvider and
SignPrediction, so the recognition model can be replaced without touching the rest of the system.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

import numpy as np


@dataclass
class SignPrediction:
    """One per-frame prediction. label=None means no sign was detected.

    NOTE: `confidence` is the provider's own score; for the Ollama VLM it is NOT a calibrated probability.
    """

    label: str | None
    confidence: float
    top_k: list[tuple[str, float]] = field(default_factory=list)
    status: str = "ok"  # ok | no_sign | buffering | error
    detail: str | None = None

    def to_dict(self) -> dict:
        return {
            "label": self.label,
            "confidence": round(float(self.confidence), 4),
            "top_k": [{"label": lbl, "confidence": round(float(c), 4)} for lbl, c in self.top_k],
            "status": self.status,
            "detail": self.detail,
        }


class ProviderUnavailable(Exception):
    """Raised when the backing model/service cannot be reached."""


class RecognitionStream:
    """Per-connection recognition state. Stateless providers simply forward to provider.predict()."""

    def __init__(self, provider: "SignRecognitionProvider", candidates: list[str]):
        self.provider = provider
        self.candidates = candidates

    async def predict(self, image: np.ndarray) -> SignPrediction:
        return await self.provider.predict(image, candidates=self.candidates)

    def push_keypoints(self, vec: np.ndarray, hands_visible: bool) -> None:
        """Add one live keypoint frame (1662 values). Image-based providers do not accept keypoints."""
        raise ProviderUnavailable(f"The '{self.provider.name}' recogniser analyses camera images, not keypoints")

    async def predict_keypoints(self) -> SignPrediction:
        """Predict from the keypoint frames pushed so far."""
        raise ProviderUnavailable(f"The '{self.provider.name}' recogniser analyses camera images, not keypoints")

    def reset(self) -> None:  # pragma: no cover - default no state
        pass


class SignRecognitionProvider(ABC):
    name: str = "base"
    description: str = ""
    # What the browser should send: "frames" (JPEG images, e.g. Ollama llava) or "keypoints"
    # (MediaPipe coordinates extracted in the browser, ~30 FPS - the real-time path).
    input_mode: str = "frames"

    @abstractmethod
    async def predict(self, image: np.ndarray, candidates: list[str] | None = None) -> SignPrediction:
        """Predict the sign in a single BGR image."""

    @abstractmethod
    async def health_check(self) -> dict:
        """Return {"status": "ok"|"degraded"|"down", ...details}."""

    def open_stream(self, candidates: list[str], target: str | None = None) -> RecognitionStream:
        """Sequence models (e.g. the Stage 2 LSTM) override this to keep a frame buffer.

        `target` is the sign the learner is asked to perform. Real providers MUST ignore it;
        only the mock simulator uses it so practice mode can be demonstrated without a model.
        """
        return RecognitionStream(self, candidates)
