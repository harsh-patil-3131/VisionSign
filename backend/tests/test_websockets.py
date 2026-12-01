"""WebSocket pipeline tests with the mock provider: /ws/asl, /ws/practice, /ws/translate and sign tests."""
import pytest
from starlette.websockets import WebSocketDisconnect

from tests.conftest import jpeg_b64
from tests.test_learning import complete_lessons


def connect(client, path, token):
    ws = client.websocket_connect(path)
    conn = ws.__enter__()
    conn.send_json({"type": "auth", "token": token})
    ready = conn.receive_json()
    assert ready["type"] == "ready", ready
    return ws, conn, ready


def until(conn, wanted: str, limit: int = 50):
    for _ in range(limit):
        msg = conn.receive_json()
        if msg["type"] == wanted:
            return msg
    raise AssertionError(f"no {wanted} message")


def test_ws_rejects_invalid_token(client):
    with client.websocket_connect("/ws/asl") as ws:
        ws.send_json({"type": "auth", "token": "bad"})
        assert ws.receive_json()["code"] == "unauthorized"
        with pytest.raises(WebSocketDisconnect) as exc:
            ws.receive_json()
        assert exc.value.code == 4401


def test_ws_asl_pipeline_builds_sequence_and_translates(client, user):
    ws, conn, ready = connect(client, "/ws/asl", user["token"])
    assert ready["provider"] == "mock" and ready["config"]["auto_translate_length"] == 4
    frame = jpeg_b64()
    conn.send_json({"type": "frame", "data": frame})
    first = until(conn, "prediction")
    assert first["raw"]["label"] == "HELLO" and first["accepted"] is False and first["votes"] == 1
    for _ in range(2):
        conn.send_json({"type": "frame", "data": frame})
        until(conn, "prediction")
    seq = until(conn, "sequence_updated")  # third vote -> accepted
    assert seq["sequence"] == ["HELLO"]
    conn.send_json({"type": "translate"})
    assert until(conn, "translating")["signs"] == ["HELLO"]
    tr = until(conn, "translation")
    assert tr["text"] == "Hello." and tr["fallback"] is True  # Ollama down -> labelled rule-based fallback
    conn.send_json({"type": "reset"})
    assert until(conn, "sequence_updated")["sequence"] == []
    ws.__exit__(None, None, None)


def test_ws_asl_uses_ollama_text_model_when_available(client, user, ollama_up):
    ws, conn, _ = connect(client, "/ws/asl", user["token"])
    frame = jpeg_b64()
    for _ in range(3):
        conn.send_json({"type": "frame", "data": frame})
    until(conn, "sequence_updated")
    conn.send_json({"type": "translate"})
    tr = until(conn, "translation")
    assert tr["text"] == "Hello, my friend." and tr["fallback"] is False and tr["model"] == "llama3.2"
    ws.__exit__(None, None, None)


def test_ws_asl_auto_translates_at_four_signs(client, user, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "sequence_cooldown_seconds", 0.0)
    ws, conn, _ = connect(client, "/ws/asl", user["token"])
    frame = jpeg_b64()
    translation = None
    for _ in range(40):
        conn.send_json({"type": "frame", "data": frame})
        msg = conn.receive_json()
        while msg["type"] != "prediction":
            if msg["type"] == "translation":
                translation = msg
            msg = conn.receive_json()
        if translation:
            break
    if translation is None:
        translation = until(conn, "translation")
    assert translation["trigger"] == "auto" and len(translation["signs"]) == 4
    ws.__exit__(None, None, None)


def test_ws_invalid_messages_return_errors_not_traces(client, user):
    ws, conn, _ = connect(client, "/ws/asl", user["token"])
    conn.send_text("not json")
    assert conn.receive_json()["code"] == "invalid_json"
    conn.send_json({"type": "frame", "data": "%%%not-base64%%%"})
    err = until(conn, "error")
    assert err["code"] == "invalid_frame" and "Traceback" not in err["message"]
    conn.send_json({"type": "dance"})
    assert until(conn, "error")["code"] == "unknown_type"
    ws.__exit__(None, None, None)


