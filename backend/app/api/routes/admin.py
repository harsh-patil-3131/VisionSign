"""Admin-only APIs (role 'admin'): statistics, vocabulary management, import, assets and users."""
from typing import Literal

from fastapi import APIRouter, File, Form, Query, UploadFile, status
from pydantic import BaseModel

from app.core.config import get_settings
from app.core.deps import DB, AdminUser
from app.core.errors import BadRequest
from app.schemas.auth import MessageOut
from app.schemas.vocabulary import AssetOut, ImportResult, VocabDetail, VocabPage, VocabPatch, VocabWrite
from app.services import admin_service, asset_service, dataset_service, vocabulary_service

router = APIRouter(prefix="/api/admin", tags=["Admin"])


class UserPatch(BaseModel):
    role: Literal["learner", "admin"] | None = None
    is_active: bool | None = None


async def _read_limited(upload: UploadFile, limit: int) -> bytes:
    data = await upload.read(limit + 1)
    if len(data) > limit:
        raise BadRequest("The file is too large", code="file_too_large")
    return data


@router.get("/stats", response_model=admin_service.AdminStats)
def stats(admin: AdminUser, db: DB):
    """Real counts from the database: vocabulary, assets, verification, recognition support, usage."""
    return admin_service.stats(db)


@router.get("/missing-assets", response_model=VocabPage)
def missing_assets(
    admin: AdminUser,
    db: DB,
    kind: Literal["video", "animation", "image"] | None = Query(default=None, description="Omit for 'no asset at all'"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
):
    return admin_service.missing_assets(db, kind, page, page_size)


@router.post("/vocabulary", response_model=VocabDetail, status_code=status.HTTP_201_CREATED)
def create_sign(body: VocabWrite, admin: AdminUser, db: DB):
    return vocabulary_service.create(db, body)


@router.patch("/vocabulary/{sign_id}", response_model=VocabDetail)
def update_sign(sign_id: int, body: VocabPatch, admin: AdminUser, db: DB):
    return vocabulary_service.update(db, sign_id, body)


@router.delete("/vocabulary/{sign_id}", response_model=MessageOut)
def delete_sign(sign_id: int, admin: AdminUser, db: DB):
    vocabulary_service.delete(db, sign_id)
    return MessageOut(message="Sign deleted")


@router.post("/vocabulary/import", response_model=ImportResult)
async def import_vocabulary(
    admin: AdminUser,
    db: DB,
    file: UploadFile = File(..., description="CSV (header row, aliases separated by '|') or JSON list"),
    dry_run: bool = Form(default=False),
):
    """Bulk create/update signs by label. With dry_run=true nothing is saved. Any row error rejects the whole file."""
    data = await _read_limited(file, get_settings().max_import_kb * 1024)
    rows = vocabulary_service.parse_import(data, file.filename or "")
    first_row = 1 if (file.filename or "").lower().endswith(".json") else 2
    return vocabulary_service.import_rows(db, rows, dry_run=dry_run, first_row=first_row)


@router.post("/vocabulary/{sign_id}/assets", response_model=AssetOut, status_code=status.HTTP_201_CREATED)
async def upload_asset(
    sign_id: int,
    admin: AdminUser,
    db: DB,
    kind: Literal["video", "animation", "image"] = Form(...),
    file: UploadFile = File(...),
    source: str = Form(default="", max_length=200),
    license: str = Form(default="", max_length=80),
):
    """Upload a video (.mp4/.webm), image (.png/.jpg/.webp) or animation (.json, visionsign-anim/1)."""
    if not source.strip() or not license.strip():
        raise BadRequest("Source and licence are required for every asset", code="missing_license")
    sign = vocabulary_service.load_sign(db, sign_id)
    s = get_settings()
    limit = {"video": s.max_video_mb * 1024 * 1024, "image": s.max_image_mb * 1024 * 1024, "animation": s.max_animation_kb * 1024}[kind]
    data = await _read_limited(file, limit)
    return asset_service.add_asset(db, sign, kind, file.filename or "", data, source=source, license=license, user_id=admin.id)


@router.delete("/assets/{asset_id}", response_model=MessageOut)
def delete_asset(asset_id: int, admin: AdminUser, db: DB):
    asset_service.delete_asset(db, asset_id)
    return MessageOut(message="Asset deleted")


@router.get("/users", response_model=admin_service.AdminUserPage)
def users(admin: AdminUser, db: DB, q: str | None = Query(default=None, max_length=100), page: int = Query(default=1, ge=1), page_size: int = Query(default=25, ge=1, le=100)):
    return admin_service.list_users(db, q, page, page_size)


@router.patch("/users/{user_id}", response_model=admin_service.AdminUser)
def update_user(user_id: int, body: UserPatch, admin: AdminUser, db: DB):
    return admin_service.update_user(db, admin, user_id, body.role, body.is_active)


# --- Training data for the live LSTM (recorded in the browser with the same keypoint extraction) ---


@router.get("/dataset", response_model=dataset_service.DatasetSummary)
def dataset_summary(admin: AdminUser, db: DB):
    """Number of recorded keypoint sequences per recognition-supported sign and split."""
    return dataset_service.summary(db)


@router.post("/dataset/sequences", response_model=dataset_service.SavedSequence, status_code=status.HTTP_201_CREATED)
def dataset_save(body: dataset_service.SequenceIn, admin: AdminUser, db: DB):
    """Save one recorded sequence (30 keypoint frames) as <split>/<SIGN>/<signer>_<n>.npy for ml/train_lstm.py."""
    return dataset_service.save_sequence(db, body)


@router.delete("/dataset/last", response_model=dataset_service.SavedSequence)
def dataset_delete_last(admin: AdminUser, db: DB, label: str = Query(min_length=1, max_length=60), split: str = Query(default="train")):
    """Delete the most recently recorded sequence of a sign (to redo a bad take)."""
    return dataset_service.delete_last(db, label, split)
