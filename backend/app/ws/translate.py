"""Real-time translation WebSockets (report §4.5.1, Table 4.3).

/ws/asl        frames -> provider -> smoother -> sequence -> (manual or automatic at L=4) llama3.2 sentence
/ws/translate  sign tokens -> llama3.2 sentence

Client -> server (/ws/asl):
  {"type":"auth","token":...}            first message (or ?token=)
  {"type":"frame","data":"<base64 jpeg>"}            image input (e.g. Ollama llava)
  {"type":"keypoints","pose":[..],"left":[..]|null,"right":[..]|null}
                                         live input: MediaPipe coordinates from the browser (~30 FPS);
                                         the model runs on every KEYPOINT_PREDICT_EVERY-th frame
  {"type":"translate"}                   translate the current sequence now
  {"type":"reset"}                       clear sequence and smoother
  {"type":"config","auto_translate":bool}
  {"type":"ping"}
Server -> client:
  ready | prediction | sequence_updated | translation | translating | error | pong
`ready.input` tells the client which input the active recogniser expects ("frames" or "keypoints").
"""
import asyncio
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from starlette.concurrency import run_in_threadpool

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.pipeline.sentence import get_sentence_model
from app.pipeline.sequence import SequenceBuilder
from app.services import communication_service
from app.vision import ProviderUnavailable, SignPrediction, get_provider
from app.vision.frames import FrameError, decode_frame
from app.vision.keypoints import KeypointError, keypoints_from_browser
from app.ws.common import Connection, FrameSlot, authenticate, input_config, make_smoother, sign_labels

router = APIRouter()
log = logging.getLogger("visionsign.ws.asl")


def _save_history(user_id: int, signs: list[str], text: str, model: str, fallback: bool) -> None:
    with SessionLocal() as db:
        communication_service.record_sign_to_text(db, user_id, signs, text, model, fallback)


async def _send_translation(conn: Connection, signs: list[str], trigger: str, user_id: int | None = None) -> None:
    if not signs:
        await conn.error("empty_sequence", "There are no signs to translate yet")
        return
    await conn.send({"type": "translating", "signs": signs, "trigger": trigger})
    try:
        t = await get_sentence_model().translate(signs)
        await conn.send(
            {"type": "translation", "signs": t.signs, "text": t.text, "model": t.model, "fallback": t.fallback, "trigger": trigger}
        )
        if user_id is not None and t.text:
            await run_in_threadpool(_save_history, user_id, t.signs, t.text, t.model, t.fallback)
    except Exception:  # noqa: BLE001 - never leak internals to the client
        log.exception("Translation failed")
        await conn.error("translation_failed", "Could not translate the sequence")


