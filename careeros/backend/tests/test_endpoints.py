import pytest
from unittest.mock import patch, MagicMock
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.db.session import get_db

@pytest.mark.asyncio
async def test_health_check():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

@pytest.mark.asyncio
async def test_auth_register(db):
    with patch("app.api.endpoints.get_password_hash", return_value="hashed_pw"):
        async def override_get_db():
            yield db
        app.dependency_overrides[get_db] = override_get_db
        try:
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
                response = await ac.post("/api/v1/auth/register", json={
                    "email": "candidate@careeros.com",
                    "full_name": "John Doe",
                    "password": "securepass123"
                })
            assert response.status_code == 201
            assert response.json()["email"] == "candidate@careeros.com"
        finally:
            app.dependency_overrides.pop(get_db, None)

@pytest.mark.asyncio
async def test_get_jobs(db):
    async def override_get_db():
        yield db
    app.dependency_overrides[get_db] = override_get_db
    try:
        from app.db.models import Job, Company
        company = Company(name="Google", website="https://google.com")
        db.add(company)
        await db.commit()
        await db.refresh(company)
        job = Job(title="Software Engineer", company_id=company.id, location="Remote")
        db.add(job)
        await db.commit()
        
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.get("/api/v1/jobs")
        assert response.status_code == 200
        assert isinstance(response.json(), list)
    finally:
        app.dependency_overrides.pop(get_db, None)

@pytest.mark.asyncio
async def test_list_resumes_empty(db):
    async def override_get_db():
        yield db
    app.dependency_overrides[get_db] = override_get_db
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.get("/api/v1/resumes")
        assert response.status_code == 200
        assert isinstance(response.json(), list)
    finally:
        app.dependency_overrides.pop(get_db, None)

@pytest.mark.asyncio
async def test_create_resume(db):
    async def override_get_db():
        yield db
    app.dependency_overrides[get_db] = override_get_db
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post("/api/v1/resumes", json={
                "title": "Test Resume",
                "file_type": "pdf",
                "content": "Sample content",
                "is_default": False,
                "user_id": 1
            })
        assert response.status_code == 201
        assert response.json()["title"] == "Test Resume"
    finally:
        app.dependency_overrides.pop(get_db, None)

@pytest.mark.asyncio
async def test_get_resume_not_found(db):
    async def override_get_db():
        yield db
    app.dependency_overrides[get_db] = override_get_db
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.get("/api/v1/resumes/999")
        assert response.status_code == 404
    finally:
        app.dependency_overrides.pop(get_db, None)

@pytest.mark.asyncio
async def test_update_resume_not_found(db):
    async def override_get_db():
        yield db
    app.dependency_overrides[get_db] = override_get_db
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.patch("/api/v1/resumes/999", json={"title": "Updated"})
        assert response.status_code == 404
    finally:
        app.dependency_overrides.pop(get_db, None)

@pytest.mark.asyncio
async def test_delete_resume_not_found(db):
    async def override_get_db():
        yield db
    app.dependency_overrides[get_db] = override_get_db
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.delete("/api/v1/resumes/999")
        assert response.status_code == 404
    finally:
        app.dependency_overrides.pop(get_db, None)

@pytest.mark.asyncio
async def test_list_resume_versions_empty(db):
    async def override_get_db():
        yield db
    app.dependency_overrides[get_db] = override_get_db
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.get("/api/v1/resumes/999/versions")
        assert response.status_code == 200
        assert response.json() == []
    finally:
        app.dependency_overrides.pop(get_db, None)

