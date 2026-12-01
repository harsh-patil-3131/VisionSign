"""Admin dashboard APIs and role-based authorisation (VisionSign 2.0)."""
import json
import os

import pytest

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models import User
from tests.conftest import auth_headers, register

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
MP4 = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 64
ANIM = {"format": "visionsign-anim/1", "keyframes": [{"t": 0, "right": {"x": 30, "y": 70, "shape": "flat"}, "left": None},
                                                     {"t": 1, "right": {"x": 40, "y": 20, "shape": "fist"}, "left": None}]}


@pytest.fixture
def admin(client):
    data = register(client, "root")
    with SessionLocal() as db:
        db.query(User).filter_by(id=data["user"]["id"]).update({"role": "admin"})
        db.commit()
    return {"headers": auth_headers(data["tokens"]), "id": data["user"]["id"]}


def sign_id(client, headers, label):
    items = client.get("/api/vocabulary", headers=headers, params={"q": label, "page_size": 100}).json()["items"]
    return next(i["id"] for i in items if i["label"] == label)


ADMIN_ENDPOINTS = [
    ("get", "/api/admin/stats"),
    ("get", "/api/admin/missing-assets"),
    ("get", "/api/admin/users"),
    ("post", "/api/admin/vocabulary"),
    ("patch", "/api/admin/vocabulary/1"),
    ("delete", "/api/admin/vocabulary/1"),
    ("delete", "/api/admin/assets/1"),
    ("patch", "/api/admin/users/1"),
]


@pytest.mark.parametrize("method,path", ADMIN_ENDPOINTS)
def test_admin_endpoints_forbidden_for_learners_and_guests(client, user, method, path):
    assert getattr(client, method)(path).status_code == 401
    r = getattr(client, method)(path, headers=user["headers"], **({"json": {}} if method in ("post", "patch") else {}))
    assert r.status_code == 403 and r.json()["error"] == "admin_required"


def test_learner_cannot_upload_or_import(client, user):
    sid = sign_id(client, user["headers"], "WATER")
    r = client.post(f"/api/admin/vocabulary/{sid}/assets", headers=user["headers"], data={"kind": "image", "source": "x", "license": "y"}, files={"file": ("a.png", PNG, "image/png")})
    assert r.status_code == 403
    r = client.post("/api/admin/vocabulary/import", headers=user["headers"], files={"file": ("v.csv", b"label\nX", "text/csv")})
    assert r.status_code == 403


def test_role_is_returned_to_frontend(client, admin, user):
    assert client.get("/api/auth/me", headers=admin["headers"]).json()["role"] == "admin"
    assert client.get("/api/auth/me", headers=user["headers"]).json()["role"] == "learner"


def test_admin_stats_are_real_counts(client, admin):
    s = client.get("/api/admin/stats", headers=admin["headers"]).json()
    c = s["content"]
    assert c["total_entries"] == 123 and c["categories"] == 11 and c["letters"] == 26 and c["phrases"] == 7
    assert c["with_animation"] == 15 and c["with_video"] == 0 and c["with_image"] == 0 and c["verified"] == 0
    assert c["recognition_supported"] == 15 and c["missing_any_asset"] == 108 and c["with_instructions"] == 41
    assert s["usage"]["admins"] == 1


def test_missing_assets_listing(client, admin):
    r = client.get("/api/admin/missing-assets", headers=admin["headers"], params={"page_size": 200}).json()
    assert r["total"] == 108 and not any(i["has_animation"] for i in r["items"])
    assert client.get("/api/admin/missing-assets", headers=admin["headers"], params={"kind": "video"}).json()["total"] == 123


def test_admin_create_update_verify_delete_sign(client, admin):
    h = admin["headers"]
    body = {"label": "bicycle", "gloss": "Bicycle", "category_slug": "actions", "aliases": ["Bike", "bicycle", "bike"], "meaning": "A two-wheeled vehicle."}
    created = client.post("/api/admin/vocabulary", headers=h, json=body).json()
    assert created["label"] == "BICYCLE" and created["aliases"] == ["bike", "bicycle"] and created["category_slug"] == "actions"
    assert client.post("/api/admin/vocabulary", headers=h, json=body).status_code == 409
    clash = {**body, "label": "CYCLE", "aliases": ["bike"]}
    r = client.post("/api/admin/vocabulary", headers=h, json=clash)
    assert r.status_code == 409 and "BICYCLE" in r.json()["message"]
    assert client.post("/api/admin/vocabulary", headers=h, json={**body, "label": "X1", "aliases": [], "category_slug": "nope"}).status_code == 400
    upd = client.patch(f"/api/admin/vocabulary/{created['id']}", headers=h, json={"verified": True, "how_to": "Pedal with both fists."}).json()
    assert upd["verified"] and upd["has_instructions"]
    # the new word is used by the translator immediately
    r = client.post("/api/translate/text-to-sign", headers=h, json={"text": "my bike", "save": False}).json()
    assert r["tokens"][-1]["sign"]["label"] == "BICYCLE"
    assert client.delete(f"/api/admin/vocabulary/{created['id']}", headers=h).status_code == 200
    assert client.get(f"/api/vocabulary/{created['id']}", headers=h).status_code == 404


