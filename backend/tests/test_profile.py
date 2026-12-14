FULL_PROFILE = {
    "full_name": "Jane Sample",
    "email": "jane.sample@example.com",
    "phone": "+91 98765 43210",
    "city": "Chennai",
    "state": "Tamil Nadu",
    "country": "India",
    "educations": [{"institution": "Sample Institute", "degree": "B.E.", "specialization": "Computer Science", "graduation_year": 2026}],
    "skills": [{"name": "Python", "category": "language"}, {"name": "python", "category": "language"}, {"name": "SQL", "category": "database"}],
    "experiences": [{"company": "Acme", "title": "Intern", "kind": "internship", "description": "Wrote tests."}],
    "projects": [{"name": "Task Tracker", "description": "REST API", "technologies": "FastAPI, SQLite"}],
}


def test_profile_is_empty_before_onboarding(client):
    response = client.get("/api/profile")
    assert response.status_code == 200
    assert response.json() is None


def test_profile_save_and_persist(client):
    saved = client.put("/api/profile", json=FULL_PROFILE)
    assert saved.status_code == 200
    body = client.get("/api/profile").json()
    assert body["full_name"] == "Jane Sample"
    assert body["educations"][0]["graduation_year"] == 2026
    assert body["experiences"][0]["kind"] == "internship"
    assert body["projects"][0]["name"] == "Task Tracker"


def test_duplicate_skills_are_removed_case_insensitively(client):
    client.put("/api/profile", json=FULL_PROFILE)
    names = [skill["name"] for skill in client.get("/api/profile").json()["skills"]]
    assert names == ["Python", "SQL"]


def test_profile_edit_replaces_lists_and_unconfirms(client):
    client.put("/api/profile", json=FULL_PROFILE)
    client.post("/api/profile/confirm")
    edited = dict(FULL_PROFILE, skills=[{"name": "Go", "category": "language"}])
    body = client.put("/api/profile", json=edited).json()
    assert [skill["name"] for skill in body["skills"]] == ["Go"]
    assert body["confirmed"] is False


def test_confirm_requires_complete_profile(client):
    client.put("/api/profile", json={"full_name": "Jane Sample"})
    response = client.post("/api/profile/confirm")
    assert response.status_code == 422
    assert "A valid email address is required." in response.json()["detail"]


def test_confirm_succeeds_for_complete_profile(client):
    client.put("/api/profile", json=FULL_PROFILE)
    response = client.post("/api/profile/confirm")
    assert response.status_code == 200
    assert response.json()["confirmed"] is True
    assert response.json()["confirmed_at"] is not None


def test_confirm_without_profile_returns_404(client):
    assert client.post("/api/profile/confirm").status_code == 404


def test_invalid_experience_kind_is_rejected(client):
    bad = dict(FULL_PROFILE, experiences=[{"kind": "volunteer"}])
    assert client.put("/api/profile", json=bad).status_code == 422


def test_profile_can_be_deleted(client):
    client.put("/api/profile", json=FULL_PROFILE)
    assert client.delete("/api/profile").status_code == 204
    assert client.get("/api/profile").json() is None
