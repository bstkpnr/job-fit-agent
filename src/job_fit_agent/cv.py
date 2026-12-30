"""CV'den aday profili çıkarır.

Model okur, kod kontrol eder ve hesaplar:
- Claude CV'den becerileri ve iş deneyimlerini (tarih aralıklarıyla) çıkarır.
- Her beceri için CV'den kısa bir alıntı ister; alıntısı CV'de bulunamayan beceri atılır.
- Toplam deneyim yılını model değil, kod hesaplar (stajlar hariç, çakışan dönemler bir kez sayılır).

Kullanım:
    uv run python -m job_fit_agent.cv cv.pdf                 # profile.from_cv.json yazar
    uv run python -m job_fit_agent.cv cv.pdf -o profile.json # var olan profilin üzerine yazar
"""

import argparse
import math
import re
from datetime import date
from pathlib import Path

from langchain_anthropic import ChatAnthropic
from pydantic import BaseModel, Field

from job_fit_agent.models import SKILL_NAME_RULES, CandidateProfile

INSTRUCTION = (
    "Bu bir özgeçmiş (CV). Adayın adını, becerilerini ve iş deneyimlerini çıkar. "
    "Sadece CV'de yazanı kullan, CV'de olmayan bir beceriyi veya deneyimi uydurma."
)


class CVSkill(BaseModel):
    skill: str = Field(
        description=(
            "Kısa bir beceri adı (1-3 kelime, örn. 'Python', 'React Native', 'REST APIs'). "
            "Teknolojiler, araçlar, yöntemler ve alan bilgisi dahil." + SKILL_NAME_RULES
        )
    )
    evidence: str = Field(
        description=(
            "Bu becerinin CV'de geçtiği yerden, CV'de yazdığı haliyle kelimesi kelimesine "
            "kısa bir alıntı (en fazla 10 kelime). Yorum ya da özet yazma."
        )
    )


class Job(BaseModel):
    title: str
    company: str
    start: str = Field(description="Başlangıç ayı, YYYY-MM biçiminde. Ay yazmıyorsa YYYY-01.")
    end: str | None = Field(
        description="Bitiş ayı, YYYY-MM biçiminde. Hâlâ devam ediyorsa (örn. 'Present', 'Halen') null."
    )
    is_internship: bool = Field(description="Staj, gönüllülük ya da yarı zamanlı öğrenci işi mi?")


class CVExtraction(BaseModel):
    name: str
    skills: list[CVSkill]
    jobs: list[Job] = Field(description="CV'deki iş deneyimleri, her pozisyon ayrı madde.")


# --- Kod tarafı: kontrol ve hesap -------------------------------------------------


def read_cv(path: str | Path) -> str:
    """PDF'ten (ya da .txt/.md dosyasından) düz metin çıkarır."""
    path = Path(path)
    if path.suffix.lower() == ".pdf":
        from pypdf import PdfReader

        return "\n".join(page.extract_text() or "" for page in PdfReader(path).pages)
    return path.read_text(encoding="utf-8")


def _normalize(text: str) -> str:
    # Türkçe I/İ küçük harfe doğru dönsün, harf ve rakam dışındaki her şey (boşluk,
    # tire, satır sonu) atılsın: PDF metnindeki bölünmeler eşleşmeyi bozmasın.
    text = text.replace("I", "ı").replace("İ", "i").lower()
    return re.sub(r"[\W_]+", "", text)


def evidence_found(evidence: str, cv_text: str) -> bool:
    needle = _normalize(evidence)
    return bool(needle) and needle in _normalize(cv_text)


def _month_index(ym: str) -> int:
    year, month = ym.split("-")[:2]
    return int(year) * 12 + int(month) - 1


def total_years(jobs: list[Job], today: date | None = None) -> float:
    """Staj olmayan işlerin toplam süresi (yıl, yarım yıla aşağı yuvarlanmış).

    Çakışan dönemler (aynı anda iki iş) bir kez sayılır; bitiş ayı da sayıma dahildir.
    Aşağı yuvarlıyoruz: 4 yıl 9 ay "5 yıl" değil "4.5 yıl" yazsın, deneyim şişmesin.
    """
    today = today or date.today()
    now = today.year * 12 + today.month - 1
    months: set[int] = set()
    for job in jobs:
        if job.is_internship:
            continue
        start = _month_index(job.start)
        end = _month_index(job.end) if job.end else now
        months.update(range(start, end + 1))
    return math.floor(len(months) / 12 * 2) / 2


def build_profile(extraction: CVExtraction, cv_text: str, today: date | None = None):
    """Çıkarımı profile çevirir. Kanıtı CV'de bulunmayan becerileri ayrıca döndürür."""
    kept: list[str] = []
    dropped: list[CVSkill] = []
    seen: set[str] = set()
    for item in extraction.skills:
        if not evidence_found(item.evidence, cv_text):
            dropped.append(item)
            continue
        key = item.skill.lower()
        if key not in seen:  # aynı beceri iki kez gelirse bir kez yaz
            seen.add(key)
            kept.append(item.skill)

    profile = CandidateProfile(
        name=extraction.name,
        skills=kept,
        years_experience=total_years(extraction.jobs, today),
    )
    return profile, dropped


def extract_cv(cv_text: str) -> CVExtraction:
    llm = ChatAnthropic(model="claude-sonnet-5-5")
    structured_llm = llm.with_structured_output(CVExtraction, method="json_schema")
    return structured_llm.invoke(f"{INSTRUCTION}\n\n<cv>\n{cv_text}\n</cv>")


def main() -> None:
    parser = argparse.ArgumentParser(description="CV'den profile.json üretir.")
    parser.add_argument("cv", help="CV dosyası (.pdf, .txt ya da .md)")
    parser.add_argument("-o", "--output", default="profile.from_cv.json", help="Çıktı dosyası")
    args = parser.parse_args()

    cv_text = read_cv(args.cv)
    if not cv_text.strip():
        raise SystemExit("CV'den metin çıkarılamadı (taranmış bir PDF olabilir).")

    extraction = extract_cv(cv_text)
    profile, dropped = build_profile(extraction, cv_text)

    Path(args.output).write_text(profile.model_dump_json(indent=2) + "\n", encoding="utf-8")

    print(f"{profile.name}: {profile.years_experience} yıl, {len(profile.skills)} beceri")
    print("Deneyimler:")
    for job in extraction.jobs:
        tag = " (staj, sayılmadı)" if job.is_internship else ""
        print(f"  - {job.title} @ {job.company}: {job.start} → {job.end or 'devam'}{tag}")
    if dropped:
        print(f"CV'de kanıtı bulunamadığı için atılan beceriler ({len(dropped)}):")
        for item in dropped:
            print(f"  - {item.skill}: \"{item.evidence}\"")
    print(f"Yazıldı: {args.output}")


if __name__ == "__main__":
    main()
