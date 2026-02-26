import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

from app.services.sources.ats_adapters import scrape_ats_if_supported, select_adapter


PROJECT_ROOT = Path(__file__).resolve().parents[2]
BASELINE_PATH = PROJECT_ROOT / "backend" / "tests" / "fixtures" / "ats_live_baseline.json"
REPORT_PATH = PROJECT_ROOT / "data" / "ats_live_regression_report.json"


def main() -> None:
    parser = argparse.ArgumentParser(description="Run live ATS adapter regression checks.")
    parser.add_argument("--baseline", type=str, default=str(BASELINE_PATH))
    parser.add_argument("--timeout", type=float, default=15.0)
    args = parser.parse_args()

    baseline = json.loads(Path(args.baseline).read_text(encoding="utf-8"))
    results: list[dict] = []

    for item in baseline:
        name = item["name"]
        url = item["url"]
        expected_adapter = item["adapter"]
        min_links = int(item.get("min_links", 0))

        adapter = select_adapter(url)
        adapter_name = adapter.name if adapter else None
        out = scrape_ats_if_supported(url, min_delay=0, max_delay=0, timeout=args.timeout, retries=0) if adapter else None
        links_count = len(out.links) if out else 0
        ok = (adapter_name == expected_adapter) and (links_count >= min_links)

        results.append(
            {
                "name": name,
                "url": url,
                "expected_adapter": expected_adapter,
                "actual_adapter": adapter_name,
                "links_count": links_count,
                "min_links": min_links,
                "used_browser": bool(out.used_browser) if out else False,
                "pages_scanned": int(out.pages_scanned) if out else 0,
                "ok": ok,
            }
        )
        print(
            f"{name}: adapter={adapter_name}, links={links_count}, "
            f"browser={bool(out.used_browser) if out else False}, ok={ok}"
        )

    report = {
        "timestamp": datetime.now(UTC).isoformat(),
        "total": len(results),
        "passed": sum(1 for r in results if r["ok"]),
        "results": results,
    }
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=True, indent=2), encoding="utf-8")
    print(f"Saved report: {REPORT_PATH}")

    if report["passed"] != report["total"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
