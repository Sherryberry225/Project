import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from statistics import mean
from time import perf_counter

from app.models.schemas import ScanRequest
from app.services.pipeline import run_scan


PROJECT_ROOT = Path(__file__).resolve().parents[2]
METRICS_PATH = PROJECT_ROOT / "data" / "scan_metrics.json"
REPORT_PATH = PROJECT_ROOT / "data" / "performance_report.json"


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = int((len(ordered) - 1) * p)
    return ordered[idx]


def load_latest_metric() -> dict:
    if not METRICS_PATH.exists():
        return {}
    with METRICS_PATH.open("r", encoding="utf-8") as f:
        payload = json.load(f) or {}
    runs = payload.get("runs", [])
    return runs[-1] if runs else {}


def main() -> None:
    parser = argparse.ArgumentParser(description="Run WJHA performance benchmark.")
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--mode", type=str, default="all_sources", choices=["company_only", "company_plus_indeed", "all_sources"])
    parser.add_argument("--days", type=int, default=1)
    parser.add_argument("--city", type=str, default="Winnipeg")
    args = parser.parse_args()

    durations_ms: list[float] = []
    raw_counts: list[int] = []
    unique_counts: list[int] = []
    site_success_rates: list[float] = []

    for idx in range(args.runs):
        started = perf_counter()
        result = run_scan(
            ScanRequest(
                mode=args.mode,
                days=args.days,
                city=args.city,
            )
        )
        elapsed_ms = (perf_counter() - started) * 1000.0
        durations_ms.append(elapsed_ms)
        raw_counts.append(result.total_raw)
        unique_counts.append(result.total_unique)

        metric = load_latest_metric()
        company_stats = ((metric.get("source_metrics") or {}).get("company_site") or {}).get("stats", {})
        total_sites = float(company_stats.get("sites_total", 0) or 0)
        success_sites = float(company_stats.get("sites_success", 0) or 0)
        rate = (success_sites / total_sites) if total_sites > 0 else 0.0
        site_success_rates.append(rate)

        print(
            f"Run {idx + 1}/{args.runs}: duration_ms={elapsed_ms:.0f}, "
            f"raw={result.total_raw}, unique={result.total_unique}, "
            f"company_site_success_rate={rate:.2%}"
        )

    report = {
        "timestamp": datetime.now(UTC).isoformat(),
        "mode": args.mode,
        "runs": args.runs,
        "duration_ms": {
            "avg": round(mean(durations_ms), 2) if durations_ms else 0,
            "p95": round(percentile(durations_ms, 0.95), 2),
            "max": round(max(durations_ms), 2) if durations_ms else 0,
        },
        "counts": {
            "raw_avg": round(mean(raw_counts), 2) if raw_counts else 0,
            "unique_avg": round(mean(unique_counts), 2) if unique_counts else 0,
        },
        "company_site_success_rate_avg": round(mean(site_success_rates), 4) if site_success_rates else 0,
        "within_8_min_budget": (max(durations_ms) <= 480000) if durations_ms else False,
    }

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with REPORT_PATH.open("w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=True, indent=2)

    print(json.dumps(report, indent=2))
    print(f"Saved report: {REPORT_PATH}")


if __name__ == "__main__":
    main()
