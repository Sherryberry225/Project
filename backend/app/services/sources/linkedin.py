from collections.abc import Iterable
from urllib.parse import quote_plus

from app.core.config import SourceConfig
from app.models.schemas import Job, SourceName
from app.services.sources.base import SourceScraper
from app.services.sources.utils import abs_url, fetch_html, make_job, to_soup


class LinkedInScraper(SourceScraper):
    name = "linkedin"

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
        secs = max(1, days) * 86400
        k = quote_plus(keyword)
        loc = quote_plus(f"{city}, Manitoba, Canada")
        return (
            "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
            f"?keywords={k}&location={loc}&f_TPR=r{secs}&start=0"
        )

    def _parse_results(self, html: str, city: str, max_results: int = 25) -> list[Job]:
        soup = to_soup(html)
        jobs: list[Job] = []

        for item in soup.select("li")[: max_results * 2]:
            link = item.select_one("a.base-card__full-link") or item.select_one("a")
            title_el = item.select_one("h3.base-search-card__title") or item.select_one("h3")
            company_el = item.select_one("h4.base-search-card__subtitle") or item.select_one("h4")
            loc_el = item.select_one("span.job-search-card__location")

            if not link or not title_el:
                continue

            apply_url = abs_url("https://www.linkedin.com", link.get("href"))
            if not apply_url:
                continue

            jobs.append(
                make_job(
                    company=company_el.get_text(strip=True) if company_el else "Unknown Company",
                    title=title_el.get_text(strip=True),
                    location=loc_el.get_text(strip=True) if loc_el else f"{city}, MB",
                    apply_url=apply_url,
                    source=SourceName.linkedin,
                    source_job_id=item.get("data-entity-urn"),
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
