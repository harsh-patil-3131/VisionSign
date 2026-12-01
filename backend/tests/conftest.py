"""Test setup: temporary SQLite database, mock recognition provider, Ollama replaced by a mock transport."""
import base64
import os
import tempfile

_tmp = tempfile.mkdtemp(prefix="visionsign-test-")
os.environ["DATABASE_URL"] = f"sqlite:///{os.path.join(_tmp, 'test.db')}"
os.environ["VISION_PROVIDER"] = "mock"
os.environ["ENVIRONMENT"] = "test"
os.environ["SEQUENCE_COOLDOWN_SECONDS"] = "3"
os.environ["MEDIA_DIR"] = os.path.join(_tmp, "media")
os.environ["DATASET_DIR"] = os.path.join(_tmp, "dataset")

import cv2  # noqa: E402
import httpx  # noqa: E402
import numpy as np  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import models  # noqa: E402,F401
from app.db.session import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.pipeline import sentence  # noqa: E402
from app.seed.__main__ import seed_all  # noqa: E402

OLLAMA_STATE = {"up": False}


def _ollama_handler(request: httpx.Request) -> httpx.Response:
    if not OLLAMA_STATE["up"]:
        raise httpx.ConnectError("connection refused", request=request)
    if request.url.path == "/api/tags":
        return httpx.Response(200, json={"models": [{"name": "llava:latest"}, {"name": "llama3.2:latest"}]})
    return httpx.Response(200, json={"response": "Hello, my friend."})


@pytest.fixture(autouse=True)
def fresh_db(monkeypatch):
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_all(db)  # content + vocabulary + alphabet + schematic animations + quick phrases
    OLLAMA_STATE["up"] = False
    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(_ollama_handler))
    monkeypatch.setattr(sentence, "_model", sentence.SentenceModel(client=mock_client))
    yield


@pytest.fixture
def ollama_up():
    OLLAMA_STATE["up"] = True
    yield
    OLLAMA_STATE["up"] = False


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def register(client, username="alice", email=None, password="Password123"):
    r = client.post(
        "/api/auth/register",
        json={"email": email or f"{username}@example.com", "username": username, "display_name": username.title(), "password": password},
    )
    assert r.status_code == 201, r.text
    return r.json()


def auth_headers(tokens: dict) -> dict:
    return {"Authorization": f"Bearer {tokens['access_token']}"}


@pytest.fixture
def user(client):
    data = register(client)
    return {"data": data, "headers": auth_headers(data["tokens"]), "token": data["tokens"]["access_token"]}


def jpeg_b64(w: int = 64, h: int = 48) -> str:
    img = np.zeros((h, w, 3), dtype=np.uint8)
    ok, buf = cv2.imencode(".jpg", img)
    assert ok
    return base64.b64encode(buf.tobytes()).decode()
