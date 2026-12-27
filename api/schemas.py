import json
from pydantic import BaseModel, Field


class TranslationUnit(BaseModel):
    source_rows: list[str]
    reconstructed_jp: str
    literal_en: str
    natural_en: str
    intuition_notes: list[str] = Field(default_factory=list, max_length=5)
    ocr_warning: str | None = None
    hiragana: str | None
    romaji: str | None


class TranslationResponse(BaseModel):
    units: list[TranslationUnit]
