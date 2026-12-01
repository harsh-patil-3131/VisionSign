"""Attach the extra schematic animations (app/seed/animations_extra.py) to signs that have no animation yet.

Run from backend/:
    python -m scripts.add_animations            # add only where a sign has no animation (safe to repeat)
    python -m scripts.add_animations --replace  # also replace existing project-authored animations of these signs
Signs that already have an animation (e.g. one you uploaded or recorded) are never touched without --replace,
and --replace only removes assets whose licence is 'Project-authored'.
"""
import argparse
import json

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import Sign, SignAsset
from app.seed.animations_extra import EXTRA
from app.services import asset_service
from app.vision.animation import validate_animation

SOURCE = "VisionSign project team (schematic, approximate; not verified by an ASL expert)"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--replace", action="store_true")
    args = ap.parse_args()
    added = replaced = skipped = missing = 0
    with SessionLocal() as db:
        for label, data in EXTRA.items():
            validate_animation(data)
            sign = db.scalar(select(Sign).where(Sign.label == label))
            if sign is None:
                print(f"no such sign: {label}")
                missing += 1
                continue
            existing = db.scalars(select(SignAsset).where(SignAsset.sign_id == sign.id, SignAsset.kind == "animation")).all()
            if existing and not args.replace:
                skipped += 1
                continue
            if existing:
                if any((a.license or "") != "Project-authored" for a in existing):
                    print(f"kept your own animation: {label}")
                    skipped += 1
                    continue
                for a in existing:
                    db.delete(a)
                db.commit()
                replaced += 1
            asset_service.add_asset(
                db, sign, "animation", f"{label.lower().replace(' ', '_')}.json", json.dumps(data).encode(),
                source=SOURCE, license="Project-authored", user_id=None,
            )
            added += 1
    print(f"added {added} (of which replaced {replaced}), skipped {skipped}, signs not found {missing}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
