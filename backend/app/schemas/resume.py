from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ResumeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    original_filename: str
    file_type: str
    size_bytes: int
    uploaded_at: datetime


class ExtractedSkill(BaseModel):
    name: str
    category: str


class ExtractionOut(BaseModel):
    resume_id: int
    emails: list[str]
    phones: list[str]
    sections: dict[str, str]
    detected_skills: list[ExtractedSkill]
    raw_text: str
    warnings: list[str]
