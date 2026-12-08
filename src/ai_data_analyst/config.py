import os
from pathlib import Path


def project_root() -> Path:
    override = os.environ.get("AI_ANALYST_ROOT")
    root = Path(override or ".").resolve()
    if not override:
        root = next((p for p in (root, *root.parents)
                     if (p / "opencode.jsonc").is_file() and (p / "knowledge").is_dir()), root)
    for folder in ("knowledge/tables", "knowledge/business-logic", "knowledge/domain-context", ".opencode/skills"):
        if not (root / folder).is_dir():
            raise ValueError(f"Отсутствует {folder} в корне проекта {root}")
    return root
