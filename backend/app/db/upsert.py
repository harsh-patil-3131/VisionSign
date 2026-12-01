"""Race-safe 'create if missing' for rows protected by a unique constraint (SQLite and PostgreSQL)."""
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.orm import Session


def insert_ignore(db: Session, model, rows: list[dict]) -> None:
    """INSERT ... ON CONFLICT DO NOTHING. Concurrent requests creating the same row no longer fail."""
    if not rows:
        return
    dialect = db.get_bind().dialect.name
    if dialect == "postgresql":
        stmt = postgresql.insert(model).values(rows).on_conflict_do_nothing()
    elif dialect == "sqlite":
        stmt = sqlite.insert(model).values(rows).on_conflict_do_nothing()
    else:  # pragma: no cover - other databases are not supported by the report
        raise RuntimeError(f"Unsupported database dialect: {dialect}")
    db.execute(stmt)