def test_ws_translate_endpoint(client, user):
    ws, conn, _ = None, None, None
    with client.websocket_connect("/ws/translate") as conn:
        conn.send_json({"type": "auth", "token": user["token"]})
        conn.send_json({"type": "translate", "signs": []})
        assert conn.receive_json()["code"] == "invalid_signs"
        conn.send_json({"type": "translate", "signs": ["hello", "friend"]})
        assert until(conn, "translation")["text"] == "Hello friend."


def test_ws_practice_lesson_correct_completes_lesson(client, user):
    units = client.get("/api/units", headers=user["headers"]).json()
    lesson = client.get(f"/api/lessons/{units[0]['lessons'][0]['id']}", headers=user["headers"]).json()
    sign_id = lesson["signs"][0]["id"]
    ws, conn, _ = connect(client, "/ws/practice", user["token"])
    conn.send_json({"type": "start", "sign_id": sign_id, "mode": "lesson"})
    started = until(conn, "started")
    assert started["label"] == "HELLO"
    frame = jpeg_b64()
    for _ in range(3):
        conn.send_json({"type": "frame", "data": frame})
    result = until(conn, "practice_result")
    assert result["correct"] and result["predicted"] == "HELLO" and result["votes"] == 3
    assert result["lesson_completed"] and result["xp_awarded"] == 30 and result["streak"] == 1
    assert "Complete 1 lesson" in result["quests_completed"]
    ws.__exit__(None, None, None)
    states = [lesson["state"] for lesson in client.get("/api/units", headers=user["headers"]).json()[0]["lessons"]]
    assert states[:2] == ["completed", "available"]


def test_ws_practice_rejects_locked_lesson_and_bad_input(client, user):
    signs = client.get("/api/signs", headers=user["headers"]).json()
    locked = next(s for s in signs if s["label"] == "FRIEND")
    ws, conn, _ = connect(client, "/ws/practice", user["token"])
    conn.send_json({"type": "start", "sign_id": locked["id"], "mode": "lesson"})
    assert until(conn, "error")["code"] == "lesson_locked"
    conn.send_json({"type": "start", "sign_id": "x"})
    assert until(conn, "error")["code"] == "invalid_sign"
    conn.send_json({"type": "start", "sign_id": signs[0]["id"], "mode": "test"})
    assert until(conn, "error")["code"] == "invalid_test"
    ws.__exit__(None, None, None)


def test_sign_test_flow_over_websocket(client, user):
    assert client.post("/api/tests", headers=user["headers"], json={"count": 3}).status_code == 400
    complete_lessons(user["data"]["user"]["id"], 3)
    t = client.post("/api/tests", headers=user["headers"], json={"count": 3}).json()
    assert t["total"] == 3 and len(t["signs"]) == 3
    first = t["signs"][0]
    ws, conn, _ = connect(client, "/ws/practice", user["token"])
    conn.send_json({"type": "start", "sign_id": first["id"], "mode": "test", "test_id": t["id"]})
    until(conn, "started")
    for _ in range(3):
        conn.send_json({"type": "frame", "data": jpeg_b64()})
    res = until(conn, "practice_result")
    assert res["correct"] and res["mode"] == "test"
    ws.__exit__(None, None, None)
    report = client.post(f"/api/tests/{t['id']}/finish", headers=user["headers"]).json()
    assert report["status"] == "completed" and report["correct"] == 1
    assert report["score"] == pytest.approx(33.3) and report["xp_awarded"] >= 10
    assert len(report["evaluated"]) == 1 and len(report["not_evaluated"]) == 2
    assert client.get("/api/tests", headers=user["headers"]).json()[0]["status"] == "completed"
    stats = client.get("/api/progress/stats", headers=user["headers"]).json()["tests"]
    assert stats["tests_taken"] == 1 and stats["highest_score"] == pytest.approx(33.3)


def test_tests_are_private_to_their_owner(client, user):
    from tests.conftest import auth_headers, register

    complete_lessons(user["data"]["user"]["id"], 1)
    t = client.post("/api/tests", headers=user["headers"], json={"count": 1}).json()
    other = register(client, "mallory")
    r = client.get(f"/api/tests/{t['id']}", headers=auth_headers(other["tokens"]))
    assert r.status_code == 404
    bad = client.post("/api/tests", headers=user["headers"], json={"sign_ids": [15]})
    assert bad.status_code == 400 and bad.json()["error"] == "sign_not_allowed"
