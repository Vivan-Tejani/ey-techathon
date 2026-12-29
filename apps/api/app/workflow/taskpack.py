"""Versioned JSON task pack loader."""

import json
import re
from pathlib import Path
from typing import Any

_SAFE_PACK_ID_RE = re.compile(r"^[A-Za-z0-9_-]+$")


class TaskPackNotFoundError(FileNotFoundError):
    """Raised when the requested task pack or version does not exist."""


def load_task_pack(taskpacks_dir: Path, pack_id: str, pack_version: str) -> dict[str, Any]:
    """Load and validate a versioned task pack JSON file."""
    if not _SAFE_PACK_ID_RE.match(pack_id):
        raise TaskPackNotFoundError(f"Invalid task pack ID: {pack_id!r}")

    base_dir = taskpacks_dir.resolve()
    path = (base_dir / f"{pack_id}.json").resolve()
    if not path.is_relative_to(base_dir) or not path.exists():
        raise TaskPackNotFoundError(f"Task pack '{pack_id}' not found at {path}")

    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("pack_id") != pack_id:
        raise TaskPackNotFoundError(
            f"Task pack file mismatch: expected '{pack_id}', got '{data.get('pack_id')}'"
        )
    if data.get("pack_version") != pack_version:
        raise TaskPackNotFoundError(
            f"Task pack '{pack_id}' version '{pack_version}' not found "
            f"(available: {data.get('pack_version')})"
        )
    if not isinstance(data.get("items"), list) or not data["items"]:
        raise TaskPackNotFoundError(f"Task pack '{pack_id}@{pack_version}' has no checklist items.")
    return data
