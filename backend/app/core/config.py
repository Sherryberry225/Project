from pathlib import Path
import os

import yaml
from pydantic import BaseModel, Field

from app.core.paths import config_path


class SourceConfig(BaseModel):
    enabled: bool = True
    min_delay: float = 0.5
    max_delay: float = 2.0
    timeout: float = 15.0
    retries: int = 1
    max_results: int = 25


class ScoreThresholds(BaseModel):
    push_min: int = 80
    display_min: int = 40


class RateLimit(BaseModel):
    min_delay: float = 1.0
    max_delay: float = 3.0


class DedupConfig(BaseModel):
    enabled: bool = True
    similarity_threshold: float = 0.93


class ReliabilityConfig(BaseModel):
    failure_threshold: int = 3
    skip_runs: int = 3


class DiscoveryConfig(BaseModel):
    enabled: bool = True
    max_queries_per_run: int = 3
    num_results_per_query: int = 10
    require_career_path: bool = True
    require_company_domain: bool = True
    blocked_host_keywords: list[str] = Field(
        default_factory=lambda: [
            "myworkdayjobs.com",
            "taleo.net",
            "greenhouse.io",
            "lever.co",
            "jobvite.com",
            "smartrecruiters.com",
            "icims.com",
            "workable.com",
        ]
    )
    blacklist_domains: list[str] = Field(
        default_factory=lambda: [
            "indeed.com",
            "linkedin.com",
            "glassdoor.com",
            "monster.com",
            "workopolis.com",
            "ziprecruiter.com",
        ]
    )


class AIConfig(BaseModel):
    provider: str = "mock"
    model: str = "claude-sonnet-4-5"
    max_tokens: int = 600
    temperature: float = 0.2
    batch_size: int = 5
    api_key: str | None = None
    fallback_to_mock: bool = True


class TelegramConfig(BaseModel):
    enabled: bool = False
    bot_token: str | None = None
    chat_id: str | None = None


class AppConfig(BaseModel):
    sources: dict[str, SourceConfig] = Field(default_factory=dict)
    score_thresholds: ScoreThresholds = Field(default_factory=ScoreThresholds)
    time_window_days: int = 3
    search_queries: dict[str, list[str]] = Field(default_factory=dict)
    companies: list[str] = Field(default_factory=list)
    rate_limit: RateLimit = Field(default_factory=RateLimit)
    dedup: DedupConfig = Field(default_factory=DedupConfig)
    reliability: ReliabilityConfig = Field(default_factory=ReliabilityConfig)
    discovery: DiscoveryConfig = Field(default_factory=DiscoveryConfig)
    ai: AIConfig = Field(default_factory=AIConfig)
    telegram: TelegramConfig = Field(default_factory=TelegramConfig)


CONFIG_PATH = config_path()


def load_config(path: Path | None = None) -> AppConfig:
    resolved = path or CONFIG_PATH
    if not resolved.exists():
        raise ValueError(f"Missing config file: {resolved}")

    with resolved.open("r", encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}

    raw.setdefault("ai", {})
    raw["ai"]["api_key"] = raw["ai"].get("api_key") or os.getenv("ANTHROPIC_API_KEY")
    raw.setdefault("telegram", {})
    raw["telegram"]["bot_token"] = raw["telegram"].get("bot_token") or os.getenv("TELEGRAM_BOT_TOKEN")
    raw["telegram"]["chat_id"] = str(raw["telegram"].get("chat_id") or os.getenv("TELEGRAM_CHAT_ID") or "")
    if not raw["telegram"]["chat_id"]:
        raw["telegram"]["chat_id"] = None

    return AppConfig.model_validate(raw)
