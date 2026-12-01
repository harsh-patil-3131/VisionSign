"""Learning content and vocabulary.

units 1-N lessons 1-N signs (Figure 4.1, Table 4.4). VisionSign 2.0 turns `signs` into the full vocabulary:
a sign may belong to a lesson (learning roadmap) and/or a category (dictionary), and has media assets.
"""
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.timeutil import utcnow
from app.db.session import Base


class Unit(Base):
    __tablename__ = "units"

    id: Mapped[int] = mapped_column(primary_key=True)
    order: Mapped[int] = mapped_column(Integer, unique=True)
    title: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(Text, default="")

    lessons: Mapped[list["Lesson"]] = relationship(
        back_populates="unit", order_by="Lesson.order", cascade="all, delete-orphan"
    )


class Lesson(Base):
    __tablename__ = "lessons"
    __table_args__ = (UniqueConstraint("unit_id", "order", name="uq_lesson_unit_order"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    unit_id: Mapped[int] = mapped_column(ForeignKey("units.id", ondelete="CASCADE"), index=True)
    order: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(Text, default="")
    xp_reward: Mapped[int] = mapped_column(Integer, default=10)

    unit: Mapped[Unit] = relationship(back_populates="lessons")
    signs: Mapped[list["Sign"]] = relationship(back_populates="lesson", order_by="Sign.id")


class Category(Base):
    """Dictionary categories (Greetings, Food, Alphabet, ...)."""

    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(60), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(80))
    description: Mapped[str] = mapped_column(Text, default="")
    order: Mapped[int] = mapped_column(Integer, default=0)

    signs: Mapped[list["Sign"]] = relationship(back_populates="category")


class Sign(Base):
    """A vocabulary entry: a word, a multi-word phrase or a fingerspelling letter."""

    __tablename__ = "signs"
    __table_args__ = (Index("ix_signs_category_kind", "category_id", "kind"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    lesson_id: Mapped[int | None] = mapped_column(ForeignKey("lessons.id", ondelete="SET NULL"), index=True, nullable=True)
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"), nullable=True)
    label: Mapped[str] = mapped_column(String(40), unique=True, index=True)  # gloss / recognition label e.g. "THANK YOU"
    gloss: Mapped[str] = mapped_column(String(60))  # display e.g. "Thank you"
    kind: Mapped[str] = mapped_column(String(10), default="word", server_default="word")  # word | phrase | letter
    aliases: Mapped[str] = mapped_column(Text, default="", server_default="")  # comma-separated English words that map to this sign
    meaning: Mapped[str] = mapped_column(Text)
    how_to: Mapped[str] = mapped_column(Text, default="")  # step-by-step instructions, newline separated
    handshape: Mapped[str] = mapped_column(String(120), default="")
    movement: Mapped[str] = mapped_column(String(20), default="dynamic")  # static | dynamic
    tips: Mapped[str] = mapped_column(Text, default="")
    verified: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")  # reviewed by an admin
    recognition_supported: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    source: Mapped[str] = mapped_column(String(200), default="VisionSign project team", server_default="VisionSign project team")
    content_license: Mapped[str] = mapped_column(String(80), default="Project-authored", server_default="Project-authored")
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, default=utcnow, onupdate=utcnow)

    lesson: Mapped[Lesson | None] = relationship(back_populates="signs")
    category: Mapped[Category | None] = relationship(back_populates="signs")
    assets: Mapped[list["SignAsset"]] = relationship(
        back_populates="sign", cascade="all, delete-orphan", order_by="SignAsset.id"
    )


class SignAsset(Base):
    """Media for a sign: video (mp4/webm), animation (VisionSign skeleton JSON) or image (png/jpg/webp/svg)."""

    __tablename__ = "sign_assets"
    __table_args__ = (Index("ix_asset_sign_kind", "sign_id", "kind"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    sign_id: Mapped[int] = mapped_column(ForeignKey("signs.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(10))  # video | animation | image
    filename: Mapped[str] = mapped_column(String(200), unique=True)  # stored file name under MEDIA_DIR
    original_name: Mapped[str] = mapped_column(String(200), default="")
    mime_type: Mapped[str] = mapped_column(String(80))
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    source: Mapped[str] = mapped_column(String(200), default="")
    license: Mapped[str] = mapped_column(String(80), default="")
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    sign: Mapped[Sign] = relationship(back_populates="assets")
