"""VisionSign 2.0: vocabulary search/filters/pagination, text-to-sign, fingerspelling, favourites, history, phrases, media."""
import pytest

from tests.conftest import auth_headers, jpeg_b64, register


def vocab(client, headers, **params):
    r = client.get("/api/vocabulary", headers=headers, params=params)
    assert r.status_code == 200, r.text
    return r.json()


# ---------------------------------------------------------------- categories, search, filters, pagination
def test_categories_with_counts(client, user):
    cats = client.get("/api/categories", headers=user["headers"]).json()
    by_slug = {c["slug"]: c for c in cats}
    assert len(cats) == 11
    assert by_slug["alphabet"]["sign_count"] == 26
    assert by_slug["greetings"]["sign_count"] == 12
    assert client.get("/api/categories/greetings", headers=user["headers"]).json()["name"] == "Greetings"
    assert client.get("/api/categories/nope", headers=user["headers"]).status_code == 404


def test_vocabulary_requires_login(client):
    assert client.get("/api/vocabulary").status_code == 401


def test_vocabulary_pagination(client, user):
    p1 = vocab(client, user["headers"], page=1, page_size=50)
    p3 = vocab(client, user["headers"], page=3, page_size=50)
    assert p1["total"] == 123 and p1["pages"] == 3 and len(p1["items"]) == 50
    assert len(p3["items"]) == 23
    assert not {i["id"] for i in p1["items"]} & {i["id"] for i in p3["items"]}
    assert vocab(client, user["headers"], page=9, page_size=50)["items"] == []
    assert client.get("/api/vocabulary", headers=user["headers"], params={"page_size": 101}).status_code == 422
    assert client.get("/api/vocabulary", headers=user["headers"], params={"page": 0}).status_code == 422


def test_vocabulary_search_relevance_and_aliases(client, user):
    res = vocab(client, user["headers"], q="hello")
    assert res["items"][0]["label"] == "HELLO"
    # alias search: "mom" is an alias of MOTHER, "toilet" of BATHROOM
    assert [i["label"] for i in vocab(client, user["headers"], q="mom")["items"]][0] == "MOTHER"
    assert "BATHROOM" in [i["label"] for i in vocab(client, user["headers"], q="toilet")["items"]]
    assert vocab(client, user["headers"], q="zzzz-no-match")["total"] == 0


def test_vocabulary_filters(client, user):
    h = user["headers"]
    letters = vocab(client, h, category="alphabet", page_size=100)
    assert letters["total"] == 26 and all(i["kind"] == "letter" for i in letters["items"])
    assert vocab(client, h, kind="phrase")["total"] == 7
    anim = vocab(client, h, has_animation=True, page_size=100)
    assert anim["total"] == 15 and all(i["has_animation"] for i in anim["items"])
    assert vocab(client, h, has_animation=False)["total"] == 108
    assert vocab(client, h, has_video=True)["total"] == 0
    rec = vocab(client, h, recognition=True, page_size=100)
    assert rec["total"] == 15 and {i["label"] for i in rec["items"]} >= {"HELLO", "FRIEND"}
    assert vocab(client, h, verified=True)["total"] == 0
    combined = vocab(client, h, category="greetings", has_animation=True)
    assert {i["label"] for i in combined["items"]} == {"HELLO", "THANK YOU", "PLEASE", "SORRY", "WELCOME", "GOOD MORNING", "GOOD NIGHT"}


def test_vocabulary_detail_with_assets(client, user):
    hello = vocab(client, user["headers"], q="hello")["items"][0]
    d = client.get(f"/api/vocabulary/{hello['id']}", headers=user["headers"]).json()
    assert d["aliases"] == ["hello", "hi", "hey"] and d["how_to"] and d["lesson_id"]
    assert d["category_slug"] == "greetings" and d["recognition_supported"] and not d["verified"]
    assert len(d["assets"]) == 1 and d["assets"][0]["kind"] == "animation" and d["assets"][0]["url"].startswith("/media/")
    assert client.get("/api/vocabulary/99999", headers=user["headers"]).status_code == 404


def test_media_file_retrieval_and_cache_headers(client, user):
    hello = vocab(client, user["headers"], q="hello")["items"][0]
    url = client.get(f"/api/vocabulary/{hello['id']}", headers=user["headers"]).json()["assets"][0]["url"]
    r = client.get(url, headers={"Accept-Encoding": "gzip"})
    assert r.status_code == 200 and r.json()["format"] == "visionsign-anim/1"
    assert "immutable" in r.headers["cache-control"] and r.headers.get("content-encoding") != "gzip"
    assert client.get("/media/does-not-exist.json").status_code == 404
    assert client.get("/media/../app/main.py").status_code == 404


