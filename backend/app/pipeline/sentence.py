"""Sentence modelling (report §5.5): sign gloss sequence -> English sentence with Ollama llama3.2.

If the text model is unreachable, a simple rule-based join is returned and flagged `fallback=True`
so the UI can say so honestly.
"""
import logging
import re
from dataclasses import dataclass

import httpx

from app.core.config import get_settings

log = logging.getLogger("visionsign.sentence")

PROMPT = """Convert this sequence of American Sign Language glosses into ONE short, natural English sentence.
Use only the meaning of the given signs; do not add new facts, names or details.
Glosses (in signing order): {glosses}
Reply with the sentence only."""


@dataclass
class Translation:
    signs: list[str]
    text: str
    model: str
    fallback: bool


def rule_based(signs: list[str]) -> str:
    if not signs:
        return ""
    words = " ".join(s.lower() for s in signs)
    words = words[0].upper() + words[1:]
    return words + "."


def _clean(text: str) -> str:
    text = text.strip().strip('"').strip()
    text = re.sub(r"^(sentence|translation)\s*:\s*", "", text, flags=re.IGNORECASE)
    return text.splitlines()[0].strip() if text else text


class SentenceModel:
    def __init__(self, client: httpx.AsyncClient | None = None):
        self.settings = get_settings()
        self._client = client

    @property
    def client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=self.settings.ollama_timeout_seconds)
        return self._client

    async def translate(self, signs: list[str]) -> Translation:
        s = self.settings
        if not signs:
            return Translation([], "", s.ollama_text_model, False)
        payload = {
            "model": s.ollama_text_model,
            "prompt": PROMPT.format(glosses=" ".join(signs)),
            "stream": False,
            "keep_alive": "30m",
            "options": {"temperature": 0.2, "num_predict": 60},
        }
        try:
            r = await self.client.post(f"{s.ollama_url}/api/generate", json=payload)
            r.raise_for_status()
            text = _clean(r.json().get("response", ""))
            if text:
                return Translation(list(signs), text, s.ollama_text_model, False)
        except (httpx.HTTPError, ValueError) as exc:
            log.warning("Ollama text model unavailable: %s", exc)
        return Translation(list(signs), rule_based(signs), "rule-based", True)

    async def health_check(self) -> dict:
        from app.vision.ollama_provider import model_present, ollama_tags

        s = self.settings
        try:
            installed = await ollama_tags(self.client, s.ollama_url)
        except (httpx.HTTPError, ValueError):
            return {"status": "down", "model": s.ollama_text_model, "detail": "Ollama not reachable (rule-based fallback)"}
        ok = model_present(s.ollama_text_model, installed)
        return {
            "status": "ok" if ok else "degraded",
            "model": s.ollama_text_model,
            "detail": None if ok else f"Run: ollama pull {s.ollama_text_model}",
        }


_model: SentenceModel | None = None


def get_sentence_model() -> SentenceModel:
    global _model
    if _model is None:
        _model = SentenceModel()
    return _model
