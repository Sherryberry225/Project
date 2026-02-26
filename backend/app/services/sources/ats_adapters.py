from __future__ import annotations

from dataclasses import dataclass
import os

from app.services.sources.utils import fetch_html, to_soup


ATS_DOMAINS = {
    "workday": ("myworkdayjobs.com", "workday"),
    "taleo": ("taleo.net", "oraclecloud.com"),
    "greenhouse": ("greenhouse.io", "boards.greenhouse.io"),
}


@dataclass
class ATSAdapterResult:
    links: list[str]
    used_browser: bool
    adapter: str
    pages_scanned: int = 1


class BaseATSAdapter:
    name = "base"

    def can_handle(self, url: str) -> bool:
        raise NotImplementedError

    def scrape_job_links(self, url: str, min_delay: float, max_delay: float, timeout: float, retries: int) -> ATSAdapterResult:
        html = fetch_html(url, min_delay=min_delay, max_delay=max_delay, timeout=timeout, retries=retries)
        if not html:
            return ATSAdapterResult(links=[], used_browser=False, adapter=self.name, pages_scanned=1)

        static_links = self.extract_static_links(html, url)
        if static_links:
            return ATSAdapterResult(links=static_links, used_browser=False, adapter=self.name, pages_scanned=1)

        browser_links, pages = _playwright_extract_links(url, adapter_name=self.name, timeout=timeout, max_pages=3)
        return ATSAdapterResult(links=browser_links, used_browser=True, adapter=self.name, pages_scanned=pages)

    def extract_static_links(self, html: str, base_url: str) -> list[str]:
        return _extract_generic_links(html, base_url)


class WorkdayAdapter(BaseATSAdapter):
    name = "workday"

    def can_handle(self, url: str) -> bool:
        u = url.lower()
        return any(d in u for d in ATS_DOMAINS["workday"])

    def extract_static_links(self, html: str, base_url: str) -> list[str]:
        soup = to_soup(html)
        links: list[str] = []
        selectors = [
            "a[data-automation-id='jobTitle']",
            "a[href*='/job/']",
            "a[href*='myworkdayjobs.com']",
        ]
        for selector in selectors:
            for anchor in soup.select(selector):
                href = anchor.get("href") or ""
                if not href:
                    continue
                link = _to_abs(base_url, href)
                if link and link not in links:
                    links.append(link)
        if not links:
            links = _extract_generic_links(html, base_url)
        return links[:60]


class TaleoAdapter(BaseATSAdapter):
    name = "taleo"

    def can_handle(self, url: str) -> bool:
        u = url.lower()
        return any(d in u for d in ATS_DOMAINS["taleo"])

    def extract_static_links(self, html: str, base_url: str) -> list[str]:
        soup = to_soup(html)
        links: list[str] = []
        selectors = [
            "table a[href*='jobdetail']",
            "a[href*='careersection']",
            "a[href*='job']",
        ]
        for selector in selectors:
            for anchor in soup.select(selector):
                href = anchor.get("href") or ""
                if not href:
                    continue
                link = _to_abs(base_url, href)
                if link and link not in links:
                    links.append(link)
        if not links:
            links = _extract_generic_links(html, base_url)
        return links[:60]


class GreenhouseAdapter(BaseATSAdapter):
    name = "greenhouse"

    def can_handle(self, url: str) -> bool:
        u = url.lower()
        return any(d in u for d in ATS_DOMAINS["greenhouse"])

    def extract_static_links(self, html: str, base_url: str) -> list[str]:
        soup = to_soup(html)
        links: list[str] = []
        selectors = [
            "div.opening a[href]",
            "a[href*='/jobs/']",
            "section a[href*='greenhouse.io']",
        ]
        for selector in selectors:
            for anchor in soup.select(selector):
                href = anchor.get("href") or ""
                if not href:
                    continue
                link = _to_abs(base_url, href)
                if link and link not in links:
                    links.append(link)
        if not links:
            links = _extract_generic_links(html, base_url)
        return links[:60]


ADAPTERS: list[BaseATSAdapter] = [WorkdayAdapter(), TaleoAdapter(), GreenhouseAdapter()]


