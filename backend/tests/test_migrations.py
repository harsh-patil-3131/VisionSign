"""Database migration tests (Alembic) and the animation format."""
import os
import sqlite3
import subprocess
import sys

import numpy as np
import pytest

from app.seed.animations import ANIMATIONS
from app.vision.animation import AnimationError, keypoints_to_animation, validate_animation

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V1, V2 = "8bc4254a2a1f", "9f29fb3c663a"


def alembic(db_path: str, *args: str) -> None:
    env = {**os.environ, "DATABASE_URL": f"sqlite:///{db_path}"}
    r = subprocess.run([sys.executable, "-m", "alembic", *args], cwd=BACKEND, env=env, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]


def tables(db_path: str) -> set[str]:
    with sqlite3.connect(db_path) as c:
        return {r[0] for r in c.execute("select name from sqlite_master where type='table'")}


def test_fresh_database_upgrade_to_head(tmp_path):
    db = str(tmp_path / "fresh.db")
    alembic(db, "upgrade", "head")
    assert {"users", "signs", "categories", "sign_assets", "favorites", "translation_history", "quick_phrases"} <= tables(db)


def test_upgrade_from_v1_keeps_data_and_marks_recognition_signs(tmp_path):
    db = str(tmp_path / "v1.db")
    alembic(db, "upgrade", V1)
    with sqlite3.connect(db) as c:
        c.execute("insert into units (id, \"order\", title, description) values (1, 1, 'Basic', '')")
        c.execute("insert into lessons (id, unit_id, \"order\", title, description, xp_reward) values (1, 1, 1, 'Hello', '', 10)")
        c.execute("insert into signs (id, lesson_id, label, gloss, meaning, how_to, handshape, movement, tips) values (1, 1, 'HELLO', 'Hello', 'hi', 'x', '', 'dynamic', '')")
        c.execute("insert into users (id, email, username, display_name, password_hash, is_verified, is_active, created_at) values (1, 'a@b.c', 'a', 'A', 'h', 0, 1, '2026-01-01')")
    alembic(db, "upgrade", "head")
    with sqlite3.connect(db) as c:
        assert c.execute("select recognition_supported, verified, kind, lesson_id from signs where id=1").fetchone() == (1, 0, "word", 1)
        assert c.execute("select role from users where id=1").fetchone() == ("learner",)


def test_downgrade_to_v1_and_back(tmp_path):
    db = str(tmp_path / "down.db")
    alembic(db, "upgrade", "head")
    alembic(db, "downgrade", V1)
    assert "sign_assets" not in tables(db) and "categories" not in tables(db)
    alembic(db, "upgrade", "head")
    assert "sign_assets" in tables(db)


def test_models_match_migrations(tmp_path):
    """Autogenerate against a migrated database must find no differences (models and migrations in sync)."""
    db = str(tmp_path / "sync.db")
    alembic(db, "upgrade", "head")
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext
    from sqlalchemy import create_engine

    from app.db.session import Base

    engine = create_engine(f"sqlite:///{db}")
    with engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    engine.dispose()
    assert diff == []


# ---------------------------------------------------------------- animation format
@pytest.mark.parametrize("label", sorted(ANIMATIONS))
def test_seeded_animations_are_valid(label):
    data = validate_animation(ANIMATIONS[label])
    assert data["schematic"] is True and data["sign"] == label and len(data["keyframes"]) >= 3


@pytest.mark.parametrize(
    "bad",
    [
        [],
        {"format": "x", "keyframes": [{"t": 0}]},
        {"format": "visionsign-anim/1", "keyframes": []},
        {"format": "visionsign-anim/1", "keyframes": [{"t": 1}, {"t": 0.5}]},
        {"format": "visionsign-anim/1", "keyframes": [{"t": 0, "right": {"x": 10, "y": 10, "shape": "claw"}}]},
        {"format": "visionsign-anim/1", "keyframes": [{"t": 0, "left": {"x": -1, "y": 10}}]},
        {"format": "visionsign-anim/1", "keyframes": [{"t": 99}]},
    ],
)
def test_invalid_animations_rejected(bad):
    with pytest.raises(AnimationError):
        validate_animation(bad)


def test_keypoints_to_animation_conversion():
    seq = np.zeros((10, 1662), dtype=np.float32)
    pose = seq[:, :132].reshape(10, 33, 4)
    pose[:, 11, :] = [0.6, 0.4, 0, 1]  # person's left shoulder (viewer's right)
    pose[:, 12, :] = [0.4, 0.4, 0, 1]  # person's right shoulder
    pose[:, 16, :] = [0.35, 0.2, 0, 1]  # right wrist raised, visible
    pose[:, 15, :] = [0.65, 0.7, 0, 0.1]  # left wrist not visible
    seq[:, :132] = pose.reshape(10, 132)
    anim = keypoints_to_animation(seq, fps=5, sign="HELLO")
    kf = anim["keyframes"]
    assert len(kf) == 10 and kf[1]["t"] == 0.2
    assert kf[0]["right"]["x"] < 50 and kf[0]["right"]["y"] < 42 and kf[0]["left"] is None
    with pytest.raises(AnimationError):
        keypoints_to_animation(np.zeros((5, 10)))
    with pytest.raises(AnimationError):
        keypoints_to_animation(np.zeros((5, 1662), dtype=np.float32))  # no shoulders detected