@pytest.mark.asyncio
async def test_generate_resume_version(db):
    async def override_get_db():
        yield db
    app.dependency_overrides[get_db] = override_get_db
    try:
        from app.db.models import Resume
        
        resume = Resume(title="Test", file_type="pdf", content="content", user_id=1)
        db.add(resume)
        await db.commit()
        await db.refresh(resume)
        
        with patch("app.api.endpoints.generate_resume_version") as mock_gen:
            mock_gen.return_value = {
                "id": 1,
                "resume_id": resume.id,
                "version_num": 1,
                "content": "content",
                "tex_path": "generated_resumes/test.tex",
                "pdf_path": "generated_resumes/test.pdf",
                "created_at": "2024-01-01T00:00:00"
            }
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
                response = await ac.post("/api/v1/resumes/generate", json={
                    "resume_id": resume.id
                })
            assert response.status_code == 201
            assert response.json()["version_num"] == 1
    finally:
        app.dependency_overrides.pop(get_db, None)

@pytest.mark.asyncio
async def test_generate_resume_version_not_found(db):
    async def override_get_db():
        yield db
    app.dependency_overrides[get_db] = override_get_db
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post("/api/v1/resumes/generate", json={
                "resume_id": 999
            })
        assert response.status_code == 404
    finally:
        app.dependency_overrides.pop(get_db, None)

@pytest.mark.asyncio
async def test_download_resume_pdf(db):
    async def override_get_db():
        yield db
    app.dependency_overrides[get_db] = override_get_db
    try:
        from app.db.models import ResumeVersion
        from fastapi.responses import FileResponse
        
        version = ResumeVersion(resume_id=1, version_num=1, content="test", pdf_path="generated_resumes/test.pdf")
        db.add(version)
        await db.commit()
        await db.refresh(version)
        
        with patch("fastapi.responses.FileResponse") as mock_fr:
            mock_fr.return_value = MagicMock()
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
                response = await ac.get(f"/api/v1/resumes/versions/{version.id}/download/pdf")
            assert response.status_code == 200
    finally:
        app.dependency_overrides.pop(get_db, None)

@pytest.mark.asyncio
async def test_download_resume_tex(db):
    async def override_get_db():
        yield db
    app.dependency_overrides[get_db] = override_get_db
    try:
        from app.db.models import ResumeVersion
        from fastapi.responses import FileResponse
        
        version = ResumeVersion(resume_id=1, version_num=1, content="test", tex_path="generated_resumes/test.tex")
        db.add(version)
        await db.commit()
        await db.refresh(version)
        
        with patch("fastapi.responses.FileResponse") as mock_fr:
            mock_fr.return_value = MagicMock()
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
                response = await ac.get(f"/api/v1/resumes/versions/{version.id}/download/tex")
            assert response.status_code == 200
    finally:
        app.dependency_overrides.pop(get_db, None)

@pytest.mark.asyncio
async def test_preview_resume_not_found(db):
    async def override_get_db():
        yield db
    app.dependency_overrides[get_db] = override_get_db
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.get("/api/v1/resumes/versions/999/preview")
        assert response.status_code == 404
    finally:
        app.dependency_overrides.pop(get_db, None)

# --- COVER LETTER TESTS ---
@pytest.mark.asyncio
async def test_list_cover_letters_empty(db):
    async def override_get_db():
        yield db
    app.dependency_overrides[get_db] = override_get_db
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.get("/api/v1/cover-letters")
        assert response.status_code == 200
        assert response.json() == []
    finally:
        app.dependency_overrides.pop(get_db, None)

@pytest.mark.asyncio
async def test_generate_cover_letter_not_found_resume(db):
    async def override_get_db():
        yield db
    app.dependency_overrides[get_db] = override_get_db
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post("/api/v1/cover-letters/generate", json={
                "resume_id": 999,
                "job_id": 999
            })
        assert response.status_code == 404
    finally:
        app.dependency_overrides.pop(get_db, None)

@pytest.mark.asyncio
async def test_preview_cover_letter_not_found(db):
    async def override_get_db():
        yield db
    app.dependency_overrides[get_db] = override_get_db
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.get("/api/v1/cover-letters/999/preview")
        assert response.status_code == 404
    finally:
        app.dependency_overrides.pop(get_db, None)