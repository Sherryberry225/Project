from app.core.config import AppConfig, DedupConfig, RateLimit, ScoreThresholds, SourceConfig
from app.models.schemas import Job, ScanRequest, SourceName
from app.services import pipeline
from app.services.dedup import build_canonical_key


def _job(source: SourceName, url: str, title: str = "Data Analyst", company: str = "Acme") -> Job:
    return Job(
        company=company,
        title=title,
        location="Winnipeg, MB",
        apply_url=url,
        post_date=None,
        source=source,
        source_job_id=None,
        canonical_key=build_canonical_key(company, title, "Winnipeg, MB", url),
        collected_at="2026-02-26T00:00:00Z",
    )


def _config() -> AppConfig:
    return AppConfig(
        sources={
            "company_site": SourceConfig(enabled=True, min_delay=0, max_delay=0, timeout=1, retries=0, max_results=10),
            "indeed": SourceConfig(enabled=True, min_delay=0, max_delay=0, timeout=1, retries=0, max_results=10),
            "linkedin": SourceConfig(enabled=True, min_delay=0, max_delay=0, timeout=1, retries=0, max_results=10),
        },
        score_thresholds=ScoreThresholds(push_min=80, display_min=40),
        time_window_days=3,
        search_queries={},
        companies=[],
        rate_limit=RateLimit(min_delay=0, max_delay=0),
        dedup=DedupConfig(enabled=True, similarity_threshold=0.80),
    )


def test_pipeline_company_only_mode(monkeypatch) -> None:
    called = {"company": 0, "indeed": 0, "linkedin": 0}

    class CompanyFake:
        def fetch_jobs(self, keywords, city, days, source_cfg=None):
            called["company"] += 1
            return [_job(SourceName.company_site, "https://a.com/1")]

    class IndeedFake:
        def fetch_jobs(self, keywords, city, days, source_cfg=None):
            called["indeed"] += 1
            return [_job(SourceName.indeed, "https://b.com/1")]

    class LinkedInFake:
        def fetch_jobs(self, keywords, city, days, source_cfg=None):
            called["linkedin"] += 1
            return [_job(SourceName.linkedin, "https://c.com/1")]

    monkeypatch.setattr(pipeline, "load_config", lambda: _config())
    monkeypatch.setattr(pipeline, "CompanySiteScraper", CompanyFake)
    monkeypatch.setattr(pipeline, "IndeedScraper", IndeedFake)
    monkeypatch.setattr(pipeline, "LinkedInScraper", LinkedInFake)
    monkeypatch.setattr(pipeline, "load_seen_urls", lambda: set())
    monkeypatch.setattr(pipeline, "save_seen_urls", lambda urls: None)
    monkeypatch.setattr(pipeline, "save_latest_jobs", lambda jobs: None)

    result = pipeline.run_scan(ScanRequest(mode="company_only"))
    assert result.total_raw == 1
    assert result.total_unique == 1
    assert called == {"company": 1, "indeed": 0, "linkedin": 0}


def test_pipeline_merges_cross_source_duplicates(monkeypatch) -> None:
    class CompanyFake:
        def fetch_jobs(self, keywords, city, days, source_cfg=None):
            return [_job(SourceName.company_site, "https://company.example/jobs/da-1", title="Data Analyst II")]

    class IndeedFake:
        def fetch_jobs(self, keywords, city, days, source_cfg=None):
            return [_job(SourceName.indeed, "https://ca.indeed.com/viewjob", title="Data Analyst 2")]

    class LinkedInFake:
        def fetch_jobs(self, keywords, city, days, source_cfg=None):
            return []

    monkeypatch.setattr(pipeline, "load_config", lambda: _config())
    monkeypatch.setattr(pipeline, "CompanySiteScraper", CompanyFake)
    monkeypatch.setattr(pipeline, "IndeedScraper", IndeedFake)
    monkeypatch.setattr(pipeline, "LinkedInScraper", LinkedInFake)
    monkeypatch.setattr(pipeline, "load_seen_urls", lambda: set())
    monkeypatch.setattr(pipeline, "save_seen_urls", lambda urls: None)
    monkeypatch.setattr(pipeline, "save_latest_jobs", lambda jobs: None)

    result = pipeline.run_scan(ScanRequest(mode="all_sources"))
    assert result.total_raw == 2
    assert result.total_unique == 1
    assert len(result.jobs[0].alternate_apply_urls) == 1
