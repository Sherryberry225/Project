from app.core.config import AIConfig
from app.models.schemas import Job, SourceName
from app.services.dedup import build_canonical_key
from app.services.scoring import keyword_prefilter, score_jobs


def _job(title: str, company: str = "Acme", url: str = "https://example.com/a") -> Job:
    return Job(
        company=company,
        title=title,
        location="Winnipeg, MB",
        apply_url=url,
        source=SourceName.company_site,
        canonical_key=build_canonical_key(company, title, "Winnipeg, MB", url),
        collected_at="2026-02-26T00:00:00Z",
    )


def test_keyword_prefilter_keeps_analyst_roles() -> None:
    jobs = [_job("Data Analyst"), _job("Office Manager", url="https://example.com/b")]
    result = keyword_prefilter(jobs)
    assert len(result) == 1
    assert result[0].title == "Data Analyst"


def test_score_jobs_populates_fields() -> None:
    jobs = [_job("Data Analyst SQL Python")]
    resume_text = "Experienced data analyst with SQL and Python for reporting analytics."
    result = score_jobs(jobs, resume_text)
    assert len(result) == 1
    assert result[0].score is not None
    assert result[0].match_label in {"Strong Match", "Good Match", "Partial Match"}
    assert len(result[0].pros) > 0


def test_score_jobs_respects_display_min() -> None:
    jobs = [_job("Data Analyst")]
    resume_text = "general office background"
    result = score_jobs(jobs, resume_text, display_min=60)
    assert len(result) == 0


def test_score_jobs_anthropic_without_key_falls_back_to_mock() -> None:
    jobs = [_job("Data Analyst SQL")]
    resume_text = "SQL analyst experience"
    cfg = AIConfig(provider="anthropic", api_key=None, fallback_to_mock=True)
    result = score_jobs(jobs, resume_text, display_min=40, ai_cfg=cfg)
    assert len(result) == 1
    assert result[0].score is not None
