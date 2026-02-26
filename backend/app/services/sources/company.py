from collections.abc import Iterable

from app.core.config import SourceConfig, load_config
from app.models.schemas import Job, SourceName
from app.services.discovery import discover_company_urls
from app.services.storage import (
    decrement_skip_counter,
    is_site_temporarily_skipped,
    load_discovered_company_urls,
    record_site_failure,
    record_site_success,
    save_discovered_company_urls,
    save_last_discovery_run,
)
from app.services.sources.ats_adapters import scrape_ats_if_supported
from app.services.sources.base import SourceScraper
from app.services.sources.utils import abs_url, fetch_html, make_job, to_soup
from datetime import UTC, datetime


KEY_TERMS = ("analyst", "data", "business intelligence", "reporting", "analytics")


class CompanySiteScraper(SourceScraper):
    name = "company_site"

    def fetch_jobs(self, keywords: list[str], city: str, days: int, source_cfg: SourceConfig | None = None) -> list[Job]:
        config = load_config()
        cfg = source_cfg or config.sources.get(self.name) or SourceConfig()
        stored_discovered = load_discovered_company_urls()
        known_urls = set(config.companies) | set(stored_discovered)
        discovery = discover_company_urls(config, city=city, keywords=keywords, known_urls=known_urls)
        all_company_urls = list(dict.fromkeys(list(config.companies) + sorted(stored_discovered) + discovery.discovered_urls))
        if discovery.discovered_urls:
            save_discovered_company_urls(set(stored_discovered) | set(discovery.discovered_urls))
        save_last_discovery_run(discovery.discovered_urls, timestamp=datetime.now(UTC).isoformat())

        items: list[Job] = []
        stats = {
            "sites_total": len(all_company_urls),
            "sites_attempted": 0,
            "sites_success": 0,
            "sites_skipped": 0,
            "ats_sites": 0,
            "ats_browser_fallbacks": 0,
            "discovery_queries": discovery.queries_executed,
            "discovery_raw_candidates": discovery.raw_candidates,
            "discovery_new_urls": len(discovery.discovered_urls),
        }

        for careers_url in all_company_urls:
            if is_site_temporarily_skipped(careers_url):
                decrement_skip_counter(careers_url)
                stats["sites_skipped"] += 1
                continue

            stats["sites_attempted"] += 1
            html = fetch_html(
                careers_url,
                min_delay=cfg.min_delay,
                max_delay=cfg.max_delay,
                timeout=cfg.timeout,
                retries=cfg.retries,
            )
            if not html:
                record_site_failure(
                    careers_url,
                    threshold=config.reliability.failure_threshold,
                    skip_runs=config.reliability.skip_runs,
                )
                continue
            record_site_success(careers_url)
            stats["sites_success"] += 1

            ats = scrape_ats_if_supported(
                careers_url,
                min_delay=cfg.min_delay,
                max_delay=cfg.max_delay,
                timeout=cfg.timeout,
                retries=cfg.retries,
            )
            if ats and ats.links:
                stats["ats_sites"] += 1
                if ats.used_browser:
                    stats["ats_browser_fallbacks"] += 1
                items.extend(self._build_jobs_from_links(careers_url, ats.links, city, cfg.max_results))
            else:
                items.extend(self._parse_jobs(careers_url, html, city, cfg.max_results))

        self.last_stats = stats
        return _dedupe_local(items)

    def _parse_jobs(self, base_url: str, html: str, city: str, max_results: int) -> list[Job]:
        soup = to_soup(html)
        company = _company_from_url(base_url)
        jobs: list[Job] = []

        for link in soup.select("a[href]")[:300]:
            title = link.get_text(" ", strip=True)
            href = link.get("href")
            if not title or not href:
                continue

            normalized_title = title.lower()
            if not any(k in normalized_title for k in KEY_TERMS):
                continue

            apply_url = abs_url(base_url, href)
            if not apply_url:
                continue

            jobs.append(
                make_job(
                    company=company,
                    title=title,
                    location=f"{city}, MB",
                    apply_url=apply_url,
                    source=SourceName.company_site,
                    source_job_id=None,
                )
            )
            if len(jobs) >= max_results:
                break

        return jobs

    def _build_jobs_from_links(self, base_url: str, links: list[str], city: str, max_results: int) -> list[Job]:
        company = _company_from_url(base_url)
        jobs: list[Job] = []
        for link in links:
            title = _title_from_link(link)
            normalized_title = title.lower()
            if not any(k in normalized_title for k in KEY_TERMS):
                continue
            jobs.append(
                make_job(
                    company=company,
                    title=title,
                    location=f"{city}, MB",
                    apply_url=link,
                    source=SourceName.company_site,
                    source_job_id=None,
                )
            )
            if len(jobs) >= max_results:
                break
        return jobs


def _company_from_url(url: str) -> str:
    host = url.replace("https://", "").replace("http://", "").split("/")[0]
    return host.replace("www.", "")


def _title_from_link(url: str) -> str:
    tail = url.rstrip("/").split("/")[-1]
    tail = tail.replace("-", " ").replace("_", " ")
    if not tail:
        return "Job Posting"
    return " ".join([w.capitalize() for w in tail.split()[:10]])


def _dedupe_local(items: Iterable[Job]) -> list[Job]:
    seen: set[str] = set()
    unique: list[Job] = []
    for i in items:
        if i.canonical_key in seen:
            continue
        seen.add(i.canonical_key)
        unique.append(i)
    return unique