@router.websocket("/ws/asl")
async def ws_asl(ws: WebSocket):
    await ws.accept()
    conn = Connection(ws)
    user = await authenticate(conn)
    if user is None:
        return
    s = get_settings()
    provider = get_provider()
    stream = provider.open_stream(await sign_labels())
    smoothers = {"frames": make_smoother("frames"), "keypoints": make_smoother("keypoints")}
    sequence = SequenceBuilder(s.sequence_cooldown_seconds, s.max_sequence_length)
    state = {"auto": True, "keypoint_frames": 0}
    slot = FrameSlot()
    tasks: set[asyncio.Task] = set()

    def spawn(coro):
        t = asyncio.create_task(coro)
        tasks.add(t)
        t.add_done_callback(tasks.discard)

    await conn.send(
        {
            "type": "ready",
            "provider": provider.name,
            "description": provider.description,
            "input": provider.input_mode,
            "config": {
                **input_config(provider.input_mode),
                "min_confidence": s.smoother_min_confidence,
                "cooldown_seconds": s.sequence_cooldown_seconds,
                "auto_translate_length": s.auto_translate_length,
            },
        }
    )

    async def worker():
        while True:
            data = await slot.get()
            if data is None:
                return
            try:
                image = decode_frame(data)
            except FrameError as exc:
                await conn.error("invalid_frame", str(exc))
                continue
            try:
                pred = await stream.predict(image)
            except ProviderUnavailable as exc:
                await conn.error("provider_unavailable", str(exc))
                continue
            except Exception:  # noqa: BLE001
                log.exception("Recognition failed")
                await conn.error("recognition_failed", "Recognition failed for this frame")
                continue
            await on_prediction(pred, "frames")

    async def on_prediction(pred: SignPrediction, kind: str) -> None:
        sm = smoothers[kind].update(pred.label, pred.confidence)
        added = sm.accepted and sequence.add(sm.label)
        await conn.send(
            {
                "type": "prediction",
                "input": kind,
                "raw": pred.to_dict(),
                "sign": sm.label,
                "leader": sm.leader,
                "votes": sm.votes,
                "confidence": sm.confidence,
                "accepted": bool(added),
                "frames_dropped": slot.dropped,
            }
        )
        if added:
            await conn.send({"type": "sequence_updated", "sequence": list(sequence.signs), "added": sm.label})
            L = s.auto_translate_length
            if state["auto"] and L > 0 and len(sequence) % L == 0:
                spawn(_send_translation(conn, list(sequence.signs), "auto", user["id"]))

    async def on_keypoints(msg: dict) -> None:
        try:
            vec, hands = keypoints_from_browser(msg)
            stream.push_keypoints(vec, hands)
        except KeypointError as exc:
            await conn.error("invalid_keypoints", str(exc))
            return
        except ProviderUnavailable as exc:
            await conn.error("provider_unavailable", str(exc))
            return
        state["keypoint_frames"] += 1
        if state["keypoint_frames"] % max(1, s.keypoint_predict_every):
            return
        try:
            pred = await stream.predict_keypoints()
        except ProviderUnavailable as exc:
            await conn.error("provider_unavailable", str(exc))
            return
        except Exception:  # noqa: BLE001
            log.exception("Keypoint recognition failed")
            await conn.error("recognition_failed", "Recognition failed for this frame")
            return
        await on_prediction(pred, "keypoints")

    worker_task = asyncio.create_task(worker())
    try:
        while True:
            msg = await conn.receive()
            if msg is None:
                continue
            mtype = msg["type"]
            if mtype == "frame":
                data = msg.get("data")
                if not isinstance(data, str) or not data:
                    await conn.error("invalid_frame", "Frame data is missing")
                    continue
                slot.put(data)
            elif mtype == "keypoints":
                await on_keypoints(msg)
            elif mtype == "translate":
                spawn(_send_translation(conn, list(sequence.signs), "manual", user["id"]))
            elif mtype == "reset":
                sequence.reset()
                for sm in smoothers.values():
                    sm.reset()
                stream.reset()
                slot.clear()
                await conn.send({"type": "sequence_updated", "sequence": [], "added": None})
            elif mtype == "config":
                if isinstance(msg.get("auto_translate"), bool):
                    state["auto"] = msg["auto_translate"]
                await conn.send({"type": "config", "auto_translate": state["auto"]})
            elif mtype == "ping":
                await conn.send({"type": "pong"})
            else:
                await conn.error("unknown_type", f"Unknown message type '{mtype}'")
    except WebSocketDisconnect:
        pass
    finally:
        slot.close()
        worker_task.cancel()
        for t in list(tasks):
            t.cancel()


@router.websocket("/ws/translate")
async def ws_translate(ws: WebSocket):
    """{"type":"translate","signs":["HELLO","FRIEND"]} -> {"type":"translation",...}"""
    await ws.accept()
    conn = Connection(ws)
    user = await authenticate(conn)
    if user is None:
        return
    try:
        while True:
            msg = await conn.receive()
            if msg is None:
                continue
            if msg["type"] == "ping":
                await conn.send({"type": "pong"})
                continue
            if msg["type"] != "translate":
                await conn.error("unknown_type", f"Unknown message type '{msg['type']}'")
                continue
            signs = msg.get("signs")
            if (
                not isinstance(signs, list)
                or not 1 <= len(signs) <= 30
                or not all(isinstance(x, str) and 0 < len(x.strip()) <= 40 for x in signs)
            ):
                await conn.error("invalid_signs", "'signs' must be a list of 1-30 sign labels")
                continue
            await _send_translation(conn, [x.strip().upper() for x in signs], "manual", user["id"])
    except WebSocketDisconnect:
        pass
