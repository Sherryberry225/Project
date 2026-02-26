from app.models.schemas import Job, SourceName
from app.services.dedup import build_canonical_key, deduplicate_jobs


def _job(company: str, title: str, location: str, url: str) -> Job:
    return Job(
        company=company,
        title=title,
        location=location,
        apply_url=url,
        post_date=None,
        source=SourceName.linkedin,
        source_job_id=None,
        canonical_key=build_canonical_key(company, title, location, url),
        collected_at="2026-02-26T00:00:00Z",
    )


def test_exact_canonical_dedup() -> None:
    a = _job("Acme", "Data Analyst", "Winnipeg, MB", "https://example.com/job/1")
    b = _job("Acme", "Data Analyst", "Winnipeg, MB", "https://example.com/job/1")
    assert len(deduplicate_jobs([a, b])) == 1


def test_similarity_dedup_same_company_location() -> None:
    a = _job("Acme", "Data Analyst II", "Winnipeg, MB", "https://example.com/job/a")
    b = _job("Acme", "Data Analyst 2", "Winnipeg, MB", "https://example.com/job/b")
    result = deduplicate_jobs([a, b], similarity_threshold=0.80, similarity_enabled=True)
    assert len(result) == 1
    assert result[0].alternate_apply_urls == ["https://example.com/job/b"]


def test_similarity_dedup_does_not_merge_different_company() -> None:
    a = _job("Acme", "Data Analyst", "Winnipeg, MB", "https://example.com/job/a")
    b = _job("Other Co", "Data Analyst", "Winnipeg, MB", "https://example.com/job/b")
    result = deduplicate_jobs([a, b], similarity_threshold=0.80, similarity_enabled=True)
    assert len(result) == 2
