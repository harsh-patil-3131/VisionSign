"""Import vocabulary from a CSV or JSON file (same rules as the admin import page).

    python -m scripts.import_vocabulary path\to\signs.csv [--dry-run]

CSV columns: label,gloss,category,kind,aliases,meaning,handshape,movement,how_to,tips,verified,source,license
(aliases separated by '|', "\n" in how_to = new line). Rows are matched by label (create or update).
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.db.session import SessionLocal  # noqa: E402
from app.services import vocabulary_service  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("file")
    p.add_argument("--dry-run", action="store_true", help="validate only, save nothing")
    args = p.parse_args()
    with open(args.file, "rb") as f:
        data = f.read()
    with SessionLocal() as db:
        rows = vocabulary_service.parse_import(data, args.file)
        first = 1 if args.file.lower().endswith(".json") else 2
        result = vocabulary_service.import_rows(db, rows, dry_run=args.dry_run, first_row=first)
    print(f"created={result.created} updated={result.updated} skipped={result.skipped} dry_run={result.dry_run}")
    for e in result.errors:
        print(f"  row {e.row} ({e.label}): {e.message}")
    return 1 if result.errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
