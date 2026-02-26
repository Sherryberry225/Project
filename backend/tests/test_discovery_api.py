from app.api import routes


def test_get_discovery_latest(monkeypatch) -> None:
    monkeypatch.setattr(routes, "load_last_discovery_run", lambda: {"timestamp": "2026-02-26T00:00:00Z", "new_urls": ["https://acme.ca/careers"]})
    monkeypatch.setattr(routes, "load_discovered_company_urls", lambda: {"https://acme.ca/careers", "https://north.ca/jobs"})
    res = routes.get_discovery_latest()
    assert res.total_discovered == 2
    assert res.last_run_new_urls == ["https://acme.ca/careers"]
