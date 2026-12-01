"""Check that Ollama is ready for VisionSign, step by step.

    python -m scripts.check_ollama            # connection + models
    python -m scripts.check_ollama --infer    # also time one real llava and llama3.2 call

Uses the same settings (.env) and the same code as the backend.
"""
import asyncio
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import httpx  # noqa: E402
import numpy as np  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.pipeline.sentence import SentenceModel  # noqa: E402
from app.vision.ollama_provider import OllamaVisionProvider, model_present  # noqa: E402

OK, FAIL = "[ OK ]", "[FAIL]"


async def main(infer: bool) -> int:
    s = get_settings()
    print(f"OLLAMA_URL           = {s.ollama_url}")
    print(f"VISION_PROVIDER      = {s.vision_provider}")
    print(f"vision / text models = {s.ollama_vision_model} / {s.ollama_text_model}\n")
    problems = 0
    async with httpx.AsyncClient(timeout=s.ollama_timeout_seconds) as client:
        try:
            r = await client.get(f"{s.ollama_url}/api/tags", timeout=5)
            r.raise_for_status()
            installed = [m["name"] for m in r.json().get("models", [])]
            print(f"{OK} Ollama is running ({len(installed)} models: {', '.join(installed) or 'none'})")
        except (httpx.HTTPError, ValueError) as exc:
            print(f"{FAIL} Cannot reach Ollama at {s.ollama_url}: {exc.__class__.__name__}")
            print("       -> Install Ollama from https://ollama.com/download and start the Ollama app,")
            print("          or run 'ollama serve' in a terminal. Then run this check again.")
            return 1
        for model in (s.ollama_vision_model, s.ollama_text_model):
            if model_present(model, installed):
                print(f"{OK} model '{model}' is pulled")
            else:
                problems += 1
                print(f"{FAIL} model '{model}' is missing -> run:  ollama pull {model}")
        if s.vision_provider != "ollama":
            problems += 1
            print(f"{FAIL} VISION_PROVIDER is '{s.vision_provider}' -> set VISION_PROVIDER=ollama in backend\\.env and restart the backend")
        else:
            print(f"{OK} VISION_PROVIDER=ollama")

        if infer and not problems:
            print("\nTiming one real call of each model (the first call loads the model and is slower)...")
            img = np.full((240, 320, 3), 200, dtype=np.uint8)
            t = time.perf_counter()
            pred = await OllamaVisionProvider(client=client).predict(img, candidates=["HELLO", "THANK YOU", "YES"])
            print(f"{OK} llava answered in {time.perf_counter() - t:.1f} s -> {pred.label or 'no sign'} ({pred.confidence:.2f})  (blank test image, so 'no sign' is fine)")
            t = time.perf_counter()
            tr = await SentenceModel(client=client).translate(["HELLO", "FRIEND"])
            status = OK if not tr.fallback else FAIL
            print(f"{status} {tr.model} answered in {time.perf_counter() - t:.1f} s -> \"{tr.text}\"")
            problems += int(tr.fallback)
    print("\nAll good - restart the backend and open the Translate page." if not problems else f"\n{problems} problem(s) to fix (see above).")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main("--infer" in sys.argv)))
