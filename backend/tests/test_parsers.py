from app.services.sources.indeed import IndeedScraper
from app.services.sources.linkedin import LinkedInScraper


def test_indeed_parser_extracts_job() -> None:
    html = """
    <html><body>
      <div class="job_seen_beacon" data-jk="abc123">
        <h2><a href="/viewjob?jk=abc123">Data Analyst</a></h2>
        <span class="companyName">Acme Corp</span>
        <div class="companyLocation">Winnipeg, MB</div>
      </div>
    </body></html>
    """
    scraper = IndeedScraper()
    jobs = scraper._parse_results(html, "Winnipeg", max_results=10)
    assert len(jobs) == 1
    assert jobs[0].company == "Acme Corp"
    assert jobs[0].title == "Data Analyst"
    assert jobs[0].apply_url == "https://ca.indeed.com/viewjob"


def test_linkedin_parser_extracts_job() -> None:
    html = """
    <ul>
      <li data-entity-urn="urn:li:jobPosting:123">
        <a class="base-card__full-link" href="/jobs/view/123?trackingId=xyz">open</a>
        <h3 class="base-search-card__title">Business Intelligence Analyst</h3>
        <h4 class="base-search-card__subtitle">Northwind</h4>
        <span class="job-search-card__location">Winnipeg, Manitoba, Canada</span>
      </li>
    </ul>
    """
    scraper = LinkedInScraper()
    jobs = scraper._parse_results(html, "Winnipeg", max_results=10)
    assert len(jobs) == 1
    assert jobs[0].company == "Northwind"
    assert jobs[0].title == "Business Intelligence Analyst"
    assert jobs[0].apply_url == "https://www.linkedin.com/jobs/view/123"
