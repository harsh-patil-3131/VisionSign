"""Sign media assets: validated uploads stored under MEDIA_DIR and served at /media/<filename>.

Accepted formats (checked by extension AND file signature, never trusting the client's content type):
  video     .mp4 / .webm                 up to MAX_VIDEO_MB
  image     .png / .jpg / .jpeg / .webp  up to MAX_IMAGE_MB   (SVG is rejected: it can carry scripts)
  animation .json (visionsign-anim/1)    up to MAX_ANIMATION_KB
"""
import json
import os
import uuid

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import BadRequest, NotFound
from app.models import Sign, SignAsset
from app.schemas.vocabulary import AssetOut
from app.services.vocabulary_service import asset_out
from app.vision.animation import AnimationError, validate_animation

FORMATS = {
    "video": {".mp4": "video/mp4", ".webm": "video/webm"},
    "image": {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"},
    "animation": {".json": "application/json"},
}


def media_dir() -> str:
    d = get_settings().media_dir
    os.makedirs(d, exist_ok=True)
    return d


def _signature_ok(ext: str, data: bytes) -> bool:
    if ext == ".png":
        return data.startswith(b"\x89PNG\r\n\x1a\n")
    if ext in (".jpg", ".jpeg"):
        return data.startswith(b"\xff\xd8\xff")
    if ext == ".webp":
        return data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    if ext == ".mp4":
        return data[4:8] == b"ftyp"
    if ext == ".webm":
        return data.startswith(b"\x1a\x45\xdf\xa3")
    return True  # json is validated by parsing


def _limit_bytes(kind: str) -> int:
    s = get_settings()
    return {"video": s.max_video_mb * 1024 * 1024, "image": s.max_image_mb * 1024 * 1024, "animation": s.max_animation_kb * 1024}[kind]


def validate_upload(kind: str, filename: str, data: bytes) -> tuple[str, str, bytes]:
    """Return (extension, mime type, bytes to store). Raises BadRequest on invalid input."""
    if kind not in FORMATS:
        raise BadRequest("kind must be video, image or animation", code="invalid_kind")
    ext = os.path.splitext(filename or "")[1].lower()
    if ext not in FORMATS[kind]:
        raise BadRequest(f"Allowed {kind} formats: {', '.join(FORMATS[kind])}", code="invalid_format")
    if not data:
        raise BadRequest("The file is empty", code="empty_file")
    if len(data) > _limit_bytes(kind):
        raise BadRequest(f"The file is too large for a {kind}", code="file_too_large")
    if not _signature_ok(ext, data):
        raise BadRequest("The file content does not match its extension", code="invalid_content")
    if kind == "animation":
        try:
            parsed = validate_animation(json.loads(data.decode("utf-8")))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise BadRequest("Animation must be a UTF-8 JSON file", code="invalid_animation") from exc
        except AnimationError as exc:
            raise BadRequest(f"Invalid animation: {exc}", code="invalid_animation") from exc
        data = json.dumps(parsed, separators=(",", ":")).encode("utf-8")  # normalised, compact
    return ext, FORMATS[kind][ext], data


def add_asset(
    db: Session, sign: Sign, kind: str, filename: str, data: bytes, *, source: str, license: str, user_id: int | None
) -> AssetOut:
    ext, mime, data = validate_upload(kind, filename, data)
    stored = f"sign{sign.id}-{kind}-{uuid.uuid4().hex[:12]}{ext}"
    path = os.path.join(media_dir(), stored)
    with open(path, "wb") as f:
        f.write(data)
    asset = SignAsset(
        sign_id=sign.id,
        kind=kind,
        filename=stored,
        original_name=os.path.basename(filename)[:200],
        mime_type=mime,
        size_bytes=len(data),
        source=source.strip()[:200],
        license=license.strip()[:80],
        created_by=user_id,
    )
    db.add(asset)
    try:
        db.commit()
    except Exception:
        remove_file(stored)
        raise
    return asset_out(asset)


def remove_file(filename: str) -> None:
    path = os.path.join(media_dir(), os.path.basename(filename))
    try:
        os.remove(path)
    except FileNotFoundError:
        pass


def delete_asset(db: Session, asset_id: int) -> None:
    asset = db.get(SignAsset, asset_id)
    if asset is None:
        raise NotFound("Asset not found")
    filename = asset.filename
    db.delete(asset)
    db.commit()
    remove_file(filename)
