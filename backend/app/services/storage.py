import json
from pathlib import Path
from datetime import UTC, datetime

from app.core.paths import data_dir
from app.models.schemas import Job


REGISTRY_PATH = data_dir() / "url_registry.json"
LATEST_RESULTS_PATH = data_dir() / "jobs_latest.json"
STATUS_PATH = data_dir() / "jobs_status.json"
TELEGRAM_PUSH_LOG_PATH = data_dir() / "telegram_push_log.json"
SITE_HEALTH_PATH = data_dir() / "site_health.json"
SCAN_METRICS_PATH = data_dir() / "scan_metrics.json"


def _load_registry_payload() -> dict:
    if not REGISTRY_PATH.exists():
        return {}
    with REGISTRY_PATH.open("r", encoding="utf-8") as f:
        return json.load(f) or {}


def _save_registry_payload(payload: dict) -> None:
    REGISTRY_PATH.parent.mkdir(parents=True, exist_ok=True)
    with REGISTRY_PATH.open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=True, indent=2)


def load_seen_urls() -> set[str]:
    payload = _load_registry_payload()
    return set(payload.get("seen_urls", []))


def save_seen_urls(urls: set[str]) -> None:
    payload = _load_registry_payload()
    payload["seen_urls"] = sorted(urls)
    _save_registry_payload(payload)


def load_discovered_company_urls() -> set[str]:
    payload = _load_registry_payload()
    return set(payload.get("discovered_company_urls", []))


def save_discovered_company_urls(urls: set[str]) -> None:
    payload = _load_registry_payload()
    payload["discovered_company_urls"] = sorted(urls)
    _save_registry_payload(payload)


def save_last_discovery_run(urls: list[str], timestamp: str) -> None:
    payload = _load_registry_payload()
    payload["last_discovery_run"] = {
        "timestamp": timestamp,
        "new_urls": urls,
    }
    _save_registry_payload(payload)


def load_last_discovery_run() -> dict:
    payload = _load_registry_payload()
    return payload.get("last_discovery_run") or {"timestamp": None, "new_urls": []}


def save_latest_jobs(items: list[Job]) -> None:
    LATEST_RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with LATEST_RESULTS_PATH.open("w", encoding="utf-8") as f:
        json.dump([i.model_dump(mode="json") for i in items], f, ensure_ascii=True, indent=2)


def load_latest_jobs() -> list[Job]:
    if not LATEST_RESULTS_PATH.exists():
        return []
    with LATEST_RESULTS_PATH.open("r", encoding="utf-8") as f:
        payload = json.load(f) or []
    items: list[Job] = []
    for row in payload:
        try:
            items.append(Job.model_validate(row))
        except Exception:
            continue
    return items


def load_status_jobs() -> list[dict]:
    if not STATUS_PATH.exists():
        return []
    with STATUS_PATH.open("r", encoding="utf-8") as f:
        payload = json.load(f) or {}
    return payload.get("jobs", [])


def save_status_jobs(items: list[dict]) -> None:
    STATUS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with STATUS_PATH.open("w", encoding="utf-8") as f:
        json.dump({"jobs": items}, f, ensure_ascii=True, indent=2)


def upsert_status_from_job(job: Job) -> None:
    rows = load_status_jobs()
    existing = next((r for r in rows if r.get("id") == job.canonical_key), None)
    if existing:
        return
    rows.append(
        {
            "id": job.canonical_key,
            "title": job.title,
            "company": job.company,
            "score": job.score,
            "post_date": job.post_date,
            "apply_url": job.apply_url,
            "status": "new",
            "applied_date": None,
        }
    )
    save_status_jobs(rows)


def mark_job_applied(canonical_key: str) -> str | None:
    rows = load_status_jobs()
    today = datetime.now(UTC).date().isoformat()
    changed = False
    for row in rows:
        if row.get("id") == canonical_key:
            row["status"] = "applied"
            row["applied_date"] = today
            changed = True
            break
    if changed:
        save_status_jobs(rows)
        return today
    return None


def load_pushed_keys() -> set[str]:
    if not TELEGRAM_PUSH_LOG_PATH.exists():
        return set()
    with TELEGRAM_PUSH_LOG_PATH.open("r", encoding="utf-8") as f:
        payload = json.load(f) or {}
    return set(payload.get("pushed_keys", []))


def save_pushed_keys(keys: set[str]) -> None:
    TELEGRAM_PUSH_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with TELEGRAM_PUSH_LOG_PATH.open("w", encoding="utf-8") as f:
        json.dump({"pushed_keys": sorted(keys)}, f, ensure_ascii=True, indent=2)


def load_site_health() -> dict:
    if not SITE_HEALTH_PATH.exists():
        return {}
    with SITE_HEALTH_PATH.open("r", encoding="utf-8") as f:
        return json.load(f) or {}


def save_site_health(payload: dict) -> None:
    SITE_HEALTH_PATH.parent.mkdir(parents=True, exist_ok=True)
    with SITE_HEALTH_PATH.open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=True, indent=2)


def is_site_temporarily_skipped(site_key: str) -> bool:
    payload = load_site_health()
    site = payload.get(site_key) or {}
    return int(site.get("skip_remaining", 0)) > 0


def decrement_skip_counter(site_key: str) -> None:
    payload = load_site_health()
    site = payload.get(site_key) or {}
    remaining = int(site.get("skip_remaining", 0))
    if remaining > 0:
        site["skip_remaining"] = remaining - 1
        payload[site_key] = site
        save_site_health(payload)


def record_site_failure(site_key: str, threshold: int, skip_runs: int) -> None:
    payload = load_site_health()
    site = payload.get(site_key) or {"consecutive_failures": 0, "skip_remaining": 0}
    site["consecutive_failures"] = int(site.get("consecutive_failures", 0)) + 1
    if site["consecutive_failures"] >= threshold:
        site["skip_remaining"] = skip_runs
    payload[site_key] = site
    save_site_health(payload)


def record_site_success(site_key: str) -> None:
    payload = load_site_health()
    site = payload.get(site_key) or {}
    site["consecutive_failures"] = 0
    site["skip_remaining"] = 0
    payload[site_key] = site
    save_site_health(payload)


def append_scan_metric(entry: dict) -> None:
    payload = {"runs": []}
    if SCAN_METRICS_PATH.exists():
        with SCAN_METRICS_PATH.open("r", encoding="utf-8") as f:
            payload = json.load(f) or {"runs": []}
    runs = payload.get("runs", [])
    runs.append(entry)
    payload["runs"] = runs[-200:]
    SCAN_METRICS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with SCAN_METRICS_PATH.open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=True, indent=2)
