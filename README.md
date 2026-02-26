# WJHA backend starter

Requirement confirmation:

```text
This implementation uses a multi-source strategy:
- Primary: company-owned career sites
- Additional: Indeed and LinkedIn job sources
```

Run backend:

```powershell
cd d:\Project
C:\Users\beaut\AppData\Local\Programs\Python\Python312\python.exe -m venv backend\.venv
.\backend\.venv\Scripts\Activate.ps1
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
$env:PLAYWRIGHT_BROWSERS_PATH='0'
backend\.venv\Scripts\python.exe -m playwright install chromium
$env:PYTHONPATH='d:\Project\backend'
backend\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Open dashboard:

```text
http://127.0.0.1:8000/
```

Test endpoint:

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/scan -ContentType 'application/json' -Body '{"mode":"all_sources","days":3}'
```

Upload resume and run scoring:

```powershell
$env:ANTHROPIC_API_KEY="your_api_key_here"   # optional; default provider is mock
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/resume/upload -Form @{ file = Get-Item ".\resume.docx" }
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/scan/with-scoring -ContentType 'application/json' -Body '{"mode":"all_sources","days":3}'
```

Switch provider in `config/config.yaml`:

```yaml
ai:
  provider: "anthropic"   # or "mock"
  model: "claude-sonnet-4-5"
  batch_size: 5
  fallback_to_mock: true
```

Enable Telegram push (strong matches only):

```powershell
$env:TELEGRAM_BOT_TOKEN="your_bot_token"
$env:TELEGRAM_CHAT_ID="your_chat_id"
```

```yaml
telegram:
  enabled: true
  bot_token: null   # optional if env var is set
  chat_id: null     # optional if env var is set
```

Mark as applied:

```powershell
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/jobs/<canonical_key>/apply"
```

Telegram callback webhook endpoint:

```text
POST /api/telegram/webhook
```

Behavior notes:

```text
- Only jobs with score >= push_min are pushed.
- Telegram push is deduplicated by canonical_key (persisted in data/telegram_push_log.json).
- A scan summary message is sent after each scored scan.
```

Reliability and ops:

```text
- Consecutive failures per company site are tracked in data/site_health.json.
- Sites are temporarily skipped after threshold failures (config.reliability).
- Scan metrics are appended to data/scan_metrics.json (latency, source stats, counts).
- ATS domains (Workday/Taleo/Greenhouse) use adapter routing with static-first + Playwright fallback.
- Company discovery uses Google query templates and writes discovered URLs to data/url_registry.json.
```

Docker one-command startup:

```powershell
docker compose up --build
```

Performance benchmark:

```powershell
$env:PYTHONPATH='d:\Project\backend'
backend\.venv\Scripts\python.exe backend\scripts\perf_benchmark.py --runs 3 --mode all_sources --days 1
```

Benchmark report is saved to:

```text
data/performance_report.json
```

ATS live regression baseline (optional):

```powershell
$env:PYTHONPATH='d:\Project\backend'
backend\.venv\Scripts\python.exe backend\scripts\ats_live_regression.py
```

Optional pytest live checks:

```powershell
$env:RUN_ATS_LIVE='1'
$env:PYTHONPATH='d:\Project\backend'
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_ats_live_baseline.py -q
```

URL registry structure:

```json
{
  "seen_urls": [],
  "discovered_company_urls": [],
  "last_discovery_run": {
    "timestamp": "2026-02-26T00:00:00Z",
    "new_urls": []
  }
}
```

Discovery API:

```text
GET /api/discovery/latest
```

Discovery validation:

```text
- Applies blacklist domains (aggregators).
- Applies blocked host keywords for non-company ATS hosting domains.
- Requires career/jobs-like URL markers when enabled.
```

Structured logging and request correlation:

```text
- JSON logs are emitted for API requests and pipeline stages.
- Each request is assigned/carries X-Request-ID.
- Response includes X-Request-ID for traceability across services.
```

GitHub manual workflow:

```text
Workflow: Manual Regression
- run_ats_live=false: core regression tests only
- run_ats_live=true: core tests + ATS live baseline + ATS live report artifact
```

GitHub PR workflow:

```text
Workflow: PR Check
- Trigger: pull_request to main/master
- Runs core automated tests only (ATS live excluded)
```
