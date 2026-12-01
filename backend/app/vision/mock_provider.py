"""Mock provider for development and automated tests when no model is available.

It does NOT look at the image. It cycles deterministically through the candidate signs, holding each
for `hold` frames, so the smoother / sequence / translation pipeline can be demonstrated end to end.
The UI clearly labels this mode as simulated.

With live keypoints the mock only "recognises" while a hand is visible: raise your hands and a sign is
simulated (held for `kp_hold` predictions); lower them and the next raise simulates the next sign. The hand
tracking and the skeleton overlay are real; only the sign label is simulated.
"""
import numpy as np

from app.vision.base import RecognitionStream, SignPrediction, SignRecognitionProvider


class _MockStream(RecognitionStream):
    def __init__(self, provider: "MockProvider", candidates: list[str]):
        super().__init__(provider, candidates)
        self.frame = 0
        self.kp_index = 0
        self.kp_count = 0
        self.hands_visible = False
        self.absent = 0

    async def predict(self, image: np.ndarray) -> SignPrediction:
        p: MockProvider = self.provider  # type: ignore[assignment]
        if not self.candidates:
            return SignPrediction(None, 0.0, status="no_sign")
        idx = (self.frame // p.hold) % len(self.candidates)
        self.frame += 1
        label = self.candidates[idx]
        return SignPrediction(label, p.confidence, top_k=[(label, p.confidence)])

    def push_keypoints(self, vec: np.ndarray, hands_visible: bool) -> None:
        self.hands_visible = hands_visible

    async def predict_keypoints(self) -> SignPrediction:
        p: MockProvider = self.provider  # type: ignore[assignment]
        if not self.candidates:
            return SignPrediction(None, 0.0, status="no_sign")
        if not self.hands_visible:
            self.absent += 1
            if self.absent == p.kp_gap and self.kp_count:  # hands lowered: the next raise is a new sign
                self.kp_index += 1
                self.kp_count = 0
            return SignPrediction(None, 0.0, status="no_sign", detail="No hands detected")
        self.absent = 0
        label = self.candidates[self.kp_index % len(self.candidates)]
        self.kp_count += 1
        if self.kp_count >= p.kp_hold:
            self.kp_index += 1
            self.kp_count = 0
        return SignPrediction(label, p.confidence, top_k=[(label, p.confidence)])

    def reset(self) -> None:
        self.frame = 0
        self.kp_index = 0
        self.kp_count = 0
        self.absent = 0


class MockProvider(SignRecognitionProvider):
    name = "mock"
    description = "Mock Mode - simulated predictions for development and testing (no real recognition)"
    input_mode = "keypoints"

    def __init__(self, hold: int = 5, confidence: float = 0.8, kp_hold: int = 20, kp_gap: int = 5):
        self.hold = hold  # JPEG frames per simulated sign
        self.confidence = confidence
        self.kp_hold = kp_hold  # keypoint predictions per simulated sign (~1.3 s at 15 predictions/s)
        self.kp_gap = kp_gap  # predictions without hands before the next raise counts as a new sign

    async def predict(self, image: np.ndarray, candidates: list[str] | None = None) -> SignPrediction:
        if not candidates:
            return SignPrediction(None, 0.0, status="no_sign")
        return SignPrediction(candidates[0], self.confidence, top_k=[(candidates[0], self.confidence)])

    async def health_check(self) -> dict:
        return {"status": "ok", "detail": "Simulated predictions"}

    def open_stream(self, candidates: list[str], target: str | None = None) -> RecognitionStream:
        if target and target in candidates:  # simulate the learner signing the target first
            candidates = [target] + [c for c in candidates if c != target]
        return _MockStream(self, candidates)
