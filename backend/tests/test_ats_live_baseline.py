import json
import os
from pathlib import Path

import pytest

from app.services.sources.ats_adapters import scrape_ats_if_supported, select_adapter


PROJECT_ROOT = Path(__file__).resolve().parents[2]
BASELINE_PATH = PROJECT_ROOT / "backend" / "tests" / "fixtures" / "ats_live_baseline.json"


@pytest.mark.skipif(os.getenv("RUN_ATS_LIVE") != "1", reason="Set RUN_ATS_LIVE=1 to execute live ATS baseline checks.")
def test_ats_live_baseline() -> None:
    baseline = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    assert isinstance(baseline, list)
    assert len(baseline) >= 3

    for item in baseline:
        adapter = select_adapter(item["url"])
        assert adapter is not None
        assert adapter.name == item["adapter"]

        result = scrape_ats_if_supported(item["url"], min_delay=0, max_delay=0, timeout=12, retries=0)
        assert result is not None
        assert result.adapter == item["adapter"]
        assert len(result.links) >= int(item.get("min_links", 0))