def test_lesson_signs_cannot_be_deleted(client, admin):
    hello = sign_id(client, admin["headers"], "HELLO")
    r = client.delete(f"/api/admin/vocabulary/{hello}", headers=admin["headers"])
    assert r.status_code == 400 and r.json()["error"] == "sign_in_lesson"


# ---------------------------------------------------------------- import
CSV_OK = b"label,gloss,category,kind,aliases,meaning,verified\nRAIN,Rain,Weather,word,rain|raining,Water falling from clouds.,yes\nWATER,,,,h2o,,\n"


def do_import(client, h, content, name="v.csv", dry_run=False):
    return client.post("/api/admin/vocabulary/import", headers=h, files={"file": (name, content, "text/csv")}, data={"dry_run": str(dry_run).lower()})


def test_import_dry_run_changes_nothing(client, admin):
    r = do_import(client, admin["headers"], CSV_OK, dry_run=True).json()
    assert r == {"dry_run": True, "created": 1, "updated": 1, "skipped": 0, "errors": []}
    assert client.get("/api/categories/weather", headers=admin["headers"]).status_code == 404
    assert client.get("/api/vocabulary", headers=admin["headers"], params={"q": "rain"}).json()["total"] == 0


def test_import_creates_updates_and_creates_categories(client, admin):
    h = admin["headers"]
    r = do_import(client, h, CSV_OK).json()
    assert r["created"] == 1 and r["updated"] == 1 and r["errors"] == []
    rain = client.get("/api/vocabulary", headers=h, params={"q": "rain"}).json()["items"][0]
    assert rain["verified"] and rain["category_slug"] == "weather"
    water = client.get(f"/api/vocabulary/{sign_id(client, h, 'WATER')}", headers=h).json()
    assert "h2o" in water["aliases"] and water["meaning"] == "Water."  # blank cells keep existing values
    assert client.post("/api/translate/text-to-sign", headers=h, json={"text": "raining", "save": False}).json()["gloss"] == "RAIN"


def test_import_is_all_or_nothing_with_row_numbers(client, admin):
    bad = b"label,gloss,kind,aliases,meaning\nSNOW,Snow,word,snow,Frozen rain.\n,NoLabel,word,,x\nHAIL,Hail,blob,,Ice.\nSLEET,Sleet,word,hello,Wet snow.\n"
    r = do_import(client, admin["headers"], bad).json()
    rows = {e["row"]: e["message"] for e in r["errors"]}
    assert set(rows) == {3, 4, 5}
    assert "kind" in rows[4] and "HELLO" in rows[5]
    assert r["created"] == 0 and r["skipped"] == 4
    assert client.get("/api/vocabulary", headers=admin["headers"], params={"q": "snow"}).json()["total"] == 0


def test_import_json_and_invalid_files(client, admin):
    h = admin["headers"]
    payload = json.dumps([{"label": "SUN", "gloss": "Sun", "meaning": "The star at the centre of our solar system.", "aliases": ["sun", "sunny"]}]).encode()
    r = client.post("/api/admin/vocabulary/import", headers=h, files={"file": ("v.json", payload, "application/json")}).json()
    assert r["created"] == 1
    assert do_import(client, h, b"\xff\xfe\x00bad", name="v.csv").status_code == 400
    assert do_import(client, h, b"not json", name="v.json").status_code == 400
    assert do_import(client, h, b"a,b\n1,2", name="v.csv").json()["error"] == "invalid_file"
    assert do_import(client, h, b"label\nX", name="v.xlsx").json()["error"] == "invalid_file"


