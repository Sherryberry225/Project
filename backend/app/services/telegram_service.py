import httpx

from app.core.config import TelegramConfig
from app.models.schemas import Job
from app.services.storage import load_pushed_keys, mark_job_applied, save_pushed_keys, upsert_status_from_job


def push_strong_matches(jobs: list[Job], push_min: int, cfg: TelegramConfig) -> int:
    if not cfg.enabled or not cfg.bot_token or not cfg.chat_id:
        return 0

    sent = 0
    pushed_keys = load_pushed_keys()
    with httpx.Client(timeout=15.0) as client:
        for job in jobs:
            if (job.score or 0) < push_min:
                continue
            if job.canonical_key in pushed_keys:
                continue
            upsert_status_from_job(job)
            payload = {
                "chat_id": cfg.chat_id,
                "text": build_message_text(job),
                "reply_markup": build_reply_markup(job),
                "disable_web_page_preview": True,
            }
            url = f"https://api.telegram.org/bot{cfg.bot_token}/sendMessage"
            try:
                resp = client.post(url, json=payload)
                if resp.status_code < 300:
                    sent += 1
                    pushed_keys.add(job.canonical_key)
            except httpx.HTTPError:
                continue
    save_pushed_keys(pushed_keys)
    return sent


def send_daily_summary(
    cfg: TelegramConfig,
    sites_target: int,
    raw_found: int,
    scored_count: int,
    pushed_count: int,
) -> bool:
    if not cfg.enabled or not cfg.bot_token or not cfg.chat_id:
        return False
    text = (
        f"Scan Complete: target sites={sites_target} | raw jobs={raw_found} | "
        f"scored jobs={scored_count} | strong pushed={pushed_count}"
    )
    payload = {"chat_id": cfg.chat_id, "text": text, "disable_web_page_preview": True}
    url = f"https://api.telegram.org/bot{cfg.bot_token}/sendMessage"
    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(url, json=payload)
            return resp.status_code < 300
    except httpx.HTTPError:
        return False


def build_message_text(job: Job) -> str:
    score = job.score or 0
    return (
        f"Company: {job.company}\n"
        f"Role: {job.title}\n"
        f"Score: {score}/100\n"
        f"Posted: {job.post_date or 'Unknown'}\n"
        f"Brief: {(job.action or 'Review role and tailor resume.')[:180]}"
    )


def build_reply_markup(job: Job) -> dict:
    return {
        "inline_keyboard": [
            [
                {"text": "Apply Now", "url": job.apply_url},
                {"text": "Mark as Applied", "callback_data": f"apply:{job.canonical_key}"},
            ]
        ]
    }


def handle_callback_update(payload: dict) -> dict:
    callback = payload.get("callback_query") or {}
    data = callback.get("data", "")
    if not isinstance(data, str) or not data.startswith("apply:"):
        return {"ok": False, "reason": "unsupported_callback"}

    canonical_key = data.split(":", 1)[1].strip()
    if not canonical_key:
        return {"ok": False, "reason": "missing_id"}

    applied_date = mark_job_applied(canonical_key)
    if not applied_date:
        return {"ok": False, "reason": "job_not_found", "canonical_key": canonical_key}
    return {"ok": True, "canonical_key": canonical_key, "applied_date": applied_date}
