from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

AssetKind = Literal["video", "animation", "image"]


def clean_aliases(v: list[str]) -> list[str]:
    """Lower-case, collapse spaces, drop empties/duplicates; aliases are the English words mapped to a sign."""
    out: list[str] = []
    for a in v:
        a = " ".join(str(a).strip().lower().split())
        if a and len(a) <= 60 and a not in out:
            out.append(a)
    return out


SignKind = Literal["word", "phrase", "letter"]


class AssetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: AssetKind
    url: str
    mime_type: str
    size_bytes: int
    source: str
    license: str
    created_at: datetime


class CategoryOut(BaseModel):
    id: int
    slug: str
    name: str
    description: str
    sign_count: int


class VocabItem(BaseModel):
    """Compact entry for lists, search results and translations."""

    id: int
    label: str
    gloss: str
    kind: SignKind
    meaning: str
    category_slug: str | None
    category_name: str | None
    verified: bool
    recognition_supported: bool
    has_instructions: bool
    has_video: bool
    has_animation: bool
    has_image: bool
    is_favorite: bool = False
    lesson_id: int | None = None


class VocabDetail(VocabItem):
    aliases: list[str]
    how_to: str
    handshape: str
    movement: str
    tips: str
    source: str
    content_license: str
    assets: list[AssetOut]
    updated_at: datetime | None


class VocabPage(BaseModel):
    items: list[VocabItem]
    total: int
    page: int
    page_size: int
    pages: int


class VocabWrite(BaseModel):
    """Admin create / update of a vocabulary entry."""

    label: str = Field(min_length=1, max_length=40)
    gloss: str = Field(min_length=1, max_length=60)
    kind: SignKind = "word"
    category_slug: str | None = Field(default=None, max_length=60)
    aliases: list[str] = Field(default_factory=list, max_length=30)
    meaning: str = Field(min_length=1, max_length=2000)
    how_to: str = Field(default="", max_length=4000)
    handshape: str = Field(default="", max_length=120)
    movement: Literal["static", "dynamic"] = "dynamic"
    tips: str = Field(default="", max_length=2000)
    verified: bool = False
    source: str = Field(default="VisionSign project team", max_length=200)
    content_license: str = Field(default="Project-authored", max_length=80)

    @field_validator("label")
    @classmethod
    def _label(cls, v: str) -> str:
        v = " ".join(v.strip().upper().split())
        if not v:
            raise ValueError("Label is required")
        return v

    @field_validator("aliases")
    @classmethod
    def _aliases(cls, v: list[str]) -> list[str]:
        return clean_aliases(v)


class VocabPatch(BaseModel):
    gloss: str | None = Field(default=None, min_length=1, max_length=60)
    kind: SignKind | None = None
    category_slug: str | None = Field(default=None, max_length=60)
    aliases: list[str] | None = Field(default=None, max_length=30)
    meaning: str | None = Field(default=None, min_length=1, max_length=2000)
    how_to: str | None = Field(default=None, max_length=4000)
    handshape: str | None = Field(default=None, max_length=120)
    movement: Literal["static", "dynamic"] | None = None
    tips: str | None = Field(default=None, max_length=2000)
    verified: bool | None = None
    source: str | None = Field(default=None, max_length=200)
    content_license: str | None = Field(default=None, max_length=80)

    @field_validator("aliases")
    @classmethod
    def _aliases(cls, v: list[str] | None) -> list[str] | None:
        return None if v is None else clean_aliases(v)


class ImportRowError(BaseModel):
    row: int
    label: str | None
    message: str


class ImportResult(BaseModel):
    dry_run: bool
    created: int
    updated: int
    skipped: int
    errors: list[ImportRowError]


class FingerspellLetter(BaseModel):
    char: str
    sign: VocabItem | None
    handshape: str
    how_to: str
