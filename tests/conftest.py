from pathlib import Path

import pytest
import yaml

from ai_data_analyst.knowledge.registry import Registry

PROJECT = Path(__file__).resolve().parents[1]
FOLDERS = {"table": "knowledge/tables", "domain": "knowledge/domain-context",
           "business-rule": "knowledge/business-logic", "skill": ".opencode/skills"}


@pytest.fixture
def root(tmp_path, monkeypatch):
    for folder in [*FOLDERS.values(), "config"]:
        (tmp_path / folder).mkdir(parents=True)
    (tmp_path / "config/catalogs.yaml").write_text("catalogs: {}", "utf-8")
    monkeypatch.setenv("AI_ANALYST_ROOT", str(tmp_path))
    return tmp_path


@pytest.fixture
def registry(root):
    return Registry(root)


@pytest.fixture
def author(root):
    def write(kind, item_id, *, md=False, body="Текст фикстуры", **extra):
        date = "2026-01-01T00:00:00Z"
        meta = dict(id=item_id, type=kind, name=item_id, description="Краткая карточка",
                    domain="fixture", status="approved", version="1.0.0", created_at=date,
                    updated_at=date, source="fixture-source",
                    history=[dict(version="1.0.0", date=date, summary="Первая редакция")])
        if kind == "table":
            meta.update(grain="строка", storage_type="fixture", data_source="src",
                        columns=[dict(name="k", data_type="int", nullable=False, description="ключ")])
        if kind == "business-rule":
            meta.update(definition="определение", algorithm="порядок расчёта")
        meta.update(extra)
        base = root / FOLDERS[kind]
        if kind == "skill":
            base = base / item_id
            base.mkdir(exist_ok=True)
            native = {k: meta.pop(k) for k in ("name", "description")}
            (base / "knowledge.yaml").write_text(yaml.safe_dump(meta, allow_unicode=True), "utf-8")
            meta = native
            path = base / "SKILL.md"
            md = True
        else:
            md = md or kind == "domain"
            path = base / (item_id + (".md" if md else ".yaml"))
        header = yaml.safe_dump(meta, allow_unicode=True)
        path.write_text(f"---\n{header}---\n{body}\n" if md else header, "utf-8")
        return path
    return write
