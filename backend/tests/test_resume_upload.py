from app.core.config import settings


def upload(client, name, content, content_type):
    return client.post("/api/resumes", files={"file": (name, content, content_type)})


def test_pdf_upload_and_extraction(client, sample_pdf):
    response = upload(client, "resume.pdf", sample_pdf, "application/pdf")
    assert response.status_code == 201
    resume_id = response.json()["id"]
    extraction = client.get(f"/api/resumes/{resume_id}/extraction").json()
    assert "jane.sample@example.com" in extraction["emails"]
    assert set(extraction["sections"]) >= {"education", "skills", "projects"}
    names = [skill["name"] for skill in extraction["detected_skills"]]
    assert "Python" in names and "FastAPI" in names


def test_docx_upload_and_extraction(client, sample_docx):
    response = upload(
        client,
        "resume.docx",
        sample_docx,
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    assert response.status_code == 201
    extraction = client.get(f"/api/resumes/{response.json()['id']}/extraction").json()
    assert "Sample Institute" in extraction["sections"]["education"]
    assert extraction["phones"]


def test_stored_file_uses_random_name(client, sample_pdf):
    body = upload(client, "../../evil name.pdf", sample_pdf, "application/pdf").json()
    stored = list(settings.resumes_dir.iterdir())
    assert len(stored) == 1
    assert stored[0].name != body["original_filename"]
    assert body["original_filename"] == "evil name.pdf"


def test_wrong_extension_is_rejected(client):
    response = upload(client, "resume.exe", b"MZ....", "application/octet-stream")
    assert response.status_code == 415


def test_fake_pdf_is_rejected(client):
    response = upload(client, "resume.pdf", b"this is not a pdf", "application/pdf")
    assert response.status_code == 415


def test_empty_file_is_rejected(client):
    assert upload(client, "resume.pdf", b"", "application/pdf").status_code == 400


def test_oversized_file_is_rejected(client, monkeypatch):
    monkeypatch.setattr(settings, "max_upload_mb", 0)
    response = upload(client, "resume.pdf", b"%PDF-1.4 " + b"x" * 100, "application/pdf")
    assert response.status_code == 413


def test_corrupt_pdf_returns_readable_error(client):
    response = upload(client, "resume.pdf", b"%PDF-1.4 broken", "application/pdf")
    assert response.status_code in (415, 422)
    assert response.json()["detail"]


def test_delete_resume_removes_file_and_row(client, sample_pdf):
    resume_id = upload(client, "resume.pdf", sample_pdf, "application/pdf").json()["id"]
    assert client.delete(f"/api/resumes/{resume_id}").status_code == 204
    assert client.get("/api/resumes").json() == []
    assert list(settings.resumes_dir.iterdir()) == []


def test_missing_resume_extraction_returns_404(client):
    assert client.get("/api/resumes/999/extraction").status_code == 404
