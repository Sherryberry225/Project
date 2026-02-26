from app.services.sources import ats_adapters


def test_select_adapter_workday() -> None:
    adapter = ats_adapters.select_adapter("https://example.myworkdayjobs.com/en-US/careers")
    assert adapter is not None
    assert adapter.name == "workday"


def test_select_adapter_taleo() -> None:
    adapter = ats_adapters.select_adapter("https://example.taleo.net/careersection")
    assert adapter is not None
    assert adapter.name == "taleo"


def test_select_adapter_greenhouse() -> None:
    adapter = ats_adapters.select_adapter("https://boards.greenhouse.io/company")
    assert adapter is not None
    assert adapter.name == "greenhouse"


def test_extract_job_like_links_from_static_html(monkeypatch) -> None:
    html = """
    <html><body>
      <a href="/jobs/data-analyst">Data Analyst</a>
      <a href="/about">About</a>
      <a href="https://boards.greenhouse.io/company/jobs/123">Job Link</a>
    </body></html>
    """
    monkeypatch.setattr(ats_adapters, "fetch_html", lambda *args, **kwargs: html)
    result = ats_adapters.scrape_ats_if_supported(
        "https://boards.greenhouse.io/company", min_delay=0, max_delay=0, timeout=1, retries=0
    )
    assert result is not None
    assert len(result.links) >= 1


def test_workday_static_selector_parsing() -> None:
    html = """
    <a data-automation-id="jobTitle" href="/en-US/job/123">Data Analyst</a>
    """
    adapter = ats_adapters.WorkdayAdapter()
    links = adapter.extract_static_links(html, "https://example.myworkdayjobs.com")
    assert len(links) == 1
    assert "/en-US/job/123" in links[0]


def test_taleo_static_selector_parsing() -> None:
    html = """
    <table><tr><td><a href="/careersection/jobdetail.ftl?job=1">Business Analyst</a></td></tr></table>
    """
    adapter = ats_adapters.TaleoAdapter()
    links = adapter.extract_static_links(html, "https://example.taleo.net")
    assert len(links) == 1
    assert "jobdetail" in links[0]


def test_greenhouse_static_selector_parsing() -> None:
    html = """
    <div class="opening"><a href="https://boards.greenhouse.io/company/jobs/123">Data Engineer</a></div>
    """
    adapter = ats_adapters.GreenhouseAdapter()
    links = adapter.extract_static_links(html, "https://boards.greenhouse.io/company")
    assert len(links) == 1
    assert "/jobs/123" in links[0]
