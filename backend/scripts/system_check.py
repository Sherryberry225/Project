import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = PROJECT_ROOT / "config" / "config.yaml"
DATA_DIR = PROJECT_ROOT / "data"


def check_file(path: Path) -> tuple[bool, str]:
    if path.exists():
        return True, f"OK: {path}"
    return False, f"MISSING: {path}"


def check_json(path: Path, required_keys: list[str]) -> tuple[bool, str]:
    if not path.exists():
        return False, f"MISSING: {path}"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return False, f"INVALID JSON: {path} ({exc})"
    missing = [k for k in required_keys if k not in payload]
    if missing:
        return False, f"MISSING KEYS {missing}: {path}"
    return True, f"OK JSON: {path}"


def check_import(module_name: str) -> tuple[bool, str]:
    try:
        __import__(module_name)
    except Exception as exc:
        return False, f"IMPORT FAIL: {module_name} ({exc})"
    return True, f"OK IMPORT: {module_name}"


def main() -> None:
    checks: list[tuple[bool, str]] = []

    checks.append(check_file(CONFIG_PATH))
    checks.append(check_json(DATA_DIR / "url_registry.json", ["seen_urls"]))
    checks.append(check_json(DATA_DIR / "jobs_status.json", ["jobs"]))
    checks.append(check_file(DATA_DIR / "exclude_list.txt"))

    for module in ["fastapi", "httpx", "anthropic", "playwright", "bs4", "yaml"]:
        checks.append(check_import(module))

    ok_count = sum(1 for ok, _ in checks if ok)
    total = len(checks)
    for ok, msg in checks:
        print(("PASS" if ok else "FAIL") + " | " + msg)
    print(f"\nSummary: {ok_count}/{total} checks passed.")
    if ok_count != total:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
