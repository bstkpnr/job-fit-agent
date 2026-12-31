"""/analyze uç noktasının testleri.

Model çağrısı yapan graf (run) sahte bir fonksiyonla değiştirilir: testler para
harcamaz, internete çıkmaz ve hangi profilin grafa gittiğini görebiliriz.
"""

import pytest
from fastapi.testclient import TestClient

from job_fit_agent import api
from job_fit_agent.models import JobPosting, SkillComparison, SkillMatch

JOB_TEXT = "Python ve FastAPI bilen, LLM uygulamaları geliştirecek bir mühendis arıyoruz. " * 4
KEY = "test-anahtari"
HEADERS = {"X-API-Key": KEY}

PROFILE = {"name": "Ayşe Yılmaz", "years_experience": 2, "skills": ["Python", "SQL"]}


@pytest.fixture
def calls(monkeypatch):
    """run() yerine geçen sahte graf; hangi profille çağrıldığını kaydeder."""
    monkeypatch.setenv("API_KEY", KEY)
    seen = []

    def fake_run(job_text, profile):
        seen.append(profile)
        job = JobPosting(
            title="AI Engineer",
            company="Örnek A.Ş.",
            required_skills=["Python", "FastAPI"],
            nice_to_have=[],
            min_years_experience=3,
        )
        comparison = SkillComparison(
            matches=[
                SkillMatch(job_skill="Python", status="var", matched_with="Python", reason="aynı"),
                SkillMatch(job_skill="FastAPI", status="yok", matched_with=None, reason="profilde yok"),
            ]
        )
        return {"job": job, "comparison": comparison, "plan": None}

    monkeypatch.setattr(api, "run", fake_run)
    return seen


client = TestClient(api.app)


def test_uses_profile_from_request(calls):
    r = client.post("/analyze", json={"job_text": JOB_TEXT, "profile": PROFILE}, headers=HEADERS)
    assert r.status_code == 200
    assert calls[0].name == "Ayşe Yılmaz"
    body = r.json()
    assert body["score"]["score"] == 50  # 1 var, 1 yok → %50
    assert body["score"]["experience_ok"] is False  # 2 yıl < 3 yıl: isteğin profili kullanıldı


def test_falls_back_to_server_profile(calls):
    r = client.post("/analyze", json={"job_text": JOB_TEXT}, headers=HEADERS)
    assert r.status_code == 200
    assert calls[0] is api.my_profile


def test_rejects_missing_api_key(calls):
    r = client.post("/analyze", json={"job_text": JOB_TEXT, "profile": PROFILE})
    assert r.status_code == 401
    assert calls == []  # anahtarsız istek grafa (ve faturaya) ulaşmadı


@pytest.mark.parametrize(
    "bad_profile",
    [
        {**PROFILE, "skills": []},  # boş beceri listesi
        {**PROFILE, "skills": ["Python"] * 151},  # çok fazla beceri
        {**PROFILE, "skills": ["x" * 61]},  # çok uzun beceri adı
        {**PROFILE, "years_experience": -1},  # negatif deneyim
        {**PROFILE, "name": ""},  # boş ad
    ],
)
def test_rejects_invalid_profile(calls, bad_profile):
    r = client.post("/analyze", json={"job_text": JOB_TEXT, "profile": bad_profile}, headers=HEADERS)
    assert r.status_code == 422
    assert calls == []


def test_health_needs_no_key():
    assert client.get("/health").json() == {"status": "ok"}
