from collections.abc import Iterable
from urllib.parse import quote_plus

from app.core.config import SourceConfig
from app.models.schemas import Job, SourceName
from app.services.sources.base import SourceScraper
from app.services.sources.utils import fetch_html, make_job, to_soup


class IndeedScraper(SourceScraper):
    name = "indeed"

    def fetch_jobs(self, keywords: list[str], city: str, days: int, source_cfg: SourceConfig | None = None) -> list[Job]:
        cfg = source_cfg or SourceConfig()
        items: list[Job] = []
        stats = {"queries_attempted": 0, "queries_success": 0}
        for keyword in keywords[:3]:
            stats["queries_attempted"] += 1
            url = self._search_url(keyword=keyword, city=city, days=days)
            html = fetch_html(
                url,
                min_delay=cfg.min_delay,
                max_delay=cfg.max_delay,
                timeout=cfg.timeout,
                retries=cfg.retries,
            )
            if not html:
                continue
            stats["queries_success"] += 1
            items.extend(self._parse_results(html, city, cfg.max_results))
        self.last_stats = stats
        return _dedupe_local(items)

    def _search_url(self, keyword: str, city: str, days: int) -> str:
        q = quote_plus(keyword)
        l = quote_plus(f"{city}, MB")
        return f"https://ca.indeed.com/jobs?q={q}&l={l}&fromage={days}&sort=date"

    def _parse_results(self, html: str, city: str, max_results: int = 20) -> list[Job]:
        soup = to_soup(html)
        jobs: list[Job] = []

        for card in soup.select("div.job_seen_beacon")[: max_results * 2]:
            title_el = card.select_one("h2 a")
            if not title_el:
                continue

            title = title_el.get_text(strip=True)
            href = title_el.get("href")
            if not href:
                continue

            company = card.select_one("span.companyName")
            loc = card.select_one("div.companyLocation")

            jobs.append(
                make_job(
                    company=company.get_text(strip=True) if company else "Unknown Company",
                    title=title,
                    location=loc.get_text(strip=True) if loc else f"{city}, MB",
                    apply_url=f"https://ca.indeed.com{href}",
                    source=SourceName.indeed,
                    source_job_id=card.get("data-jk"),
                )
            )
            if len(jobs) >= max_results:
                break

        return jobs


def _dedupe_local(items: Iterable[Job]) -> list[Job]:
    seen: set[str] = set()
    unique: list[Job] = []
    for i in items:
        if i.canonical_key in seen:
            continue
        seen.add(i.canonical_key)
        unique.append(i)
    return unique
