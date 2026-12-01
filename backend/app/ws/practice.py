"""/ws/practice: webcam practice check against a target sign (FR3), for lessons and sign tests.

Client -> server:
  {"type":"auth","token":...}
  {"type":"start","sign_id":1,"mode":"lesson"}               or mode "test" with "test_id"
  {"type":"frame","data":"<base64 jpeg>"}                       image input
  {"type":"keypoints","pose":..,"left":..,"right":..}           live input (browser MediaPipe)
  {"type":"cancel"}
Server -> client:
  ready | started | prediction | practice_result | cancelled | error
A check ends when the smoother accepts a sign (correct or not) or after PRACTICE_MAX_FRAMES predictions
(KEYPOINT_PRACTICE_MAX_PREDICTIONS for keypoint input, which predicts ~15 times per second).
Every finished check is stored as a practice attempt (prediction, confidence, correctness).
"""
import asyncio
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from starlette.concurrency import run_in_threadpool

from app.core.config import get_settings
from app.core.errors import AppError
from app.db.session import SessionLocal
from app.models import Sign
from app.pipeline.smoother import SmoothedResult
from app.services import learning_service, test_service
from app.vision import ProviderUnavailable, SignPrediction, get_provider
from app.vision.frames import FrameError, decode_frame
from app.vision.keypoints import KeypointError, keypoints_from_browser
from app.ws.common import Connection, FrameSlot, authenticate, input_config, make_smoother, sign_labels

router = APIRouter()
log = logging.getLogger("visionsign.ws.practice")


def _validate_start(user_id: int, sign_id, mode, test_id) -> dict:
    if not isinstance(sign_id, int):
        raise AppError(400, "invalid_sign", "sign_id must be an integer")
    if mode not in ("lesson", "test"):
        raise AppError(400, "invalid_mode", "mode must be 'lesson' or 'test'")
    with SessionLocal() as db:
        sign = db.get(Sign, sign_id)
        if sign is None:
            raise AppError(404, "not_found", "Sign not found")
        if mode == "lesson":
            if not learning_service.is_lesson_unlocked(db, user_id, sign.lesson_id):
                raise AppError(403, "lesson_locked", "This lesson is locked")
        else:
            if not isinstance(test_id, int):
                raise AppError(400, "invalid_test", "test_id is required for mode 'test'")
            session = test_service.get_owned(db, user_id, test_id)
            if session.status != "in_progress":
                raise AppError(400, "test_finished", "This test is already finished")
            if sign.id not in session.sign_ids:
                raise AppError(400, "sign_not_in_test", "This sign is not part of the test")
        return {"sign_id": sign.id, "label": sign.label, "gloss": sign.gloss, "mode": mode, "test_id": test_id}


def _store_result(user_id: int, target: dict, predicted: str | None, confidence: float, votes: int, provider: str):
    with SessionLocal() as db:
        sign = db.get(Sign, target["sign_id"])
        if target["mode"] == "lesson":
            out = learning_service.record_lesson_attempt(
                db, user_id, sign, predicted_label=predicted, confidence=confidence, votes=votes, provider=provider
            )
            correct, rewards, lesson_completed = out.correct, out.rewards, out.lesson_completed
        else:
            correct, rewards = test_service.record_test_attempt(
                db,
                user_id,
                target["test_id"],
                sign,
                predicted_label=predicted,
                confidence=confidence,
                votes=votes,
                provider=provider,
            )
            lesson_completed = False
        return {
            "correct": correct,
            "lesson_completed": lesson_completed,
            "xp_awarded": rewards.xp_awarded,
            "streak": rewards.streak,
            "streak_increased": rewards.streak_increased,
            "streak_bonus": rewards.streak_bonus,
            "level": rewards.level,
            "level_up": rewards.level_up,
            "quests_completed": rewards.quests_completed,
        }


def _feedback(target_gloss: str, predicted: str | None, correct: bool, sm: SmoothedResult) -> str:
    if correct:
        return f"Great job! That looked like {target_gloss}."
    if predicted is None:
        return "No sign was recognised with enough confidence. Check lighting, keep your hands in frame and try again."
    return f"That looked more like {predicted}. Review the instructions for {target_gloss} and try again."