def test_api_responses_are_gzip_compressed(client, user):
    r = client.get("/api/vocabulary", headers={**user["headers"], "Accept-Encoding": "gzip"}, params={"page_size": 100})
    assert r.headers.get("content-encoding") == "gzip"


# ---------------------------------------------------------------- text-to-sign + fingerspelling
def t2s(client, headers, text, **extra):
    r = client.post("/api/translate/text-to-sign", headers=headers, json={"text": text, **extra})
    assert r.status_code == 200, r.text
    return r.json()


def test_text_to_sign_phrases_stemming_and_skips(client, user):
    r = t2s(client, user["headers"], "Good morning! Thank you, my friends.")
    types = [(t["type"], t["text"]) for t in r["tokens"]]
    assert types[0] == ("sign", "good morning") and types[1] == ("sign", "thank you")
    assert ("sign", "friends") in types  # stemmed to FRIEND
    assert r["gloss"].startswith("GOOD MORNING THANK YOU")
    gm = r["tokens"][0]["sign"]
    assert gm["label"] == "GOOD MORNING" and gm["assets"][0]["kind"] == "animation"


def test_text_to_sign_contractions_and_skipped_words(client, user):
    r = t2s(client, user["headers"], "I don't understand the teacher")
    assert [t["type"] for t in r["tokens"]] == ["sign", "skipped", "sign", "sign", "skipped", "sign"]
    assert r["gloss"] == "ME NOT UNDERSTAND TEACHER"
    assert r["coverage"] == {"sign": 4, "fingerspell": 0, "skipped": 2, "unsupported": 0}


def test_text_to_sign_fingerspells_unknown_words_and_flags_numbers(client, user):
    r = t2s(client, user["headers"], "Hello Zara 42")
    assert r["tokens"][1]["type"] == "fingerspell"
    letters = r["tokens"][1]["letters"]
    assert [l["char"] for l in letters] == ["Z", "A", "R", "A"]
    assert letters[0]["sign"]["label"] == "LETTER-Z" and letters[0]["how_to"]
    assert r["tokens"][2] == {"type": "unsupported", "text": "42", "reason": "numbers and symbols are not supported yet"}
    assert r["gloss"] == "HELLO fs-ZARA"


def test_text_to_sign_validation_and_history_saving(client, user):
    assert client.post("/api/translate/text-to-sign", headers=user["headers"], json={"text": "   "}).status_code == 422
    assert client.post("/api/translate/text-to-sign", headers=user["headers"], json={"text": "x" * 501}).status_code == 422
    t2s(client, user["headers"], "hello", save=False)
    assert client.get("/api/history", headers=user["headers"]).json()["total"] == 0
    saved = t2s(client, user["headers"], "hello friend")
    hist = client.get("/api/history", headers=user["headers"]).json()
    assert hist["total"] == 1 and hist["items"][0]["id"] == saved["history_id"]
    assert hist["items"][0]["output_text"] == "HELLO FRIEND" and hist["items"][0]["direction"] == "text_to_sign"


def test_fingerspell_endpoint(client, user):
    letters = client.get("/api/fingerspell", headers=user["headers"], params={"text": "Hi!"}).json()
    assert [l["char"] for l in letters] == ["H", "I"] and all(l["handshape"] for l in letters)
    assert client.get("/api/fingerspell", headers=user["headers"], params={"text": ""}).status_code == 422


# ---------------------------------------------------------------- favourites
def test_favorites_add_list_filter_remove(client, user):
    h = user["headers"]
    water = vocab(client, h, q="water")["items"][0]["id"]
    assert client.put(f"/api/favorites/{water}", headers=h).status_code == 200
    assert client.put(f"/api/favorites/{water}", headers=h).status_code == 200  # idempotent
    favs = client.get("/api/favorites", headers=h).json()
    assert [f["id"] for f in favs] == [water] and favs[0]["is_favorite"]
    assert vocab(client, h, favorites=True)["total"] == 1
    assert vocab(client, h, q="water")["items"][0]["is_favorite"] is True
    assert client.put("/api/favorites/99999", headers=h).status_code == 404
    assert client.delete(f"/api/favorites/{water}", headers=h).status_code == 200
    assert client.get("/api/favorites", headers=h).json() == []


