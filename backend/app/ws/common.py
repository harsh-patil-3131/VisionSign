"""Shared WebSocket helpers: authentication, safe JSON send/receive, latest-frame slot."""
import asyncio
import json
import logging

from fastapi import WebSocket, WebSocketDisconnect
from starlette.concurrency import run_in_threadpool
from starlette.websockets import WebSocketState

from app.core.config import get_settings
from app.core.deps import user_from_token
from app.db.session import SessionLocal
from app.models import Sign
from app.pipeline.smoother import MajorityVoteSmoother

log = logging.getLogger("visionsign.ws")

AUTH_TIMEOUT_SECONDS = 10
CLOSE_UNAUTHORIZED = 4401
MAX_MESSAGE_CHARS = 3_000_000


class Connection:
    """Wraps a WebSocket: serialised sends, tolerant JSON receive, never sends stack traces."""

    def __init__(self, ws: WebSocket):
        self.ws = ws
        self._lock = asyncio.Lock()

    async def send(self, payload: dict) -> None:
        if self.ws.client_state != WebSocketState.CONNECTED:
            return
        async with self._lock:
            try:
                await self.ws.send_json(payload)
            except (RuntimeError, WebSocketDisconnect):
                pass

    async def error(self, code: str, message: str) -> None:
        await self.send({"type": "error", "code": code, "message": message})

    async def receive(self) -> dict | None:
        """Return a dict message, or None for malformed input (an error event is sent). Raises on disconnect."""
        text = await self.ws.receive_text()
        if len(text) > MAX_MESSAGE_CHARS:
            await self.error("message_too_large", "Message is too large")
            return None
        try:
            msg = json.loads(text)
        except json.JSONDecodeError:
            await self.error("invalid_json", "Messages must be JSON")
            return None
        if not isinstance(msg, dict) or not isinstance(msg.get("type"), str):
            await self.error("invalid_message", "Messages must be objects with a 'type' field")
            return None
        return msg


def _lookup_user(token: str | None):
    with SessionLocal() as db:
        user = user_from_token(db, token)
        if user is None:
            return None
        return {"id": user.id, "username": user.username}


async def authenticate(conn: Connection) -> dict | None:
    """Token from ?token= query parameter, or a first message {"type": "auth", "token": "..."}."""
    token = conn.ws.query_params.get("token")
    if not token:
        try:
            text = await asyncio.wait_for(conn.ws.receive_text(), timeout=AUTH_TIMEOUT_SECONDS)
            msg = json.loads(text)
            token = msg.get("token") if isinstance(msg, dict) and msg.get("type") == "auth" else None
        except (asyncio.TimeoutError, json.JSONDecodeError, WebSocketDisconnect, RuntimeError):
            token = None
    user = await run_in_threadpool(_lookup_user, token)
    if user is None:
        await conn.error("unauthorized", "Authentication failed. Please log in again.")
        try:
            await conn.ws.close(code=CLOSE_UNAUTHORIZED)
        except RuntimeError:
            pass
        return None
    return user


def _labels() -> list[str]:
    """Candidate signs for the recogniser: only entries marked recognition_supported (not the whole vocabulary)."""
    with SessionLocal() as db:
        rows = db.query(Sign.label).filter(Sign.recognition_supported.is_(True)).order_by(Sign.id).all()
        return [label for (label,) in rows]


async def sign_labels() -> list[str]:
    return await run_in_threadpool(_labels)


def make_smoother(kind: str) -> MajorityVoteSmoother:
    """'frames' (2-5 predictions/s): N=5, k=3. 'keypoints' (~15 predictions/s): a longer window, same tau."""
    s = get_settings()
    if kind == "keypoints":
        return MajorityVoteSmoother(s.keypoint_smoother_window, s.keypoint_smoother_min_votes, s.smoother_min_confidence)
    return MajorityVoteSmoother(s.smoother_window, s.smoother_min_votes, s.smoother_min_confidence)


def input_config(kind: str) -> dict:
    s = get_settings()
    if kind == "keypoints":
        return {
            "input": "keypoints",
            "window": s.keypoint_smoother_window,
            "min_votes": s.keypoint_smoother_min_votes,
            "predict_every": s.keypoint_predict_every,
        }
    return {"input": "frames", "window": s.smoother_window, "min_votes": s.smoother_min_votes}


class FrameSlot:
    """Holds only the most recent frame. If the model is slower than the camera, older frames are dropped."""

    def __init__(self):
        self._item: str | None = None
        self._event = asyncio.Event()
        self._closed = False
        self.dropped = 0

    def put(self, item: str) -> None:
        if self._item is not None:
            self.dropped += 1
        self._item = item
        self._event.set()

    def clear(self) -> None:
        self._item = None

    async def get(self) -> str | None:
        while True:
            if self._closed:
                return None
            if self._item is not None:
                item, self._item = self._item, None
                self._event.clear()
                return item
            self._event.clear()
            await self._event.wait()

    def close(self) -> None:
        self._closed = True
        self._event.set()