# ---------------------------------------------------------------- asset upload / retrieval / delete
def upload(client, h, sid, kind, name, data, source="Recorded by project team", license="CC BY 4.0"):
    return client.post(f"/api/admin/vocabulary/{sid}/assets", headers=h, data={"kind": kind, "source": source, "license": license}, files={"file": (name, data, "application/octet-stream")})


def test_upload_image_video_animation_then_delete(client, admin):
    h = admin["headers"]
    sid = sign_id(client, h, "WATER")
    img = upload(client, h, sid, "image", "water.png", PNG)
    assert img.status_code == 201, img.text
    vid = upload(client, h, sid, "video", "water.mp4", MP4)
    assert vid.status_code == 201
    anim = upload(client, h, sid, "animation", "water.json", json.dumps(ANIM).encode())
    assert anim.status_code == 201
    d = client.get(f"/api/vocabulary/{sid}", headers=h).json()
    assert d["has_image"] and d["has_video"] and d["has_animation"] and len(d["assets"]) == 4  # + seeded schematic animation
    media = client.get(img.json()["url"])
    assert media.status_code == 200 and media.content == PNG and media.headers["content-type"] == "image/png"
    path = os.path.join(get_settings().media_dir, img.json()["url"].rsplit("/", 1)[1])
    assert os.path.exists(path)
    assert client.delete(f"/api/admin/assets/{img.json()['id']}", headers=h).status_code == 200
    assert not os.path.exists(path) and client.get(img.json()["url"]).status_code == 404
    assert client.get("/api/admin/stats", headers=h).json()["content"]["with_video"] == 1


@pytest.mark.parametrize(
    "kind,name,data,code",
    [
        ("image", "x.svg", b"<svg onload=alert(1)>", "invalid_format"),
        ("image", "x.png", b"GIF89a fake", "invalid_content"),
        ("video", "x.mp4", b"\x00" * 64, "invalid_content"),
        ("video", "x.avi", MP4, "invalid_format"),
        ("animation", "x.json", b'{"format":"other"}', "invalid_animation"),
        ("animation", "x.json", json.dumps({**ANIM, "keyframes": [{"t": 0, "right": {"x": 150, "y": 0}}]}).encode(), "invalid_animation"),
        ("image", "x.png", b"", "empty_file"),
    ],
)
def test_upload_validation(client, admin, kind, name, data, code):
    sid = sign_id(client, admin["headers"], "WATER")
    r = upload(client, admin["headers"], sid, kind, name, data)
    assert r.status_code == 400 and r.json()["error"] == code


def test_upload_requires_source_and_license_and_size_limit(client, admin, monkeypatch):
    h = admin["headers"]
    sid = sign_id(client, h, "WATER")
    assert upload(client, h, sid, "image", "a.png", PNG, source="", license="").json()["error"] == "missing_license"
    monkeypatch.setattr(get_settings(), "max_image_mb", 0)
    assert upload(client, h, sid, "image", "a.png", PNG).json()["error"] == "file_too_large"
    assert upload(client, h, 99999, "image", "a.png", PNG).status_code in (400, 404)


# ---------------------------------------------------------------- users
def test_admin_user_management(client, admin, user):
    h = admin["headers"]
    listing = client.get("/api/admin/users", headers=h, params={"q": "alice"}).json()
    assert listing["total"] == 1 and listing["items"][0]["role"] == "learner"
    uid = listing["items"][0]["id"]
    assert client.patch(f"/api/admin/users/{uid}", headers=h, json={"role": "admin"}).json()["role"] == "admin"
    assert client.get("/api/admin/stats", headers=user["headers"]).status_code == 200  # promoted user is now admin
    client.patch(f"/api/admin/users/{uid}", headers=h, json={"role": "learner", "is_active": False})
    assert client.get("/api/auth/me", headers=user["headers"]).status_code == 401  # deactivated
    assert client.post("/api/auth/login", json={"identifier": "alice", "password": "Password123"}).status_code == 401
    assert client.patch(f"/api/admin/users/{uid}", headers=h, json={"role": "superuser"}).status_code == 422
    assert client.patch("/api/admin/users/99999", headers=h, json={"is_active": True}).status_code == 404


def test_admin_cannot_demote_or_deactivate_self(client, admin):
    r = client.patch(f"/api/admin/users/{admin['id']}", headers=admin["headers"], json={"role": "learner"})
    assert r.status_code == 400 and r.json()["error"] == "self_change"
    assert client.patch(f"/api/admin/users/{admin['id']}", headers=admin["headers"], json={"is_active": False}).status_code == 400
