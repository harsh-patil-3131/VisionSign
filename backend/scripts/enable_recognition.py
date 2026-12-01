"""Turn camera recognition on/off for signs, so they appear in Admin > Training data and are accepted by the recogniser.

Run from backend/:
    python -m scripts.enable_recognition AGAIN "GOOD AFTERNOON"     # enable
    python -m scripts.enable_recognition --off AGAIN                # disable
    python -m scripts.enable_recognition --all                      # enable EVERY sign in the vocabulary
    python -m scripts.enable_recognition --off --all                # disable every sign
    python -m scripts.enable_recognition --list                     # show what is enabled
Labels are the capitalised label shown after the sign name (e.g. AGAIN, THANK YOU); matching ignores case.
"""
import argparse

from app.db.session import SessionLocal
from app.models import Sign


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("labels", nargs="*")
    ap.add_argument("--off", action="store_true", help="disable instead of enable")
    ap.add_argument("--all", action="store_true", help="apply to every sign in the vocabulary")
    ap.add_argument("--list", action="store_true", help="list recognition-enabled signs")
    args = ap.parse_args()

    with SessionLocal() as db:
        if args.all:
            n = db.query(Sign).update({Sign.recognition_supported: not args.off}, synchronize_session=False)
            db.commit()
            print(f"{'disabled' if args.off else 'enabled'} recognition for all {n} signs")
            return 0
        if args.list or not args.labels:
            rows = db.query(Sign.label).filter(Sign.recognition_supported.is_(True)).order_by(Sign.id).all()
            print(f"{len(rows)} enabled: {[r[0] for r in rows]}")
            return 0
        for raw in args.labels:
            sign = db.query(Sign).filter(Sign.label.ilike(raw.strip())).first()
            if sign is None:
                print(f"NOT FOUND: '{raw}'  (check the spelling against Admin > Vocabulary)")
                continue
            sign.recognition_supported = not args.off
            print(f"{'disabled' if args.off else 'enabled '}: {sign.label}")
        db.commit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
