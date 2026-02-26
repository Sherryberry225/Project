from threading import Lock


_lock = Lock()
_resume_text: str | None = None


def set_resume_text(value: str) -> None:
    global _resume_text
    with _lock:
        _resume_text = value


def get_resume_text() -> str | None:
    with _lock:
        return _resume_text
