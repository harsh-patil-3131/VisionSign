from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class TextToSignRequest(BaseModel):
    text: str = Field(min_length=1, max_length=500)
    save: bool = True
    source: Literal["translator", "communication", "phrase"] = "translator"

    @field_validator("text")
    @classmethod
    def _text(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Enter some text to translate")
        return v


class HistoryOut(BaseModel):
    id: int
    direction: Literal["text_to_sign", "sign_to_text"]
    input_text: str
    output_text: str
    details: dict
    created_at: datetime


class HistoryPage(BaseModel):
    items: list[HistoryOut]
    total: int
    page: int
    page_size: int
    pages: int


class PhraseIn(BaseModel):
    text: str = Field(min_length=1, max_length=200)

    @field_validator("text")
    @classmethod
    def _text(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Phrase cannot be empty")
        return v


class PhraseOut(BaseModel):
    id: int
    text: str
    is_default: bool
