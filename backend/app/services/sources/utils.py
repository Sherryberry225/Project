import random
import time
from datetime import UTC, datetime
from urllib.parse import ParseResult, urljoin, urlparse, urlunparse

import httpx
from bs4 import BeautifulSoup

from app.models.schemas import Job, SourceName
from app.services.dedup import build_canonical_key

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:126.0) Gecko/20100101 Firefox/126.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14.4; rv:126.0) Gecko/20100101 Firefox/126.0",
]


def maybe_delay(min_delay: float, max_delay: float) -> None:
    if max_delay <= 0:
        return
    low = max(0.0, min_delay)
    high = max(low, max_delay)
    time.sleep(random.uniform(low, high))


def fetch_html(
    url: str,
    min_delay: float = 0.0,
    max_delay: float = 0.0,
    timeout: float = 15.0,
    retries: int = 1,
) -> str | None:
    headers = {"User-Agent": random.choice(USER_AGENTS)}
    attempts = max(1, retries + 1)

    with httpx.Client(timeout=timeout, follow_redirects=True, headers=headers) as client:
        for attempt in range(attempts):
            maybe_delay(min_delay, max_delay)
            try:
                resp = client.get(url)
                if resp.status_code in (403, 429):
                    if attempt < attempts - 1:
                        time.sleep(min(8.0, 2.0 * (attempt + 1)))
                        continue
                    return None
                if resp.status_code >= 400:
                    return None
                return resp.text
            except httpx.HTTPError:
                if attempt >= attempts - 1:
                    return None
                time.sleep(min(8.0, 2.0 * (attempt + 1)))
    return None


def to_soup(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "html.parser")


def canonicalize_apply_url(url: str) -> str:
    parsed = urlparse(url)
    host = parsed.netloc.lower()

    # Job pages often include volatile tracking params; strip query/fragment.
    if "linkedin.com" in host or "indeed." in host:
        cleaned = ParseResult(
            scheme=parsed.scheme,
            netloc=parsed.netloc,
            path=parsed.path,
            params="",
            query="",
            fragment="",
        )
        return urlunparse(cleaned)

    return url


def make_job(
    company: str,
    title: str,
    location: str | None,
    apply_url: str,
    source: SourceName,
    source_job_id: str | None = None,
    post_date: str | None = None,
) -> Job:
    normalized_url = canonicalize_apply_url(apply_url)
    canonical_key = build_canonical_key(company, title, location, normalized_url)
    return Job(
        company=company,
        title=title,
        location=location,
        apply_url=normalized_url,
        post_date=post_date,
        source=source,
        source_job_id=source_job_id,
        canonical_key=canonical_key,
        collected_at=datetime.now(UTC),
    )


def abs_url(base_url: str, href: str | None) -> str | None:
    if not href:
        return None
    return urljoin(base_url, href)
