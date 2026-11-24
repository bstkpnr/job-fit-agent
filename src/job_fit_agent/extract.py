from pathlib import Path

from langchain_anthropic import ChatAnthropic

from job_fit_agent.models import JobPosting

INSTRUCTION = (
    "Bu iş ilanından bilgileri çıkar. "
    "Sadece ilanda yazanı kullan, ilanda olmayan bir bilgiyi uydurma."
)

# Kurgusal örnek ilan (repodaki tek ilan). Import anında değil, çağrılınca okunur:
# Docker imajında jobs/ yok, modül düzeyinde okumak API'yi açılışta çökertir.
EXAMPLE_PATH = Path(__file__).resolve().parents[2] / "jobs" / "example.txt"


def load_example() -> str:
    return EXAMPLE_PATH.read_text(encoding="utf-8")


def extract(text: str) -> JobPosting:
    llm = ChatAnthropic(model="claude-sonnet-5-5")
    # cevabı bu şekle zorla
    structured_llm = llm.with_structured_output(JobPosting, method="json_schema")

    return structured_llm.invoke(f"{INSTRUCTION}\n\n{text}")


if __name__ == "__main__":
    print(extract(load_example()))
