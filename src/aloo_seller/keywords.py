import unicodedata
from dataclasses import dataclass


def normalize_phrase(text: str) -> str:
    folded = unicodedata.normalize("NFKC", text).casefold()
    return " ".join("".join(char if char.isalnum() else " " for char in folded).split())


@dataclass(frozen=True)
class CoverageReport:
    hits: dict[str, list[str]]
    missing: list[str]
    repeated: list[str]


def analyze_coverage(title: str, bullets: list[str], description: str, backend_terms: str,
                     keywords: list[str]) -> CoverageReport:
    sections = [("title", title)] + [(f"bullet {index}", text) for index, text in enumerate(bullets, start=1)]
    sections += [("description", description), ("backend", backend_terms)]
    normalized_sections = [(label, f" {normalize_phrase(text)} ") for label, text in sections]
    hits: dict[str, list[str]] = {}
    for raw in keywords:
        keyword = normalize_phrase(raw)
        if not keyword or keyword in hits:
            continue
        hits[keyword] = [label for label, text in normalized_sections if f" {keyword} " in text]
    return CoverageReport(hits=hits, missing=[term for term, places in hits.items() if not places],
                          repeated=[term for term, places in hits.items() if len(places) > 1])
