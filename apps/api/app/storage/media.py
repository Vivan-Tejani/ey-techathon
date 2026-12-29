"""Local evidence media storage outside the web public directory."""

import re
from pathlib import Path

_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9_-]+$")
_SAFE_EXT_RE = re.compile(r"^\.[A-Za-z0-9]{1,10}$")


def _validate_id(value: str, label: str) -> str:
    if not _SAFE_ID_RE.match(value):
        raise ValueError(f"Invalid {label}: {value!r}")
    return value


def _sanitize_suffix(filename: str) -> str:
    suffix = Path(filename).suffix
    return suffix if _SAFE_EXT_RE.match(suffix) else ""


class MediaStore:
    """Saves and resolves uploaded evidence bytes by session and artifact ID."""

    def __init__(self, base_dir: Path) -> None:
        self.base_dir = base_dir.resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def save_bytes(
        self, session_id: str, artifact_id: str, filename: str, data: bytes
    ) -> str:
        safe_session = _validate_id(session_id, "session_id")
        safe_artifact = _validate_id(artifact_id, "artifact_id")
        safe_suffix = _sanitize_suffix(filename)

        relpath = Path(safe_session) / f"{safe_artifact}{safe_suffix}"
        full_path = self.resolve_path(relpath.as_posix())
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_bytes(data)
        return relpath.as_posix()

    def resolve_path(self, relpath: str) -> Path:
        candidate = Path(relpath)
        if candidate.is_absolute():
            raise ValueError("Absolute paths are not allowed in MediaStore.")
        resolved = (self.base_dir / candidate).resolve()
        if not resolved.is_relative_to(self.base_dir) or resolved == self.base_dir:
            raise ValueError(f"Path escapes media store boundary: {relpath!r}")
        return resolved
