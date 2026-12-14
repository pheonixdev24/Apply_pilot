import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.session import get_db
from app.models.resume import Resume
from app.schemas.resume import ExtractionOut, ResumeOut
from app.services.file_validation import UploadRejected, validate_upload
from app.services.section_parser import parse_resume
from app.services.text_extraction import ExtractionFailed, extract_text

router = APIRouter(prefix="/resumes", tags=["resumes"])


def resume_path(resume: Resume) -> Path:
    return settings.resumes_dir / resume.stored_filename


@router.post("", response_model=ResumeOut, status_code=201)
async def upload_resume(file: UploadFile = File(...), db: Session = Depends(get_db)):
    content = await file.read(settings.max_upload_bytes + 1)
    try:
        file_type = validate_upload(file.filename or "", content, settings.max_upload_bytes)
        text = extract_text(file_type, content)
    except UploadRejected as error:
        raise HTTPException(status_code=error.status_code, detail=error.message)
    except ExtractionFailed as error:
        raise HTTPException(status_code=422, detail=str(error))

    settings.resumes_dir.mkdir(parents=True, exist_ok=True)
    stored_filename = f"{uuid.uuid4().hex}.{file_type}"
    (settings.resumes_dir / stored_filename).write_bytes(content)

    resume = Resume(
        original_filename=Path(file.filename or "resume").name[:255],
        stored_filename=stored_filename,
        file_type=file_type,
        size_bytes=len(content),
        extracted_text=text,
    )
    db.add(resume)
    db.commit()
    db.refresh(resume)
    return resume


@router.get("", response_model=list[ResumeOut])
def list_resumes(db: Session = Depends(get_db)):
    return db.scalars(select(Resume).order_by(Resume.id.desc())).all()


@router.get("/{resume_id}/extraction", response_model=ExtractionOut)
def read_extraction(resume_id: int, db: Session = Depends(get_db)):
    resume = db.get(Resume, resume_id)
    if resume is None:
        raise HTTPException(status_code=404, detail="Resume not found.")
    return ExtractionOut(resume_id=resume.id, **parse_resume(resume.extracted_text))


@router.delete("/{resume_id}", status_code=204)
def delete_resume(resume_id: int, db: Session = Depends(get_db)):
    resume = db.get(Resume, resume_id)
    if resume is None:
        raise HTTPException(status_code=404, detail="Resume not found.")
    resume_path(resume).unlink(missing_ok=True)
    db.delete(resume)
    db.commit()
    return Response(status_code=204)
