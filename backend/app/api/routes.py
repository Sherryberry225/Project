from collections import Counter

from fastapi import APIRouter, Body, File, HTTPException, UploadFile

from app.core.config import load_config
from app.core.logging import get_logger
from app.models.schemas import ApplyResponse, DiscoveryResponse, ResumeUploadResponse, ScanRequest, ScanResponse
from app.services.pipeline import run_scan
from app.services.resume_parser import parse_resume_bytes
from app.services.resume_store import get_resume_text, set_resume_text
from app.services.scoring import keyword_prefilter, score_jobs
from app.services.storage import (
    load_discovered_company_urls,
    load_last_discovery_run,
    load_latest_jobs,
    load_status_jobs,
    mark_job_applied,
    upsert_status_from_job,
)
from app.services.telegram_service import handle_callback_update, push_strong_matches, send_daily_summary

router = APIRouter(tags=["scan"])
logger = get_logger("wjha.routes")


def _attach_status(items):
    status_rows = load_status_jobs()
    status_map = {r.get("id"): r for r in status_rows}
    for job in items:
        row = status_map.get(job.canonical_key)
        if not row:
            continue
        job.status = row.get("status")
        job.applied_date = row.get("applied_date")
    return items


@router.post("/scan", response_model=ScanResponse)
def scan_jobs(payload: ScanRequest) -> ScanResponse:
    logger.info("scan_requested", extra={"extra_data": {"mode": payload.mode.value, "city": payload.city, "days": payload.days}})
    try:
        return run_scan(payload)
    except ValueError as exc:
        logger.warning("scan_invalid", extra={"extra_data": {"error": str(exc)}})
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/jobs/latest", response_model=ScanResponse)
def get_latest_jobs(
    source: str | None = None,
    min_score: int = 40,
    sort_by: str = "score",
) -> ScanResponse:
    items = load_latest_jobs()
    if source:
        items = [j for j in items if j.source.value == source]
    if min_score > 0:
        items = [j for j in items if (j.score or 0) >= min_score]

    if sort_by == "date":
        items.sort(key=lambda j: j.post_date or "", reverse=True)
    else:
        items.sort(key=lambda j: j.score or 0, reverse=True)

    items = _attach_status(items)
    counts = Counter([j.source.value for j in items])
    return ScanResponse(
        total_raw=len(items),
        total_unique=len(items),
        source_counts=dict(counts),
        jobs=items,
    )


@router.get("/discovery/latest", response_model=DiscoveryResponse)
def get_discovery_latest() -> DiscoveryResponse:
    last = load_last_discovery_run()
    discovered = load_discovered_company_urls()
    return DiscoveryResponse(
        timestamp=last.get("timestamp"),
        total_discovered=len(discovered),
        last_run_new_urls=last.get("new_urls") or [],
    )


@router.post("/resume/upload", response_model=ResumeUploadResponse)
async def upload_resume(file: UploadFile = File(...)) -> ResumeUploadResponse:
    try:
        content = await file.read()
        text, source_type = parse_resume_bytes(content, file.filename or "")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if not text:
        raise HTTPException(status_code=400, detail="Failed to extract resume text.")

    set_resume_text(text)
    logger.info("resume_uploaded", extra={"extra_data": {"source_type": source_type, "chars": len(text)}})
    return ResumeUploadResponse(message="Resume parsed and stored in memory.", chars=len(text), source_type=source_type)


@router.post("/scan/with-scoring", response_model=ScanResponse)
def scan_jobs_with_scoring(payload: ScanRequest) -> ScanResponse:
    resume_text = get_resume_text()
    if not resume_text:
        raise HTTPException(status_code=400, detail="Resume not uploaded. Call /api/resume/upload first.")

    cfg = load_config()
    logger.info("scan_with_scoring_requested", extra={"extra_data": {"mode": payload.mode.value, "city": payload.city}})
    base = run_scan(payload)
    prefiltered = keyword_prefilter(base.jobs)
    scored = score_jobs(
        prefiltered,
        resume_text,
        display_min=cfg.score_thresholds.display_min,
        push_min=cfg.score_thresholds.push_min,
        ai_cfg=cfg.ai,
    )
    for job in scored:
        upsert_status_from_job(job)
    scored = _attach_status(scored)
    pushed_count = push_strong_matches(scored, cfg.score_thresholds.push_min, cfg.telegram)
    send_daily_summary(
        cfg.telegram,
        sites_target=len(cfg.companies),
        raw_found=base.total_raw,
        scored_count=len(scored),
        pushed_count=pushed_count,
    )
    counts = Counter([j.source.value for j in scored])
    logger.info(
        "scan_with_scoring_completed",
        extra={
            "extra_data": {
                "raw_jobs": base.total_raw,
                "scored_jobs": len(scored),
                "pushed_count": pushed_count,
            }
        },
    )
    return ScanResponse(total_raw=base.total_raw, total_unique=len(scored), source_counts=dict(counts), jobs=scored)


@router.post("/jobs/{canonical_key}/apply", response_model=ApplyResponse)
def mark_applied(canonical_key: str) -> ApplyResponse:
    applied_date = mark_job_applied(canonical_key)
    if not applied_date:
        raise HTTPException(status_code=404, detail="Job status record not found.")
    logger.info("job_marked_applied", extra={"extra_data": {"canonical_key": canonical_key, "applied_date": applied_date}})
    return ApplyResponse(applied=True, canonical_key=canonical_key, applied_date=applied_date)


@router.post("/telegram/webhook")
def telegram_webhook(payload: dict = Body(...)) -> dict:
    return handle_callback_update(payload)
