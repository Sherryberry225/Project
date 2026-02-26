from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class SourceName(str, Enum):
    company_site = "company_site"
    indeed = "indeed"
    linkedin = "linkedin"


class ScanMode(str, Enum):
    company_only = "company_only"
    company_plus_indeed = "company_plus_indeed"
    all_sources = "all_sources"


class ScanRequest(BaseModel):
    keywords: list[str] = Field(default_factory=lambda: ["data analyst", "business analyst", "bi analyst"])
    city: str = "Winnipeg"
    days: int = 3
    mode: ScanMode = ScanMode.all_sources


class Job(BaseModel):
    company: str
    title: str
    location: str | None = None
    apply_url: str
    post_date: str | None = None
    source: SourceName
    source_job_id: str | None = None
    alternate_apply_urls: list[str] = Field(default_factory=list)
    score: int | None = None
    pros: list[str] = Field(default_factory=list)
    cons: list[str] = Field(default_factory=list)
    action: str | None = None
    match_label: str | None = None
    status: str | None = None
    applied_date: str | None = None
    canonical_key: str
    collected_at: datetime


class ScanResponse(BaseModel):
    total_raw: int
    total_unique: int
    source_counts: dict[str, int] = Field(default_factory=dict)
    jobs: list[Job]


class ResumeUploadResponse(BaseModel):
    message: str
    chars: int
    source_type: str


class ApplyResponse(BaseModel):
    applied: bool
    canonical_key: str
    applied_date: str | None = None


class DiscoveryResponse(BaseModel):
    timestamp: str | None = None
    total_discovered: int
    last_run_new_urls: list[str] = Field(default_factory=list)
