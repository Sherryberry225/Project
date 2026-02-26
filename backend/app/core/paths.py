from pathlib import Path


def project_root() -> Path:
    # backend/app/core/paths.py -> project root is three levels up from app/
    return Path(__file__).resolve().parents[3]


def config_path() -> Path:
    return project_root() / "config" / "config.yaml"


def data_dir() -> Path:
    return project_root() / "data"
