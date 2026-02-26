from collections import Counter
from datetime import UTC, datetime
from time import perf_counter

from app.core.config import load_config
from app.core.logging import get_logger
from app.models.schemas import Job, ScanMode, ScanRequest, ScanResponse
from app.services.dedup import deduplicate_jobs
from app.services.sources.company import CompanySiteScraper
from app.services.sources.indeed import IndeedScraper
from app.services.sources.linkedin import LinkedInScraper
from app.services.storage import append_scan_metric, load_seen_urls, save_latest_jobs, save_seen_urls

logger = get_logger("wjha.pipeline")


def _selected_sources(mode: ScanMode) -> list[str]:
    if mode == ScanMode.company_only:
        return ["company_site"]
    if mode == ScanMode.company_plus_indeed:
        return ["company_site", "indeed"]
    return ["company_site", "indeed", "linkedin"]


def run_scan(payload: ScanRequest) -> ScanResponse:
    scan_started = perf_counter()
    logger.info("pipeline_scan_started", extra={"extra_data": {"mode": payload.mode.value, "city": payload.city}})
    config = load_config()
    seen_urls = load_seen_urls()

    registry = {
        "company_site": CompanySiteScraper(),
        "indeed": IndeedScraper(),
        "linkedin": LinkedInScraper(),
    }

    raw: list[Job] = []
    source_metrics: dict[str, dict] = {}
    for source_name in _selected_sources(payload.mode):
        source_cfg = config.sources.get(source_name)
        if source_cfg and not source_cfg.enabled:
            continue

        scraper = registry[source_name]
        source_started = perf_counter()
        raw.extend(scraper.fetch_jobs(payload.keywords, payload.city, payload.days, source_cfg=source_cfg))
        elapsed_ms = int((perf_counter() - source_started) * 1000)
        source_metrics[source_name] = {
            "elapsed_ms": elapsed_ms,
            "stats": getattr(scraper, "last_stats", {}),
        }
        logger.info(
            "pipeline_source_completed",
            extra={
                "extra_data": {
                    "source": source_name,
                    "elapsed_ms": elapsed_ms,
                    "stats": source_metrics[source_name]["stats"],
                }
            },
        )

    unique = deduplicate_jobs(
        raw,
        similarity_threshold=config.dedup.similarity_threshold,
        similarity_enabled=config.dedup.enabled,
    )
    filtered = [j for j in unique if j.apply_url not in seen_urls]

    seen_urls.update(j.apply_url for j in filtered)
    for job in filtered:
        seen_urls.update(job.alternate_apply_urls)
    save_seen_urls(seen_urls)
    save_latest_jobs(filtered)

    counts = Counter([j.source.value for j in filtered])
    total_elapsed_ms = int((perf_counter() - scan_started) * 1000)
    append_scan_metric(
        {
            "timestamp": datetime.now(UTC).isoformat(),
            "mode": payload.mode.value,
            "total_raw": len(raw),
            "total_unique": len(filtered),
            "duration_ms": total_elapsed_ms,
            "source_counts": dict(counts),
            "source_metrics": source_metrics,
        }
    )
    logger.info(
        "pipeline_scan_completed",
        extra={
            "extra_data": {
                "duration_ms": total_elapsed_ms,
                "total_raw": len(raw),
                "total_unique": len(filtered),
            }
        },
    )
    return ScanResponse(total_raw=len(raw), total_unique=len(filtered), source_counts=dict(counts), jobs=filtered)
