"""Stage 3 MVP recogniser: Ollama llava (general vision-language model, NOT trained on ASL)."""
import logging

import httpx
import numpy as np

from app.core.config import get_settings
from app.vision.base import ProviderUnavailable, SignPrediction, SignRecognitionProvider
from app.vision.frames import encode_jpeg_b64
from app.vision.parser import parse_vision_response

log = logging.getLogger("visionsign.vision.ollama")

PROMPT = """You are an American Sign Language (ASL) recognition assistant.
Look at the person's hands, hand shape, palm orientation and position relative to the face/body.
Decide which ONE of these ASL signs they are most likely making:
{candidates}
If the person is not clearly making one of these signs, answer NONE.
Respond ONLY with JSON in this exact form: {{"sign": "<one of the signs above or NONE>", "confidence": <number 0 to 1>}}"""


async def ollama_tags(client: httpx.AsyncClient, base_url: str) -> list[str]:
    r = await client.get(f"{base_url}/api/tags", timeout=5.0)
    r.raise_for_status()
    return [m.get("name", "") for m in r.json().get("models", [])]


def model_present(model: str, installed: list[str]) -> bool:
    want = model if ":" in model else f"{model}:latest"
    return any(n == model or n == want or n.split(":")[0] == model for n in installed)


class OllamaVisionProvider(SignRecognitionProvider):
    name = "ollama"
    description = "Ollama Vision Mode (llava) - general vision-language model, not trained on ASL"

    def __init__(self, client: httpx.AsyncClient | None = None):
        self.settings = get_settings()
        self._client = client

    @property
    def client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=self.settings.ollama_timeout_seconds)
        return self._client

    async def predict(self, image: np.ndarray, candidates: list[str] | None = None) -> SignPrediction:
        candidates = candidates or []
        payload = {
            "model": self.settings.ollama_vision_model,
            "prompt": PROMPT.format(candidates=", ".join(candidates)),
            "images": [encode_jpeg_b64(image)],
            "stream": False,
            "format": "json",
            "keep_alive": "30m",  # keep llava loaded between frames / during a demo
            "options": {"temperature": 0},
        }
        try:
            r = await self.client.post(f"{self.settings.ollama_url}/api/generate", json=payload)
            r.raise_for_status()
            text = r.json().get("response", "")
        except (httpx.HTTPError, ValueError) as exc:
            log.warning("Ollama vision request failed: %s", exc)
            raise ProviderUnavailable("The Ollama vision model is not reachable") from exc
        return parse_vision_response(text, candidates)

    async def health_check(self) -> dict:
        s = self.settings
        try:
            installed = await ollama_tags(self.client, s.ollama_url)
        except (httpx.HTTPError, ValueError):
            return {"status": "down", "detail": f"Ollama not reachable at {s.ollama_url}"}
        ok = model_present(s.ollama_vision_model, installed)
        return {
            "status": "ok" if ok else "degraded",
            "model": s.ollama_vision_model,
            "detail": None if ok else f"Model '{s.ollama_vision_model}' is not pulled (run: ollama pull {s.ollama_vision_model})",
        }
