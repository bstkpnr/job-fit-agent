from datetime import date

from job_fit_agent.cv import CVExtraction, CVSkill, Job, build_profile, evidence_found, total_years

CV_TEXT = """Ayşe Yılmaz
Mobile Developer — Örnek Teknoloji (Ocak 2022 – Halen)
React Native ve TypeScript ile ödeme uygulaması geliştirdim.
Bluetooth Low
Energy cihaz entegrasyonu. İstanbul'da staj.
"""


def test_evidence_found_ignores_case_spaces_and_line_breaks():
    assert evidence_found("react native ve typescript", CV_TEXT)
    assert evidence_found("Bluetooth Low Energy", CV_TEXT)  # PDF satır sonuna bölünmüş
    assert evidence_found("İSTANBUL'DA STAJ", CV_TEXT)  # Türkçe İ/ı


def test_evidence_not_in_cv_is_rejected():
    assert not evidence_found("Kubernetes cluster yönetimi", CV_TEXT)
    assert not evidence_found("", CV_TEXT)


def test_total_years_counts_end_month_and_ongoing_jobs():
    jobs = [Job(title="Dev", company="A", start="2022-01", end=None, is_internship=False)]
    assert total_years(jobs, today=date(2026, 9, 15)) == 4.5  # 57 ay


def test_total_years_skips_internships_and_counts_overlap_once():
    jobs = [
        Job(title="Stajyer", company="A", start="2021-06", end="2021-09", is_internship=True),
        Job(title="Dev", company="B", start="2022-01", end="2023-12", is_internship=False),
        Job(title="Freelance", company="C", start="2023-01", end="2023-06", is_internship=False),
    ]
    assert total_years(jobs, today=date(2026, 1, 1)) == 2.0


def test_build_profile_drops_unsupported_skills_and_duplicates():
    extraction = CVExtraction(
        name="Ayşe Yılmaz",
        skills=[
            CVSkill(skill="React Native", evidence="React Native ve TypeScript"),
            CVSkill(skill="react native", evidence="React Native"),
            CVSkill(skill="Kubernetes", evidence="Kubernetes cluster yönetimi"),
        ],
        jobs=[Job(title="Dev", company="A", start="2022-01", end="2022-12", is_internship=False)],
    )
    profile, dropped = build_profile(extraction, CV_TEXT)
    assert profile.skills == ["React Native"]
    assert [d.skill for d in dropped] == ["Kubernetes"]
    assert profile.years_experience == 1.0
