import json
from typing import Any

from app.core.config import AIConfig
from app.models.schemas import Job


KEYWORDS = ("analyst", "data", "bi", "business intelligence", "reporting", "analytics", "sql", "python")


def score_jobs(
    jobs: list[Job],
    resume_text: str,
    display_min: int = 40,
    push_min: int = 80,
    ai_cfg: AIConfig | None = None,
) -> list[Job]:
    cfg = ai_cfg or AIConfig()
    if cfg.provider.lower() == "anthropic":
        try:
            return _score_jobs_anthropic(jobs, resume_text, display_min=display_min, push_min=push_min, ai_cfg=cfg)
        except Exception:
            if not cfg.fallback_to_mock:
                raise
    return _score_jobs_mock(jobs, resume_text, display_min=display_min, push_min=push_min)


def _score_jobs_anthropic(jobs: list[Job], resume_text: str, display_min: int, push_min: int, ai_cfg: AIConfig) -> list[Job]:
    if not ai_cfg.api_key:
        return _score_jobs_mock(jobs, resume_text, display_min=display_min, push_min=push_min)

    from anthropic import Anthropic

    client = Anthropic(api_key=ai_cfg.api_key)
    scored: list[Job] = []
    batch_size = max(1, ai_cfg.batch_size)
    for i in range(0, len(jobs), batch_size):
        batch = jobs[i : i + batch_size]
        results = _call_anthropic_batch(client, batch, resume_text, ai_cfg)
        for job, result in zip(batch, results):
            score = int(result.get("score", 0))
            if score < display_min:
                continue
            job.score = score
            job.pros = _safe_list(result.get("pros"))
            job.cons = _safe_list(result.get("cons"))
            job.action = str(result.get("action", "")).strip() or "Tailor resume bullets to this role."
            job.match_label = _label(score, push_min=push_min)
            scored.append(job)
    return scored


def _call_anthropic_batch(client: Any, batch: list[Job], resume_text: str, ai_cfg: AIConfig) -> list[dict[str, Any]]:
    system_prompt = (
        "You are a hiring analyst. Return strict JSON only as an array. "
        "Each item must contain: score (0-100 int), pros (max 3 strings), cons (max 3 strings), action (string)."
    )
    jobs_payload = [
        {
            "index": idx,
            "company": j.company,
            "title": j.title,
            "location": j.location,
            "apply_url": j.apply_url,
        }
        for idx, j in enumerate(batch)
    ]

    user_prompt = {
        "resume": resume_text[:12000],
        "jobs": jobs_payload,
        "instructions": "Score each job against the resume.",
    }

    response = client.messages.create(
        model=ai_cfg.model,
        max_tokens=ai_cfg.max_tokens,
        temperature=ai_cfg.temperature,
        system=system_prompt,
        messages=[{"role": "user", "content": json.dumps(user_prompt, ensure_ascii=True)}],
    )

    text_blocks = [c.text for c in response.content if getattr(c, "type", "") == "text"]
    payload = "".join(text_blocks).strip()
    data = _extract_json(payload)
    if not isinstance(data, list):
        raise ValueError("Anthropic response is not a JSON list.")
    normalized: list[dict[str, Any]] = []
    for item in data:
        if isinstance(item, dict):
            normalized.append(item)
    while len(normalized) < len(batch):
        normalized.append({"score": 0, "pros": [], "cons": [], "action": ""})
    return normalized[: len(batch)]


def _extract_json(text: str) -> Any:
    text = text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if len(lines) >= 3:
            text = "\n".join(lines[1:-1]).strip()
    return json.loads(text)


def _safe_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(v) for v in value][:3]


def _score_jobs_mock(jobs: list[Job], resume_text: str, display_min: int, push_min: int) -> list[Job]:
    resume_lower = resume_text.lower()
    scored: list[Job] = []
    for job in jobs:
        title = (job.title or "").lower()
        company = (job.company or "").lower()
        features = _extract_features(title + " " + company, resume_lower)
        score = _score(features)
        if score < display_min:
            continue

        job.score = score
        job.pros = _build_pros(features)
        job.cons = _build_cons(features)
        job.action = _build_action(features)
        job.match_label = _label(score, push_min=push_min)
        scored.append(job)
    return scored


def _extract_features(job_text: str, resume_text: str) -> dict[str, bool]:
    return {
        "has_sql": "sql" in job_text and "sql" in resume_text,
        "has_python": "python" in job_text and "python" in resume_text,
        "has_analytics": ("analytics" in job_text or "analyst" in job_text) and ("analytics" in resume_text or "analyst" in resume_text),
        "has_reporting": "reporting" in job_text and "report" in resume_text,
        "has_bi": ("bi" in job_text or "business intelligence" in job_text)
        and ("bi" in resume_text or "business intelligence" in resume_text),
    }


def _score(features: dict[str, bool]) -> int:
    score = 35
    if features["has_analytics"]:
        score += 20
    if features["has_sql"]:
        score += 15
    if features["has_python"]:
        score += 15
    if features["has_reporting"]:
        score += 10
    if features["has_bi"]:
        score += 10
    return min(score, 100)


def _build_pros(features: dict[str, bool]) -> list[str]:
    pros: list[str] = []
    if features["has_sql"]:
        pros.append("Resume shows SQL alignment for data querying needs.")
    if features["has_python"]:
        pros.append("Python capability aligns with scripting/analysis workflows.")
    if features["has_analytics"]:
        pros.append("Relevant analytics background matches analyst responsibilities.")
    if features["has_reporting"]:
        pros.append("Reporting experience supports dashboard and KPI work.")
    if features["has_bi"]:
        pros.append("BI exposure maps to business intelligence requirements.")
    if not pros:
        pros.append("Core analyst role alignment detected from resume context.")
    return pros[:3]


def _build_cons(features: dict[str, bool]) -> list[str]:
    cons: list[str] = []
    if not features["has_sql"]:
        cons.append("SQL evidence is weak or missing.")
    if not features["has_python"]:
        cons.append("Python experience is not clearly demonstrated.")
    if not features["has_bi"]:
        cons.append("Business intelligence tooling exposure is limited.")
    return cons[:3]


def _build_action(features: dict[str, bool]) -> str:
    if not features["has_sql"]:
        return "Add one bullet with SQL projects and measurable outcomes."
    if not features["has_python"]:
        return "Add one bullet highlighting Python-based analysis automation."
    return "Tailor the top 3 resume bullets to match this role's keywords."


def _label(score: int, push_min: int) -> str:
    if score >= push_min:
        return "Strong Match"
    if score >= 60:
        return "Good Match"
    return "Partial Match"


def keyword_prefilter(jobs: list[Job]) -> list[Job]:
    filtered: list[Job] = []
    for job in jobs:
        text = f"{job.title} {job.company}".lower()
        if any(k in text for k in KEYWORDS):
            filtered.append(job)
    return filtered
