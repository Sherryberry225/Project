from pathlib import Path

from app.models.schemas import Job, SourceName
from app.services.dedup import build_canonical_key
from app.services import storage


def _job() -> Job:
    url = "https://example.com/job/1"
    return Job(
        company="Acme",
        title="Data Analyst",
        location="Winnipeg, MB",
        apply_url=url,
        source=SourceName.company_site,
        score=85,
        canonical_key=build_canonical_key("Acme", "Data Analyst", "Winnipeg, MB", url),
        collected_at="2026-02-26T00:00:00Z",
    )


def test_upsert_and_mark_applied(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(storage, "STATUS_PATH", tmp_path / "jobs_status.json")
    job = _job()
    storage.upsert_status_from_job(job)
    rows = storage.load_status_jobs()
    assert len(rows) == 1
    assert rows[0]["status"] == "new"

    applied_date = storage.mark_job_applied(job.canonical_key)
    assert applied_date is not None
    rows_after = storage.load_status_jobs()
    assert rows_after[0]["status"] == "applied"


def test_pushed_keys_roundtrip(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(storage, "TELEGRAM_PUSH_LOG_PATH", tmp_path / "telegram_push_log.json")
    storage.save_pushed_keys({"a", "b"})
    keys = storage.load_pushed_keys()
    assert keys == {"a", "b"}


def test_site_health_failure_and_skip(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(storage, "SITE_HEALTH_PATH", tmp_path / "site_health.json")
    site = "https://example.com/careers"
    storage.record_site_failure(site, threshold=2, skip_runs=3)
    assert storage.is_site_temporarily_skipped(site) is False
    storage.record_site_failure(site, threshold=2, skip_runs=3)
    assert storage.is_site_temporarily_skipped(site) is True
    storage.decrement_skip_counter(site)
    payload = storage.load_site_health()
    assert payload[site]["skip_remaining"] == 2


def test_append_scan_metric(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(storage, "SCAN_METRICS_PATH", tmp_path / "scan_metrics.json")
    storage.append_scan_metric({"timestamp": "2026-02-26T00:00:00Z", "duration_ms": 10})
    storage.append_scan_metric({"timestamp": "2026-02-26T00:01:00Z", "duration_ms": 12})
    import json

    with (tmp_path / "scan_metrics.json").open("r", encoding="utf-8") as f:
        payload = json.load(f)
    assert len(payload["runs"]) == 2


def test_registry_preserves_seen_and_discovered(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(storage, "REGISTRY_PATH", tmp_path / "url_registry.json")
    storage.save_seen_urls({"https://a"})
    storage.save_discovered_company_urls({"https://company.com/careers"})
    seen = storage.load_seen_urls()
    discovered = storage.load_discovered_company_urls()
    assert seen == {"https://a"}
    assert discovered == {"https://company.com/careers"}
