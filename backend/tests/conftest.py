import io

import fitz
import pytest
from docx import Document
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.database.base import Base
from app.database.session import get_db
from app.main import app
from app.models import Education, Experience, Profile, Project, Resume, Skill
from app.services.worker import worker

SAMPLE_LINES = [
    "Jane Sample",
    "jane.sample@example.com  +91 98765 43210",
    "SUMMARY",
    "Backend developer who enjoys building APIs.",
    "EDUCATION",
    "B.E. Computer Science, Sample Institute, 2026",
    "SKILLS",
    "Python, SQL, FastAPI, Git, Docker",
    "PROJECTS",
    "Task Tracker: REST API built with FastAPI and SQLite.",
    "CERTIFICATIONS",
    "Sample Python Certificate",
]


@pytest.fixture()
def client(tmp_path, monkeypatch):
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    TestSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_get_db():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    monkeypatch.setattr(settings, "storage_dir", tmp_path)
    monkeypatch.setattr(worker, "_session_factory", TestSession)
    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    worker.stop()
    app.dependency_overrides.clear()


@pytest.fixture()
def sample_pdf() -> bytes:
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), "\n".join(SAMPLE_LINES), fontsize=11)
    data = document.tobytes()
    document.close()
    return data


@pytest.fixture()
def sample_docx() -> bytes:
    document = Document()
    for line in SAMPLE_LINES:
        document.add_paragraph(line)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()
