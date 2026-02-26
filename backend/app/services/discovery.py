from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlparse

from app.core.config import AppConfig


@dataclass
class DiscoveryResult:
    discovered_urls: list[str]
    queries_executed: int
    raw_candidates: int


def discover_company_urls(config: AppConfig, city: str, keywords: list[str], known_urls: set[str]) -> DiscoveryResult:
    if not config.discovery.enabled:
        return DiscoveryResult(discovered_urls=[], queries_executed=0, raw_candidates=0)

    queries = _build_queries(config.search_queries.get("company_site", []), city, keywords)
    queries = queries[: max(1, config.discovery.max_queries_per_run)]

    raw: list[str] = []
    executed = 0
    for query in queries:
        executed += 1
        raw.extend(_search_google(query, num_results=config.discovery.num_results_per_query))

    filtered = _filter_company_urls(
        raw,
        blacklist_domains=config.discovery.blacklist_domains,
        require_career_path=config.discovery.require_career_path,
        require_company_domain=config.discovery.require_company_domain,
        blocked_host_keywords=config.discovery.blocked_host_keywords,
    )
    unique_new = [u for u in filtered if u not in known_urls]
    return DiscoveryResult(discovered_urls=unique_new, queries_executed=executed, raw_candidates=len(raw))


def _build_queries(templates: list[str], city: str, keywords: list[str]) -> list[str]:
    primary = keywords[0] if keywords else "data analyst"
    queries: list[str] = []
    for t in templates:
        q = t.replace("{city}", city).replace("{keyword}", primary)
        queries.append(q)
    if not queries:
        queries = [
            f'site:*.ca/careers "{city}" "{primary}"',
            f'site:*.ca/jobs "{city}" "{primary}"',
            f'"careers" "{city}" "{primary}"',
        ]
    return queries


def _search_google(query: str, num_results: int) -> list[str]:
    try:
        from googlesearch import search
    except Exception:
        return []
    try:
        return [u for u in search(query, num_results=num_results)]
    except Exception:
        return []


def _filter_company_urls(
    urls: list[str],
    blacklist_domains: list[str],
    require_career_path: bool,
    require_company_domain: bool,
    blocked_host_keywords: list[str],
) -> list[str]:
    filtered: list[str] = []
    seen: set[str] = set()
    for url in urls:
        normalized = _normalize_url(url)
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        if _is_blacklisted(normalized, blacklist_domains):
            continue
        if require_company_domain and not _is_likely_company_owned(normalized, blocked_host_keywords):
            continue
        if require_career_path and not _looks_like_career_url(normalized):
            continue
        filtered.append(normalized)
    return filtered


def _normalize_url(url: str) -> str | None:
    try:
        parsed = urlparse(url)
    except Exception:
        return None
    if parsed.scheme not in {"http", "https"}:
        return None
    if not parsed.netloc:
        return None
    return f"{parsed.scheme}://{parsed.netloc}{parsed.path}".rstrip("/")


def _is_blacklisted(url: str, blacklist_domains: list[str]) -> bool:
    host = (urlparse(url).netloc or "").lower()
    return any(domain.lower() in host for domain in blacklist_domains)


def _looks_like_career_url(url: str) -> bool:
    low = url.lower()
    markers = ("/careers", "/career", "/jobs", "/job", "careers.", "jobs.")
    return any(m in low for m in markers)


def _is_likely_company_owned(url: str, blocked_host_keywords: list[str]) -> bool:
    host = (urlparse(url).netloc or "").lower()
    if not host:
        return False
    if host.startswith("www."):
        host = host[4:]
    if any(k.lower() in host for k in blocked_host_keywords):
        return False
    # Basic sanity: at least one dot and not obviously generic CDN host.
    if "." not in host:
        return False
    generic_host_markers = ("cdn.", "static.", "assets.")
    if any(host.startswith(m) for m in generic_host_markers):
        return False
    return True
