"""Seed the database (idempotent - safe to run repeatedly).

    python -m app.seed            # learning content + vocabulary + alphabet + schematic animations + quick phrases
    python -m app.seed --demo     # + demo learner accounts with progress and one admin account
"""
import argparse
import json
import logging
import os

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import Lesson, Sign, SignAsset, Unit, User, UserStats
from app.seed.animations import ANIMATIONS
from app.seed.content import UNITS

log = logging.getLogger("visionsign.seed")

SEED_DIR = os.path.dirname(os.path.abspath(__file__))
VOCABULARY_CSV = os.path.join(SEED_DIR, "data", "vocabulary.csv")

# Demo accounts (development / demonstration only). Also listed in README.md.
DEMO_PASSWORD = "Visionsign@2026"
DEMO_USERS = [
    # username, display name, email, number of lessons to mark completed, role
    ("learner", "Learner", "learner@visionsign.dev", 3, "learner"),
    ("aman", "Aman", "aman@visionsign.dev", 7, "learner"),
    ("kshitij", "Kshitij", "kshitij@visionsign.dev", 5, "learner"),
    ("priya", "Priya", "priya@visionsign.dev", 2, "learner"),
    ("admin", "Admin", "admin@visionsign.dev", 0, "admin"),
]


def seed_content(db: Session) -> None:
    """Units, lessons and the 15 roadmap signs (Table 4.4). These are the recognition-supported signs."""
    for u_order, u in enumerate(UNITS, start=1):
        unit = db.scalar(select(Unit).where(Unit.order == u_order))
        if unit is None:
            unit = Unit(order=u_order, title=u["title"], description=u["description"])
            db.add(unit)
            db.flush()
        else:
            unit.title, unit.description = u["title"], u["description"]
        for l_order, s in enumerate(u["signs"], start=1):
            lesson = db.scalar(select(Lesson).where(Lesson.unit_id == unit.id, Lesson.order == l_order))
            if lesson is None:
                lesson = Lesson(unit_id=unit.id, order=l_order, title=s["gloss"], description=s["meaning"], xp_reward=10)
                db.add(lesson)
                db.flush()
            sign = db.scalar(select(Sign).where(Sign.label == s["label"]))
            fields = {k: s[k] for k in ("gloss", "meaning", "how_to", "handshape", "movement", "tips")}
            if sign is None:
                db.add(Sign(lesson_id=lesson.id, label=s["label"], recognition_supported=True, **fields))
            else:
                sign.lesson_id = lesson.id
                sign.recognition_supported = True
                for k, v in fields.items():
                    setattr(sign, k, v)
    db.commit()
    log.info("Seeded %d units / %d lesson signs", len(UNITS), sum(len(u["signs"]) for u in UNITS))


def seed_vocabulary(db: Session) -> None:
    """Dictionary vocabulary + A-Z fingerspelling letters from data/vocabulary.csv (via the import service)."""
    from app.services import vocabulary_service

    with open(VOCABULARY_CSV, "rb") as f:
        rows = vocabulary_service.parse_import(f.read(), VOCABULARY_CSV)
    result = vocabulary_service.import_rows(db, rows)
    if result.errors:
        for e in result.errors:
            log.error("vocabulary.csv row %s (%s): %s", e.row, e.label, e.message)
        raise SystemExit("Vocabulary seed failed")
    log.info("Vocabulary: %d created, %d updated", result.created, result.updated)


def seed_animations(db: Session) -> None:
    """Attach the schematic animations to the 15 roadmap signs (skipped if a sign already has an animation)."""
    from app.services import asset_service

    added = 0
    for label, data in ANIMATIONS.items():
        sign = db.scalar(select(Sign).where(Sign.label == label))
        if sign is None:
            continue
        if db.scalar(select(SignAsset.id).where(SignAsset.sign_id == sign.id, SignAsset.kind == "animation")):
            continue
        asset_service.add_asset(
            db, sign, "animation", f"{label.lower().replace(' ', '_')}.json", json.dumps(data).encode(),
            source="VisionSign project team (schematic, authored from the written instructions)",
            license="Project-authored", user_id=None,
        )
        added += 1
    log.info("Schematic animations added: %d", added)


def seed_demo(db: Session) -> None:
    """Create demo accounts and give learners progress through the real service layer."""
    from app.services import learning_service

    lessons = learning_service.ordered_lessons(learning_service.load_units(db))
    for username, display, email, n_lessons, role in DEMO_USERS:
        if db.scalar(select(User).where(User.username == username)):
            continue
        user = User(
            email=email, username=username, display_name=display, password_hash=hash_password(DEMO_PASSWORD),
            is_verified=True, role=role,
        )
        user.stats = UserStats()
        db.add(user)
        db.commit()
        for lesson in lessons[:n_lessons]:
            learning_service.start_lesson(db, user.id, lesson.id)
            sign = lesson.signs[0]
            learning_service.record_lesson_attempt(
                db, user.id, sign, predicted_label=sign.label, confidence=0.8, votes=3, provider="demo-seed"
            )
        log.info("Demo %s %s created with %d completed lessons", role, username, n_lessons)


def seed_all(db: Session, demo: bool = False) -> None:
    from app.services.communication_service import seed_default_phrases

    seed_content(db)
    seed_vocabulary(db)
    seed_animations(db)
    seed_default_phrases(db)
    if demo:
        seed_demo(db)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Seed VisionSign data")
    parser.add_argument("--demo", action="store_true", help="also create demo accounts (4 learners + 1 admin)")
    args = parser.parse_args()
    with SessionLocal() as db:
        seed_all(db, demo=args.demo)


if __name__ == "__main__":
    main()