@router.websocket("/ws/practice")
async def ws_practice(ws: WebSocket):
    await ws.accept()
    conn = Connection(ws)
    user = await authenticate(conn)
    if user is None:
        return
    s = get_settings()
    provider = get_provider()
    candidates = await sign_labels()
    smoothers = {"frames": make_smoother("frames"), "keypoints": make_smoother("keypoints")}
    max_predictions = {"frames": s.practice_max_frames, "keypoints": s.keypoint_practice_max_predictions}
    slot = FrameSlot()
    state: dict = {"target": None, "stream": None, "frames": 0, "keypoint_frames": 0}
    await conn.send(
        {
            "type": "ready",
            "provider": provider.name,
            "description": provider.description,
            "input": provider.input_mode,
            "config": {**input_config(provider.input_mode), "min_confidence": s.smoother_min_confidence},
        }
    )

    async def finish(sm: SmoothedResult, predicted: str | None):
        target = state["target"]
        state["target"] = None
        slot.clear()
        try:
            result = await run_in_threadpool(
                _store_result,
                user["id"],
                target,
                predicted,
                sm.confidence if predicted else 0.0,
                sm.votes if predicted else 0,
                provider.name,
            )
        except AppError as exc:
            await conn.error(exc.code, exc.message)
            return
        await conn.send(
            {
                "type": "practice_result",
                "sign_id": target["sign_id"],
                "target": target["label"],
                "predicted": predicted,
                "confidence": sm.confidence if predicted else 0.0,
                "votes": sm.votes if predicted else 0,
                "mode": target["mode"],
                "test_id": target["test_id"],
                "feedback": _feedback(target["gloss"], predicted, result["correct"], sm),
                **result,
            }
        )

    async def worker():
        while True:
            data = await slot.get()
            if data is None:
                return
            if state["target"] is None:
                continue
            try:
                image = decode_frame(data)
                pred = await state["stream"].predict(image)
            except FrameError as exc:
                await conn.error("invalid_frame", str(exc))
                continue
            except ProviderUnavailable as exc:
                await conn.error("provider_unavailable", str(exc))
                continue
            except Exception:  # noqa: BLE001
                log.exception("Recognition failed")
                await conn.error("recognition_failed", "Recognition failed for this frame")
                continue
            await on_prediction(pred, "frames")

    async def on_prediction(pred: SignPrediction, kind: str) -> None:
        if state["target"] is None:  # cancelled while predicting
            return
        state["frames"] += 1
        sm = smoothers[kind].update(pred.label, pred.confidence)
        limit = max_predictions[kind]
        await conn.send(
            {
                "type": "prediction",
                "input": kind,
                "raw": pred.to_dict(),
                "sign": sm.label,
                "leader": sm.leader,
                "votes": sm.votes,
                "confidence": sm.confidence,
                "frame": state["frames"],
                "max_frames": limit,
            }
        )
        if sm.accepted:
            await finish(sm, sm.label)
        elif state["frames"] >= limit:
            await finish(sm, None)

    async def on_keypoints(msg: dict) -> None:
        if state["target"] is None:
            return
        try:
            vec, hands = keypoints_from_browser(msg)
            state["stream"].push_keypoints(vec, hands)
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
            pred = await state["stream"].predict_keypoints()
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
            if mtype == "start":
                try:
                    target = await run_in_threadpool(
                        _validate_start, user["id"], msg.get("sign_id"), msg.get("mode", "lesson"), msg.get("test_id")
                    )
                except AppError as exc:
                    await conn.error(exc.code, exc.message)
                    continue
                for sm in smoothers.values():
                    sm.reset()
                slot.clear()
                state.update(
                    target=target, frames=0, keypoint_frames=0, stream=provider.open_stream(candidates, target=target["label"])
                )
                await conn.send({"type": "started", **target, "max_frames": max_predictions[provider.input_mode]})
            elif mtype == "frame":
                data = msg.get("data")
                if not isinstance(data, str) or not data:
                    await conn.error("invalid_frame", "Frame data is missing")
                elif state["target"] is not None:
                    slot.put(data)
            elif mtype == "keypoints":
                await on_keypoints(msg)
            elif mtype == "cancel":
                state["target"] = None
                slot.clear()
                await conn.send({"type": "cancelled"})
            elif mtype == "ping":
                await conn.send({"type": "pong"})
            else:
                await conn.error("unknown_type", f"Unknown message type '{mtype}'")
    except WebSocketDisconnect:
        pass
    finally:
        slot.close()
        worker_task.cancel()
