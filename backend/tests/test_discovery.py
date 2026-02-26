from app.core.config import AppConfig, DiscoveryConfig
from app.services import discovery


def _config() -> AppConfig:
    return AppConfig(
        search_queries={
            "company_site": [
                'site:*.ca/careers "{city}" "{keyword}"',
                'site:*.ca/jobs "{city}" "{keyword}"',
            ]
        },
        discovery=DiscoveryConfig(
            enabled=True,
            max_queries_per_run=2,
            num_results_per_query=5,
            require_career_path=True,
            blacklist_domains=["indeed.com", "linkedin.com"],
        ),
    )


def test_discovery_filters_and_deduplicates(monkeypatch) -> None:
    cfg = _config()
    fake_results = [
        "https://example.com/careers/data-analyst",
        "https://www.linkedin.com/jobs/view/123",
        "https://example.com/careers/data-analyst?tracking=1",
        "https://another.ca/jobs/bi-analyst",
        "https://another.ca/about",
    ]
    monkeypatch.setattr(discovery, "_search_google", lambda query, num_results: fake_results)
    res = discovery.discover_company_urls(cfg, city="Winnipeg", keywords=["data analyst"], known_urls=set())
    assert res.queries_executed == 2
    assert len(res.discovered_urls) == 2
    assert "https://example.com/careers/data-analyst" in res.discovered_urls
    assert "https://another.ca/jobs/bi-analyst" in res.discovered_urls


def test_discovery_excludes_known_urls(monkeypatch) -> None:
    cfg = _config()
    monkeypatch.setattr(
        discovery,
        "_search_google",
        lambda query, num_results: ["https://example.com/careers/data-analyst"],
    )
    res = discovery.discover_company_urls(
        cfg, city="Winnipeg", keywords=["data analyst"], known_urls={"https://example.com/careers/data-analyst"}
    )
    assert res.discovered_urls == []


def test_discovery_blocks_non_company_hosts(monkeypatch) -> None:
    cfg = _config()
    monkeypatch.setattr(
        discovery,
        "_search_google",
        lambda query, num_results: ["https://boards.greenhouse.io/company/jobs/123", "https://acme.ca/careers/data"],
    )
    res = discovery.discover_company_urls(cfg, city="Winnipeg", keywords=["data analyst"], known_urls=set())
    assert "https://acme.ca/careers/data" in res.discovered_urls
    assert all("greenhouse.io" not in u for u in res.discovered_urls)
