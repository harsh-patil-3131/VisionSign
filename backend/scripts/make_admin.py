"""Give an existing account the admin role:  python -m scripts.make_admin <email-or-username>"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import or_, select  # noqa: E402

from app.db.session import SessionLocal  # noqa: E402
from app.models import User  # noqa: E402


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    ident = sys.argv[1].strip().lower()
    with SessionLocal() as db:
        user = db.scalar(select(User).where(or_(User.email == ident, User.username == ident)))
        if user is None:
            print(f"No user '{ident}'")
            return 1
        user.role = "admin"
        db.commit()
        print(f"{user.username} is now an admin")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
