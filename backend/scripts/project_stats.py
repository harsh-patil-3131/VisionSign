"""Print the real project statistics from the database (used for the final report).

    python -m scripts.project_stats [--json]
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.db.session import SessionLocal  # noqa: E402
from app.services import admin_service, vocabulary_service  # noqa: E402


def main() -> None:
    with SessionLocal() as db:
        stats = admin_service.stats(db)
        cats = vocabulary_service.list_categories(db)
    if "--json" in sys.argv:
        print(json.dumps({"stats": stats.model_dump(), "categories": [c.model_dump() for c in cats]}, indent=2))
        return
    c = stats.content
    rows = [
        ("Total vocabulary entries", c.total_entries),
        ("  words / phrases / letters", f"{c.words} / {c.phrases} / {c.letters}"),
        ("Categories", c.categories),
        ("Verified signs (admin-reviewed)", c.verified),
        ("Signs with written instructions", c.with_instructions),
        ("Signs with videos", c.with_video),
        ("Signs with animations", c.with_animation),
        ("Signs with images", c.with_image),
        ("Recognition-supported signs", c.recognition_supported),
        ("Fingerspelling letters", c.fingerspelling_letters),
        ("Entries with no asset at all", c.missing_any_asset),
        ("Entries missing a video", c.missing_video),
        ("Entries missing an animation", c.missing_animation),
        ("Entries missing an image", c.missing_image),
        ("Roadmap (lesson) signs", c.lesson_signs),
    ]
    width = max(len(r[0]) for r in rows)
    for name, value in rows:
        print(f"{name:<{width}}  {value}")
    print("\nCategories:")
    for cat in cats:
        print(f"  {cat.name:<22} {cat.sign_count}")


if __name__ == "__main__":
    main()
