"""Parse free-form model output into (label, confidence). Handles badly formatted responses (report §6.1)."""
import json
import re

from app.vision.base import SignPrediction

_NONE_WORDS = {"none", "no_sign", "nosign", "no sign", "unknown", "null", "n/a", "nothing", ""}


def normalize_label(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[_\-]+", " ", str(text))).strip().upper()


def match_candidate(raw_label: str | None, candidates: list[str]) -> str | None:
    if raw_label is None:
        return None
    norm = normalize_label(raw_label)
    if norm.lower() in _NONE_WORDS:
        return None
    by_norm = {normalize_label(c): c for c in candidates}
    if norm in by_norm:
        return by_norm[norm]
    # tolerate e.g. "THANKYOU", "SIGN: HELLO", "HELLO."
    compact = re.sub(r"[^A-Z]", "", norm)
    for key, original in by_norm.items():
        if compact == re.sub(r"[^A-Z]", "", key):
            return original
    for key, original in sorted(by_norm.items(), key=lambda kv: -len(kv[0])):
        if re.search(rf"\b{re.escape(key)}\b", norm):
            return original
    return None


def parse_confidence(value) -> float:
    if value is None:
        return 0.0
    if isinstance(value, str):
        m = re.search(r"-?\d+(?:\.\d+)?", value)
        if not m:
            return 0.0
        pct = "%" in value
        value = float(m.group())
        if pct:
            value /= 100.0
    try:
        conf = float(value)
    except (TypeError, ValueError):
        return 0.0
    if conf != conf:  # NaN
        return 0.0
    if 1.0 < conf <= 100.0:  # percentage given as a number
        conf /= 100.0
    return max(0.0, min(1.0, conf))


def _extract_json(text: str) -> dict | None:
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE | re.MULTILINE)
    try:
        obj = json.loads(text)
        return obj if isinstance(obj, dict) else None
    except (json.JSONDecodeError, ValueError):
        pass
    m = re.search(r"\{.*?\}", text, flags=re.DOTALL)
    if m:
        try:
            obj = json.loads(m.group())
            return obj if isinstance(obj, dict) else None
        except (json.JSONDecodeError, ValueError):
            return None
    return None


def parse_vision_response(text: str | None, candidates: list[str]) -> SignPrediction:
    """Turn a VLM response into a SignPrediction restricted to the known candidate signs."""
    if not text or not text.strip():
        return SignPrediction(None, 0.0, status="no_sign", detail="empty response")
    obj = _extract_json(text)
    if obj is not None:
        raw = next((obj[k] for k in ("sign", "label", "prediction", "gesture") if k in obj), None)
        conf = parse_confidence(next((obj[k] for k in ("confidence", "score", "probability") if k in obj), None))
    else:
        m = re.search(r"(?:sign|label|prediction)\s*[:=]\s*\"?([A-Za-z _\-]+)\"?", text, flags=re.IGNORECASE)
        raw = m.group(1) if m else text
        c = re.search(r"confidence\s*[:=]\s*([0-9.]+\s*%?)", text, flags=re.IGNORECASE)
        conf = parse_confidence(c.group(1)) if c else 0.5
    label = match_candidate(raw if isinstance(raw, str) else None, candidates)
    if label is None:
        return SignPrediction(None, 0.0, status="no_sign", detail=f"unrecognised output: {str(raw)[:40]}")
    return SignPrediction(label, conf, top_k=[(label, conf)])
