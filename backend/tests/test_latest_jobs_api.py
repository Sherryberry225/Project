from app.api import routes
from app.models.schemas import Job, SourceName
from app.services.dedup import build_canonical_key


def _job(source: SourceName, score: int, title: str, url: str) -> Job:
    return Job(
        company="Acme",
        title=title,
        location="Winnipeg, MB",
        apply_url=url,
        source=source,
        score=score,
        canonical_key=build_canonical_key("Acme", title, "Winnipeg, MB", url),
        collected_at="2026-02-26T00:00:00Z",
    )


def test_get_latest_jobs_filters(monkeypatch) -> None:
    jobs = [
        _job(SourceName.company_site, 85, "Data Analyst", "https://a"),
        _job(SourceName.linkedin, 50, "BI Analyst", "https://b"),
        _job(SourceName.indeed, 30, "Analyst", "https://c"),
    ]
    monkeypatch.setattr(routes, "load_latest_jobs", lambda: jobs)
    res = routes.get_latest_jobs(source="linkedin", min_score=40, sort_by="score")
    assert res.total_unique == 1
    assert res.jobs[0].source == SourceName.linkedin
