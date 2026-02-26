import hashlib
import re
from collections.abc import Iterable
from difflib import SequenceMatcher

from app.models.schemas import Job


SPACE_RE = re.compile(r"\s+")


def normalize_text(value: str | None) -> str:
    if not value:
        return ""
    return SPACE_RE.sub(" ", value.strip().lower())


def build_canonical_key(company: str, title: str, location: str | None, apply_url: str) -> str:
    base = "|".join(
        [
            normalize_text(company),
            normalize_text(title),
            normalize_text(location),
            normalize_text(apply_url),
        ]
    )
    return hashlib.sha256(base.encode("utf-8")).hexdigest()


def _title_similarity(a: str, b: str) -> float:
    return SequenceMatcher(a=normalize_text(a), b=normalize_text(b)).ratio()


def _is_similar_job(a: Job, b: Job, threshold: float) -> bool:
    if normalize_text(a.company) != normalize_text(b.company):
        return False
    if normalize_text(a.location) != normalize_text(b.location):
        return False
    return _title_similarity(a.title, b.title) >= threshold


def _merge_into_primary(primary: Job, incoming: Job) -> None:
    if incoming.apply_url != primary.apply_url and incoming.apply_url not in primary.alternate_apply_urls:
        primary.alternate_apply_urls.append(incoming.apply_url)
    for alt in incoming.alternate_apply_urls:
        if alt != primary.apply_url and alt not in primary.alternate_apply_urls:
            primary.alternate_apply_urls.append(alt)


def deduplicate_jobs(items: Iterable[Job], similarity_threshold: float = 0.93, similarity_enabled: bool = True) -> list[Job]:
    seen: set[str] = set()
    unique: list[Job] = []
    for item in items:
        if item.canonical_key in seen:
            target = next((u for u in unique if u.canonical_key == item.canonical_key), None)
            if target:
                _merge_into_primary(target, item)
            continue

        similar_target = None
        if similarity_enabled:
            similar_target = next((u for u in unique if _is_similar_job(item, u, similarity_threshold)), None)
        if similar_target:
            _merge_into_primary(similar_target, item)
            continue

        seen.add(item.canonical_key)
        unique.append(item)
    return unique
