import os
from pathlib import Path

from job_fit_agent.models import CandidateProfile

# Repo kökü: src/job_fit_agent/profile.py -> iki klasör yukarı
ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PROFILE = ROOT / "profile.json"


def load_profile(path: str | Path | None = None) -> CandidateProfile:
    """Profili JSON dosyasından okur ve şemaya göre doğrular.

    Sıra: verilen yol > JOB_FIT_PROFILE ortam değişkeni > repo kökündeki profile.json
    """
    path = Path(path or os.environ.get("JOB_FIT_PROFILE") or DEFAULT_PROFILE)
    if not path.exists():
        raise FileNotFoundError(
            f"Profil dosyası bulunamadı: {path}. "
            "profile.example.json dosyasını profile.json adıyla kopyalayıp düzenleyin."
        )
    return CandidateProfile.model_validate_json(path.read_text(encoding="utf-8"))


my_profile = load_profile()


if __name__ == "__main__":
    print(f"{my_profile.name}: {my_profile.years_experience} yıl, {len(my_profile.skills)} beceri")
