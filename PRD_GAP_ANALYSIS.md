# PRD Gap Analysis (Current Implementation vs WJHA PRD v2.0)

## Scope
This document compares the current codebase in `d:/Project` against the PRD goals for WJHA v2.0.

## Summary
- Overall status: **Core MVP is functional** (multi-source scan, scoring pipeline, dashboard, Telegram push, local persistence, ops metrics).
- Main gap type: **production-grade scraping depth and robustness**, especially for ATS flows and discovery automation.

## High Priority Gaps

### 1) Discovery Engine is partially complete
- PRD expectation:
  - Automatic Google-query discovery with multiple templates.
  - URL registry growth from discovery results.
  - Aggregator filtering logic and domain validation.
- Current state:
  - Google-based discovery service is implemented with query template execution, filtering, dedup, and registry persistence.
  - Discovery is integrated into company-source scan runs.
  - Validation remains heuristic (domain/path checks) without deeper ownership verification.
- Impact:
  - Company coverage grows slowly and depends on manual config updates.
- Recommended action:
  - Add stronger company-domain ownership validation and allowlist/denylist governance for production use.

### 2) ATS-specific scraping adapters (Workday/Taleo/Greenhouse) are partially complete
- PRD expectation:
  - Site-specific navigation and extraction behaviors for modern ATS portals.
- Current state:
  - ATS adapter layer exists for Workday/Taleo/Greenhouse routing.
  - Includes adapter-specific static selectors plus Playwright multi-page fallback extraction.
  - Deep per-ATS interactions (auth walls, advanced filters, modal details) remain incomplete.
- Impact:
  - Lower recall on dynamic/click-through ATS pages.
- Recommended action:
  - Extend current adapters with true per-ATS navigation workflows (filters, pagination, detail expansion) and robust selectors.

### 3) Company scraper uses keyword-link heuristic, not full job detail extraction
- PRD expectation:
  - Extract full fields including normalized post date, JD text, salary/location when present.
- Current state:
  - Detects likely job links and emits minimal metadata.
- Impact:
  - Limited data quality for downstream ranking/explanations.
- Recommended action:
  - Add detail-page fetch + structured extraction pipeline for company-site results.

### 4) Resume handling includes in-memory text only (good), but no upload-session model
- PRD expectation:
  - Shared friend usage through web app with consistent scoring behavior.
- Current state:
  - Single-process in-memory resume state (`resume_store`) for all requests.
- Impact:
  - Multi-user/session collisions under shared use.
- Recommended action:
  - Add request/session-bound resume context (signed token or short-lived server cache key).

## Medium Priority Gaps

### 5) Real-time progress is UI-simulated, not backend stream-driven
- PRD expectation:
  - Progress like "Scanning X... 8/20" from actual backend state.
- Current state:
  - Frontend shows synthetic progress pulse during request execution.
- Impact:
  - UX mismatch vs real pipeline state.
- Recommended action:
  - Add SSE or websocket progress events from pipeline stages.

### 6) AI scoring output contract is partially aligned
- PRD expectation:
  - Structured score/pros/cons/action with stable quality.
- Current state:
  - Anthropic integration exists with fallback to rule-based mock.
  - Prompt and response validation are basic; no strict schema retry loop.
- Impact:
  - Occasional formatting/quality variance possible.
- Recommended action:
  - Add schema-validated parser + retry policy + explicit model response guards.

### 7) Date handling is limited for sources without explicit post dates
- PRD expectation:
  - "No date" cases handled via diff-based new listing logic.
- Current state:
  - Incremental seen-URL logic exists, but source-level date normalization is limited.
- Impact:
  - Date sorting/filtering quality can degrade for no-date jobs.
- Recommended action:
  - Add post-date parser utilities and explicit `is_new_by_diff` flag.

### 8) Telegram callback handling does not edit original message state
- PRD expectation:
  - Message edit/strike-through after "Mark as Applied".
- Current state:
  - Callback updates local status; no message edit call yet.
- Impact:
  - Telegram UX is functional but less polished.
- Recommended action:
  - Add callback message-edit API call and persist message metadata for updates.

## Low Priority / Nice-to-Have Gaps

### 9) Logging and observability are file-based, not centralized structured logs
- Current state:
  - Metrics persisted to JSON files (`scan_metrics.json`, etc.).
- Recommended action:
  - Add structured log events and optional log shipping target.

### 10) Frontend stack differs from PRD suggestion
- PRD expectation:
  - React + Tailwind.
- Current state:
  - Static HTML/CSS/JS dashboard.
- Impact:
  - Not blocking for functionality, but reduces maintainability for larger UI scope.
- Recommended action:
  - Migrate frontend to React incrementally only if UI scope grows.

## Acceptance Status Snapshot
- `Multi-source normalized output`: **Met**
- `Duplicate merge across sources`: **Met**
- `Strong-match Telegram push once`: **Met**
- `8-minute runtime budget`: **Met in current benchmark run**
- `No resume persisted to disk`: **Met**

## Recommended Next Iteration (Order)
1. Implement ATS adapters with Playwright (Workday -> Taleo -> Greenhouse).
2. Build Google-based Discovery Engine and URL validation pipeline.
3. Add real backend progress streaming to dashboard.
4. Harden Anthropic schema validation/retry behavior.
5. Improve Telegram callback UX (message edit + applied marker).
