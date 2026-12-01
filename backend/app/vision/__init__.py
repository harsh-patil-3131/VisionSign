"""Recognition provider selection.

The report (§4.5) specifies that the recognition model is chosen in this one place. The REST API,
WebSockets and UI only use `get_provider()` and never import a concrete provider.

Providers: "ollama" (Stage 3 MVP, llava), "lstm" (Stage 2 MediaPipe + LSTM/ONNX), "mock" (development).
Select with the VISION_PROVIDER environment variable, or replace the import below to plug in a new model.
"""
from functools import lru_cache

from app.core.config import get_settings
from app.vision.base import ProviderUnavailable, SignPrediction, SignRecognitionProvider


@lru_cache
def get_provider() -> SignRecognitionProvider:
    name = get_settings().vision_provider.lower()
    if name == "ollama":
        from app.vision.ollama_provider import OllamaVisionProvider

        return OllamaVisionProvider()
    if name == "lstm":
        from app.vision.lstm_provider import LSTMProvider

        return LSTMProvider()
    if name == "mock":
        from app.vision.mock_provider import MockProvider

        return MockProvider()
    raise ValueError(f"Unknown VISION_PROVIDER '{name}' (expected ollama | lstm | mock)")


__all__ = ["get_provider", "ProviderUnavailable", "SignPrediction", "SignRecognitionProvider"]
