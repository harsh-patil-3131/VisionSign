"""Vocabulary (VisionSign 2.0): categories, search / filters / pagination, detail, admin edits and bulk import."""
import csv
import io
import json
import math
import re

from sqlalchemy import and_, case, exists, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import BadRequest, Conflict, NotFound
from app.models import Category, Favorite, Sign, SignAsset
from app.schemas.vocabulary import (
    AssetOut,
    CategoryOut,
    ImportResult,
    ImportRowError,
    VocabDetail,
    VocabItem,
    VocabPage,
    VocabPatch,
    VocabWrite,
    clean_aliases,
)

MEDIA_URL_PREFIX = "/media/"


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower().replace("&", "and")).strip("-")[:60]


def asset_out(a: SignAsset) -> AssetOut:
    return AssetOut(
        id=a.id,
        kind=a.kind,
        url=MEDIA_URL_PREFIX + a.filename,
        mime_type=a.mime_type,
        size_bytes=a.size_bytes,
        source=a.source,
        license=a.license,
        created_at=a.created_at,
    )


def _has_kind(kind: str):
    return exists().where(SignAsset.sign_id == Sign.id, SignAsset.kind == kind)


def to_item(sign: Sign, favorites: set[int] | None = None) -> VocabItem:
    kinds = {a.kind for a in sign.assets}
    return VocabItem(
        id=sign.id,
        label=sign.label,
        gloss=sign.gloss,
        kind=sign.kind,
        meaning=sign.meaning,
        category_slug=sign.category.slug if sign.category else None,
        category_name=sign.category.name if sign.category else None,
        verified=sign.verified,
        recognition_supported=sign.recognition_supported,
        has_instructions=bool(sign.how_to.strip()),
        has_video="video" in kinds,
        has_animation="animation" in kinds,
        has_image="image" in kinds,
        is_favorite=bool(favorites and sign.id in favorites),
        lesson_id=sign.lesson_id,
    )


def to_detail(sign: Sign, favorites: set[int] | None = None) -> VocabDetail:
    return VocabDetail(
        **to_item(sign, favorites).model_dump(),
        aliases=[a for a in sign.aliases.split("|") if a],
        how_to=sign.how_to,
        handshape=sign.handshape,
        movement=sign.movement,
        tips=sign.tips,
        source=sign.source,
        content_license=sign.content_license,
        assets=[asset_out(a) for a in sign.assets],
        updated_at=sign.updated_at,
    )


def favorite_ids(db: Session, user_id: int | None) -> set[int]:
    if user_id is None:
        return set()
    return set(db.scalars(select(Favorite.sign_id).where(Favorite.user_id == user_id)))


# ---------------------------------------------------------------- read
def list_categories(db: Session) -> list[CategoryOut]:
    counts = dict(db.execute(select(Sign.category_id, func.count(Sign.id)).group_by(Sign.category_id)).all())
    return [
        CategoryOut(id=c.id, slug=c.slug, name=c.name, description=c.description, sign_count=counts.get(c.id, 0))
        for c in db.scalars(select(Category).order_by(Category.order, Category.name))
    ]


def get_category(db: Session, slug: str) -> CategoryOut:
    for c in list_categories(db):
        if c.slug == slug:
            return c
    raise NotFound("Category not found")


