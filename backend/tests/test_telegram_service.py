from app.models.schemas import Job, SourceName
from app.services.dedup import build_canonical_key
from app.services import telegram_service
from app.core.config import TelegramConfig


def _job() -> Job:
    url = "https://example.com/job/1"
    return Job(
        company="Acme",
        title="Data Analyst",
        location="Winnipeg, MB",
        apply_url=url,
        source=SourceName.company_site,
        score=90,
        action="Strong SQL fit.",
        canonical_key=build_canonical_key("Acme", "Data Analyst", "Winnipeg, MB", url),
        collected_at="2026-02-26T00:00:00Z",
    )


def test_build_message_and_keyboard() -> None:
    job = _job()
    text = telegram_service.build_message_text(job)
    markup = telegram_service.build_reply_markup(job)
    assert "Company: Acme" in text
    assert "Score: 90/100" in text
    assert markup["inline_keyboard"][0][0]["url"] == "https://example.com/job/1"
    assert markup["inline_keyboard"][0][1]["callback_data"].startswith("apply:")


def test_handle_callback_update_success(monkeypatch) -> None:
    monkeypatch.setattr(telegram_service, "mark_job_applied", lambda k: "2026-02-26")
    payload = {"callback_query": {"data": "apply:abc123"}}
    result = telegram_service.handle_callback_update(payload)
    assert result["ok"] is True
    assert result["canonical_key"] == "abc123"


def test_push_strong_matches_deduplicates_by_pushed_key(monkeypatch) -> None:
    posts: list[dict] = []

    class FakeResp:
        status_code = 200

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def post(self, url, json):
            posts.append({"url": url, "payload": json})
            return FakeResp()

    monkeypatch.setattr(telegram_service.httpx, "Client", FakeClient)
    monkeypatch.setattr(telegram_service, "load_pushed_keys", lambda: {"already"})
    saved = {}
    monkeypatch.setattr(telegram_service, "save_pushed_keys", lambda keys: saved.setdefault("keys", keys))
    monkeypatch.setattr(telegram_service, "upsert_status_from_job", lambda job: None)

    job_new = _job()
    job_old = _job()
    job_old.canonical_key = "already"
    cfg = TelegramConfig(enabled=True, bot_token="t", chat_id="c")
    sent = telegram_service.push_strong_matches([job_old, job_new], push_min=80, cfg=cfg)

    assert sent == 1
    assert len(posts) == 1
    assert job_new.canonical_key in saved["keys"]
    assert "already" in saved["keys"]


def test_send_daily_summary(monkeypatch) -> None:
    posts: list[dict] = []

    class FakeResp:
        status_code = 200

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def post(self, url, json):
            posts.append({"url": url, "payload": json})
            return FakeResp()

    monkeypatch.setattr(telegram_service.httpx, "Client", FakeClient)
    cfg = TelegramConfig(enabled=True, bot_token="t", chat_id="c")
    ok = telegram_service.send_daily_summary(cfg, sites_target=20, raw_found=42, scored_count=8, pushed_count=3)
    assert ok is True
    assert "strong pushed=3" in posts[0]["payload"]["text"]