def select_adapter(url: str) -> BaseATSAdapter | None:
    for adapter in ADAPTERS:
        if adapter.can_handle(url):
            return adapter
    return None


def scrape_ats_if_supported(
    url: str, min_delay: float, max_delay: float, timeout: float, retries: int
) -> ATSAdapterResult | None:
    adapter = select_adapter(url)
    if not adapter:
        return None
    return adapter.scrape_job_links(url, min_delay=min_delay, max_delay=max_delay, timeout=timeout, retries=retries)


def _extract_generic_links(html: str, base_url: str) -> list[str]:
    soup = to_soup(html)
    links: list[str] = []
    for anchor in soup.select("a[href]"):
        href = anchor.get("href") or ""
        text = anchor.get_text(" ", strip=True).lower()
        if not href:
            continue
        if ("job" in href.lower() or "career" in href.lower() or "position" in href.lower()) or (
            "analyst" in text or "data" in text or "business intelligence" in text
        ):
            link = _to_abs(base_url, href)
            if link and link not in links:
                links.append(link)
    return links[:60]


def _to_abs(base_url: str, href: str) -> str:
    if href.startswith("http://") or href.startswith("https://"):
        return href
    if href.startswith("/"):
        host = base_url.split("//", 1)
        if len(host) == 2:
            domain = host[1].split("/", 1)[0]
            return f"{host[0]}//{domain}{href}"
    return f"{base_url.rstrip('/')}/{href.lstrip('/')}"


def _playwright_extract_links(url: str, adapter_name: str, timeout: float = 15.0, max_pages: int = 3) -> tuple[list[str], int]:
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", "0")
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        return [], 1

    links: list[str] = []
    timeout_ms = int(max(1.0, timeout) * 1000)
    pages_scanned = 0

    selectors_by_adapter = {
        "workday": ["a[data-automation-id='jobTitle']", "a[href*='/job/']", "a[href*='myworkdayjobs.com']"],
        "taleo": ["table a[href*='job']", "a[href*='careersection']"],
        "greenhouse": ["div.opening a[href]", "a[href*='/jobs/']"],
    }
    next_selectors = [
        "button[aria-label='Next']",
        "a[aria-label='Next']",
        "button:has-text('Next')",
        "a:has-text('Next')",
    ]

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()
            page.goto(url, timeout=timeout_ms)
            _dismiss_common_banners(page)
            for _ in range(max_pages):
                pages_scanned += 1
                page.wait_for_timeout(1200)
                page_links = _collect_page_links(page, selectors_by_adapter.get(adapter_name, ["a[href*='job']"]))
                for link in page_links:
                    if link not in links:
                        links.append(link)
                if not _goto_next_page(page, next_selectors, timeout_ms):
                    break
            browser.close()
    except Exception:
        return [], max(1, pages_scanned)

    return links[:80], max(1, pages_scanned)


def _dismiss_common_banners(page) -> None:
    labels = [
        "Accept",
        "Accept All",
        "I Accept",
        "Allow all",
    ]
    for label in labels:
        try:
            btn = page.get_by_role("button", name=label)
            if btn.count() > 0:
                btn.first.click(timeout=1200)
                page.wait_for_timeout(250)
                break
        except Exception:
            continue


def _collect_page_links(page, selectors: list[str]) -> list[str]:
    links: list[str] = []
    for selector in selectors:
        try:
            hrefs = page.eval_on_selector_all(selector, "els => els.map(e => e.href || e.getAttribute('href'))")
        except Exception:
            continue
        for href in hrefs:
            if not isinstance(href, str):
                continue
            low = href.lower()
            if "job" in low or "career" in low or "position" in low:
                if href not in links:
                    links.append(href)
    return links


def _goto_next_page(page, selectors: list[str], timeout_ms: int) -> bool:
    for selector in selectors:
        try:
            loc = page.locator(selector)
            if loc.count() == 0:
                continue
            if not loc.first.is_enabled():
                continue
            loc.first.click(timeout=1200)
            page.wait_for_load_state("networkidle", timeout=timeout_ms)
            return True
        except Exception:
            continue
    return False