def search(
    db: Session,
    user_id: int | None,
    *,
    q: str | None = None,
    category: str | None = None,
    kind: str | None = None,
    has_video: bool | None = None,
    has_animation: bool | None = None,
    has_image: bool | None = None,
    verified: bool | None = None,
    recognition: bool | None = None,
    favorites_only: bool = False,
    page: int = 1,
    page_size: int = 24,
) -> VocabPage:
    conds = []
    rank = None
    if q and q.strip():
        term = q.strip().lower()
        like = f"%{term}%"
        conds.append(
            or_(
                func.lower(Sign.gloss).like(like),
                func.lower(Sign.label).like(like),
                func.lower(Sign.aliases).like(like),
                func.lower(Sign.meaning).like(like),
            )
        )
        # relevance: exact gloss/label, then prefix, then alias match, then anything else
        rank = case(
            (or_(func.lower(Sign.gloss) == term, func.lower(Sign.label) == term), 0),
            (or_(func.lower(Sign.gloss).like(f"{term}%"), func.lower(Sign.label).like(f"{term}%")), 1),
            (func.lower(Sign.aliases).like(like), 2),
            else_=3,
        )
    if category:
        conds.append(Sign.category.has(Category.slug == category))
    if kind:
        conds.append(Sign.kind == kind)
    for flag, k in ((has_video, "video"), (has_animation, "animation"), (has_image, "image")):
        if flag is not None:
            conds.append(_has_kind(k) if flag else ~_has_kind(k))
    if verified is not None:
        conds.append(Sign.verified.is_(verified))
    if recognition is not None:
        conds.append(Sign.recognition_supported.is_(recognition))
    if favorites_only and user_id is not None:
        conds.append(exists().where(Favorite.sign_id == Sign.id, Favorite.user_id == user_id))
    where = and_(*conds) if conds else True

    total = db.scalar(select(func.count(Sign.id)).where(where)) or 0
    pages = max(1, math.ceil(total / page_size))
    order = [Sign.kind == "letter", Sign.gloss]  # letters after words, then alphabetical
    if rank is not None:
        order.insert(0, rank)
    stmt = (
        select(Sign)
        .where(where)
        .options(selectinload(Sign.assets), selectinload(Sign.category))
        .order_by(*order)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    favs = favorite_ids(db, user_id)
    items = [to_item(s, favs) for s in db.scalars(stmt)]
    return VocabPage(items=items, total=total, page=page, page_size=page_size, pages=pages)


def load_sign(db: Session, sign_id: int) -> Sign:
    sign = db.scalar(
        select(Sign).where(Sign.id == sign_id).options(selectinload(Sign.assets), selectinload(Sign.category))
    )
    if sign is None:
        raise NotFound("Sign not found")
    return sign


def detail(db: Session, user_id: int | None, sign_id: int) -> VocabDetail:
    return to_detail(load_sign(db, sign_id), favorite_ids(db, user_id))


# ---------------------------------------------------------------- write (admin)
def _category_for(db: Session, slug_or_name: str | None, create: bool = False) -> Category | None:
    if not slug_or_name:
        return None
    slug = slugify(slug_or_name)
    cat = db.scalar(select(Category).where(Category.slug == slug))
    if cat is None:
        if not create:
            raise BadRequest(f"Unknown category '{slug_or_name}'", code="unknown_category")
        order = (db.scalar(select(func.max(Category.order))) or 0) + 1
        cat = Category(slug=slug, name=slug_or_name.strip(), description="", order=order)
        db.add(cat)
        db.flush()
    return cat


def _alias_conflicts(db: Session, aliases: list[str], exclude_id: int | None) -> list[str]:
    if not aliases:
        return []
    taken: dict[str, str] = {}
    for sid, label, alias_str in db.execute(select(Sign.id, Sign.label, Sign.aliases)):
        if sid == exclude_id:
            continue
        for a in alias_str.split("|"):
            if a:
                taken[a] = label
    return [f"'{a}' (used by {taken[a]})" for a in aliases if a in taken]


def create(db: Session, data: VocabWrite) -> VocabDetail:
    if db.scalar(select(Sign.id).where(Sign.label == data.label)):
        raise Conflict(f"A sign with label '{data.label}' already exists")
    conflicts = _alias_conflicts(db, data.aliases, None)
    if conflicts:
        raise Conflict("Alias already used: " + ", ".join(conflicts))
    sign = Sign(
        label=data.label,
        gloss=data.gloss.strip(),
        kind=data.kind,
        category=_category_for(db, data.category_slug),
        aliases="|".join(data.aliases),
        meaning=data.meaning.strip(),
        how_to=data.how_to.strip(),
        handshape=data.handshape.strip(),
        movement=data.movement,
        tips=data.tips.strip(),
        verified=data.verified,
        source=data.source.strip(),
        content_license=data.content_license.strip(),
    )
    db.add(sign)
    db.commit()
    return detail(db, None, sign.id)


def update(db: Session, sign_id: int, data: VocabPatch) -> VocabDetail:
    sign = load_sign(db, sign_id)
    values = data.model_dump(exclude_unset=True)
    if "aliases" in values:
        conflicts = _alias_conflicts(db, values["aliases"], sign.id)
        if conflicts:
            raise Conflict("Alias already used: " + ", ".join(conflicts))
        sign.aliases = "|".join(values.pop("aliases"))
    if "category_slug" in values:
        sign.category = _category_for(db, values.pop("category_slug"))
    for key, value in values.items():
        setattr(sign, key, value.strip() if isinstance(value, str) else value)
    db.commit()
    return detail(db, None, sign.id)


def delete(db: Session, sign_id: int) -> None:
    sign = load_sign(db, sign_id)
    if sign.lesson_id is not None:
        raise BadRequest("This sign is part of a lesson and cannot be deleted", code="sign_in_lesson")
    from app.services import asset_service

    for a in list(sign.assets):
        asset_service.remove_file(a.filename)
    db.delete(sign)
    db.commit()


# ---------------------------------------------------------------- bulk import
IMPORT_FIELDS = ["label", "gloss", "category", "kind", "aliases", "meaning", "handshape", "movement", "how_to", "tips", "verified", "source", "license"]


def parse_import(content: bytes, filename: str) -> list[dict]:
    """CSV (header row; aliases separated by '|') or JSON (list of objects)."""
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise BadRequest("File must be UTF-8 encoded", code="invalid_file") from exc
    name = filename.lower()
    if name.endswith(".json"):
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise BadRequest(f"Invalid JSON: {exc.msg} (line {exc.lineno})", code="invalid_file") from exc
        if not isinstance(data, list) or not all(isinstance(r, dict) for r in data):
            raise BadRequest("JSON must be a list of objects", code="invalid_file")
        return data
    if name.endswith(".csv"):
        reader = csv.DictReader(io.StringIO(text))
        if not reader.fieldnames or "label" not in reader.fieldnames:
            raise BadRequest("CSV must have a header row including 'label'", code="invalid_file")
        return list(reader)
    raise BadRequest("Only .csv and .json files can be imported", code="invalid_file")


def _as_bool(v) -> bool:
    return str(v).strip().lower() in {"1", "true", "yes", "y"}


def import_rows(db: Session, rows: list[dict], dry_run: bool = False, max_rows: int = 5000, first_row: int = 2) -> ImportResult:
    """Upsert by label. Empty optional cells never overwrite existing values. All-or-nothing on errors."""
    if len(rows) > max_rows:
        raise BadRequest(f"Too many rows (max {max_rows})", code="too_many_rows")
    created = updated = skipped = 0
    errors: list[ImportRowError] = []
    existing = {s.label: s for s in db.scalars(select(Sign))}
    alias_owner: dict[str, str] = {}
    for s in existing.values():
        for a in s.aliases.split("|"):
            if a:
                alias_owner[a] = s.label
    seen_labels: set[str] = set()

    for i, raw in enumerate(rows, start=first_row):  # CSV: line numbers (header = 1); JSON: item numbers
        row = {k.strip().lower(): (v if v is not None else "") for k, v in raw.items() if isinstance(k, str)}
        label = " ".join(str(row.get("label", "")).strip().upper().split())
        try:
            if not label or len(label) > 40:
                raise ValueError("label is required (max 40 characters)")
            if label in seen_labels:
                raise ValueError("duplicate label in file")
            seen_labels.add(label)
            kind = str(row.get("kind", "") or "").strip().lower()
            if kind and kind not in ("word", "phrase", "letter"):
                raise ValueError("kind must be word, phrase or letter")
            movement = str(row.get("movement", "") or "").strip().lower()
            if movement and movement not in ("static", "dynamic"):
                raise ValueError("movement must be static or dynamic")
            raw_aliases = row.get("aliases", "")
            aliases = clean_aliases(raw_aliases if isinstance(raw_aliases, list) else str(raw_aliases).split("|"))
            for a in aliases:
                owner = alias_owner.get(a)
                if owner and owner != label:
                    raise ValueError(f"alias '{a}' is already used by {owner}")
            text = {k: str(row.get(k, "") or "").replace("\\n", "\n").strip() for k in ("gloss", "meaning", "handshape", "how_to", "tips", "source", "license")}
            for k, limit in (("gloss", 60), ("handshape", 120), ("source", 200), ("license", 80)):
                if len(text[k]) > limit:
                    raise ValueError(f"{k} is longer than {limit} characters")
            sign = existing.get(label)
            if sign is None:
                if not text["gloss"] or not text["meaning"]:
                    raise ValueError("gloss and meaning are required for new signs")
                sign = Sign(label=label, gloss=text["gloss"], meaning=text["meaning"], kind=kind or "word", aliases="", how_to="", handshape="", movement=movement or "dynamic", tips="")
                created += 1
                if not dry_run:
                    db.add(sign)
                existing[label] = sign
            else:
                updated += 1
            changes = {
                "gloss": text["gloss"], "meaning": text["meaning"], "handshape": text["handshape"],
                "how_to": text["how_to"], "tips": text["tips"], "source": text["source"],
                "content_license": text["license"], "kind": kind, "movement": movement,
            }
            for key, value in changes.items():
                if value:
                    setattr(sign, key, value)
            if aliases:
                merged = clean_aliases([a for a in sign.aliases.split("|") if a] + aliases)
                sign.aliases = "|".join(merged)
                for a in aliases:
                    alias_owner[a] = label
            if str(row.get("verified", "")).strip():
                sign.verified = _as_bool(row["verified"])
            cat_name = str(row.get("category", "") or "").strip()
            if cat_name:
                sign.category = _category_for(db, cat_name, create=True)
        except (ValueError, BadRequest) as exc:
            errors.append(ImportRowError(row=i, label=label or None, message=str(getattr(exc, "message", exc))))
    if errors or dry_run:
        db.rollback()
        if errors:
            created = updated = 0
            skipped = len(rows)
    else:
        db.commit()
    return ImportResult(dry_run=dry_run, created=created, updated=updated, skipped=skipped, errors=errors)
