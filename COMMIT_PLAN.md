# Commit Plan

## Goal
Create clean, reviewable commits grouped by feature area.

## Suggested Commit Order

1. `feat(core): initialize backend pipeline and config foundation`
- FastAPI app skeleton, base models, initial pipeline wiring.
- Core config and data file bootstrap.

2. `feat(scraping): add multi-source adapters and ATS routing`
- Company/Indeed/LinkedIn scrapers.
- ATS adapters (Workday/Taleo/Greenhouse) with Playwright fallback.
- Discovery engine integration and URL registry support.

3. `feat(scoring): add resume upload and AI scoring pipeline`
- Resume parsing (TXT/DOCX/PDF), in-memory store.
- Anthropic integration with fallback scoring and threshold labeling.

4. `feat(ui): add web dashboard and latest/discovery APIs`
- Frontend dashboard assets.
- `/api/jobs/latest` and `/api/discovery/latest`.
- Source filters, sorting, CSV export, discovery panel.

5. `feat(notify): add Telegram push, callbacks, and apply tracking`
- Strong-match push, push dedup, daily summary.
- Apply callback + local status sync.

6. `feat(ops): add reliability metrics, benchmark, and system checks`
- Failure skip logic, scan metrics persistence.
- Benchmark and system check scripts.
- Dockerfile + docker-compose.

7. `chore(docs): finalize README, gap analysis, and status docs`
- README updates.
- `PRD_GAP_ANALYSIS.md`, `FINAL_STATUS.md`, `JobFinder` updates.

8. `chore(repo): add .gitignore and release hygiene`
- Add repository ignore rules for runtime artifacts.

## Optional Validation Before Each Commit
```powershell
$env:PYTHONPATH='d:\Project\backend'
backend\.venv\Scripts\python.exe -m pytest backend\tests -q
```