def test_favorites_are_per_user(client, user):
    water = vocab(client, user["headers"], q="water")["items"][0]["id"]
    client.put(f"/api/favorites/{water}", headers=user["headers"])
    other = auth_headers(register(client, "bob")["tokens"])
    assert client.get("/api/favorites", headers=other).json() == []
    assert vocab(client, other, q="water")["items"][0]["is_favorite"] is False


# ---------------------------------------------------------------- history
def test_history_filter_search_delete_and_privacy(client, user):
    h = user["headers"]
    t2s(client, h, "hello")
    t2s(client, h, "thank you")
    assert client.get("/api/history", headers=h, params={"q": "thank"}).json()["total"] == 1
    assert client.get("/api/history", headers=h, params={"direction": "sign_to_text"}).json()["total"] == 0
    items = client.get("/api/history", headers=h).json()["items"]
    other = auth_headers(register(client, "eve")["tokens"])
    assert client.get("/api/history", headers=other).json()["total"] == 0
    assert client.delete(f"/api/history/{items[0]['id']}", headers=other).status_code == 404
    assert client.delete(f"/api/history/{items[0]['id']}", headers=h).status_code == 200
    assert client.delete("/api/history", headers=h).json()["message"] == "Deleted 1 entries"
    assert client.get("/api/history", headers=h).json()["total"] == 0


def test_sign_to_text_translation_is_saved_to_history(client, user):
    from tests.test_websockets import connect, until

    ws, conn, _ = connect(client, "/ws/asl", user["token"])
    for _ in range(3):
        conn.send_json({"type": "frame", "data": jpeg_b64()})
    until(conn, "sequence_updated")
    conn.send_json({"type": "translate"})
    until(conn, "translation")
    ws.__exit__(None, None, None)
    hist = client.get("/api/history", headers=user["headers"], params={"direction": "sign_to_text"}).json()
    assert hist["total"] == 1 and hist["items"][0]["input_text"] == "HELLO" and hist["items"][0]["details"]["fallback"] is True


# ---------------------------------------------------------------- quick phrases
def test_quick_phrases(client, user):
    h = user["headers"]
    phrases = client.get("/api/phrases", headers=h).json()
    assert len(phrases) == 9 and all(p["is_default"] for p in phrases)
    created = client.post("/api/phrases", headers=h, json={"text": "  My name is   Asha "}).json()
    assert created["text"] == "My name is Asha" and not created["is_default"]
    assert client.post("/api/phrases", headers=h, json={"text": "   "}).status_code == 422
    assert client.get("/api/phrases", headers=h).json()[-1]["id"] == created["id"]
    other = auth_headers(register(client, "zed")["tokens"])
    assert len(client.get("/api/phrases", headers=other).json()) == 9  # private to the creator
    assert client.delete(f"/api/phrases/{created['id']}", headers=other).status_code == 404
    assert client.delete(f"/api/phrases/{phrases[0]['id']}", headers=h).status_code == 404  # defaults are read-only
    assert client.delete(f"/api/phrases/{created['id']}", headers=h).status_code == 200


# ---------------------------------------------------------------- recognition scope
def test_recognizer_only_uses_recognition_supported_signs(client, user, monkeypatch):
    from app.core.config import get_settings
    from tests.test_websockets import connect

    monkeypatch.setattr(get_settings(), "sequence_cooldown_seconds", 0.0)
    ws, conn, _ = connect(client, "/ws/asl", user["token"])
    seen = set()
    for _ in range(90):  # mock provider cycles through every candidate (5 frames each)
        conn.send_json({"type": "frame", "data": jpeg_b64()})
        msg = conn.receive_json()
        while msg["type"] != "prediction":
            msg = conn.receive_json()
        if msg["raw"]["label"]:
            seen.add(msg["raw"]["label"])
    ws.__exit__(None, None, None)
    rec = {i["label"] for i in vocab(client, user["headers"], recognition=True, page_size=100)["items"]}
    assert seen and seen <= rec and len(rec) == 15


@pytest.mark.parametrize("path", ["/api/categories", "/api/favorites", "/api/history", "/api/phrases", "/api/fingerspell?text=a"])
def test_new_endpoints_require_authentication(client, path):
    assert client.get(path).status_code == 401
