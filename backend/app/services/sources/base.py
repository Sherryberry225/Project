from abc import ABC, abstractmethod

from app.core.config import SourceConfig
from app.models.schemas import Job


class SourceScraper(ABC):
    name: str

    @abstractmethod
    def fetch_jobs(self, keywords: list[str], city: str, days: int, source_cfg: SourceConfig | None = None) -> list[Job]:
        raise NotImplementedError
