import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.db.session import get_db
from app.services.ats_engine import (
    compute_keyword_match,
    compute_skill_match,
    compute_experience_match,
    compute_education_match,
    compute_overall_match,
    generate_missing_skills,
    generate_suggestions,
    generate_reasons,
    evaluate_job,
    rank_jobs,
)


class TestATSKeywordMatch:
    def test_keyword_match_perfect(self):
        score = compute_keyword_match("Python developer with FastAPI experience", "We need a Python developer with FastAPI experience")
        assert score > 0.5

    def test_keyword_match_empty(self):
        score = compute_keyword_match("", "Python developer")
        assert score == 0.0

    def test_keyword_match_no_job_text(self):
        score = compute_keyword_match("Python developer", "")
        assert score == 0.0


class TestATSSkillMatch:
    def test_skill_match_partial(self):
        score = compute_skill_match(["python", "fastapi"], "We need python, java, and sql")
        assert 0.0 < score < 1.0

    def test_skill_match_empty_resume(self):
        score = compute_skill_match([], "We need python")
        assert score == 0.0

    def test_skill_match_no_job_text(self):
        score = compute_skill_match(["python"], "")
        assert score == 0.0


class TestATSExperienceMatch:
    def test_experience_match_meets(self):
        score = compute_experience_match([{"periods": ["2020 - Present"]}], "Requires 3 years of experience")
        assert score >= 0.8

    def test_experience_match_short(self):
        score = compute_experience_match([{"periods": ["2023 - Present"]}], "Requires 10 years of experience")
        assert score < 0.8

    def test_experience_match_no_requirement(self):
        score = compute_experience_match([{"periods": ["2020 - Present"]}], "")
        assert score == 1.0


class TestATSEducationMatch:
    def test_education_match_meets(self):
        score = compute_education_match([{"institution": "MIT", "fields": ["computer science"], "notes": ["Bachelor of Science"]}], "Requires bachelor degree")
        assert score >= 0.8

    def test_education_match_short(self):
        score = compute_education_match([{"institution": "High School"}], "Requires master degree")
        assert score < 0.8


class TestATSOverallMatch:
    def test_overall_computed(self):
        overall = compute_overall_match(0.8, 0.9, 0.7, 0.6)
        assert 0.0 <= overall <= 1.0

    def test_overall_zero_inputs(self):
        overall = compute_overall_match(0.0, 0.0, 0.0, 0.0)
        assert overall == 0.0


class TestATSHelpers:
    def test_missing_skills(self):
        missing = generate_missing_skills(["python"], "We need python, java, sql, docker")
        assert "java" in missing
        assert "sql" in missing
        assert "docker" in missing
        assert "python" not in missing

    def test_generate_suggestions(self):
        suggestions = generate_suggestions(0.2, 0.3, 0.1, 0.4, ["docker", "kubernetes"], "Software Engineer")
        assert len(suggestions) > 0

    def test_generate_reasons(self):
        reasons = generate_reasons(0.8, 0.9, 0.7, 0.6, 0.85)
        assert len(reasons) > 0

    def test_evaluate_job_pass(self):
        assert evaluate_job(0.8, 0.6) is True

    def test_evaluate_job_fail(self):
        assert evaluate_job(0.5, 0.6) is False

    def test_rank_jobs(self):
        results = [
            {"job_id": 1, "overall": 0.5},
            {"job_id": 2, "overall": 0.9},
            {"job_id": 3, "overall": 0.7},
        ]
        ranked = rank_jobs(results)
        assert ranked[0]["job_id"] == 2
        assert ranked[1]["job_id"] == 3
        assert ranked[2]["job_id"] == 1


@pytest.mark.asyncio
async def test_ats_compare_resume_not_found(db):
    async def override_get_db():
        yield db
    app.dependency_overrides[get_db] = override_get_db
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post("/api/v1/ats/compare", json={
                "resume_id": 999,
                "job_id": 1,
            })
        assert response.status_code == 404
    finally:
        app.dependency_overrides.pop(get_db, None)


@pytest.mark.asyncio
async def test_ats_batch_compare_resume_not_found(db):
    async def override_get_db():
        yield db
    app.dependency_overrides[get_db] = override_get_db
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post("/api/v1/ats/compare/batch", json={
                "resume_id": 999,
                "job_ids": [1],
            })
        assert response.status_code == 404
    finally:
        app.dependency_overrides.pop(get_db, None)
