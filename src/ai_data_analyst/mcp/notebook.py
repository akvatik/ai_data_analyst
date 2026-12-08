import json
import hashlib
from typing import Annotated

import nbformat
from mcp.server.fastmcp import FastMCP
from pydantic import Field

from ai_data_analyst.config import project_root
from ai_data_analyst.knowledge.registry import Registry, issues
from ai_data_analyst.models import Id, Model, Version
from ai_data_analyst.notebooks.builder import Citation, Plan, assemble, filename, project_path, save

server = FastMCP("notebook")


class Reference(Model):
    id: Id
    version: Version


@server.tool()
def build_notebook(name: str, plan: Plan, knowledge: Annotated[list[Reference], Field(max_length=50)],
                   template_skill: Id | None = None, template_name: str | None = None) -> dict[str, object]:
    """Собрать проверенный .ipynb по плану и выбранным approved-знаниям, без запуска кода."""
    root = project_root()
    path = project_path(root, "notebooks", filename(name))
    citations = []
    skills = {}
    if bool(template_skill) != bool(template_name):
        raise ValueError("Укажите ID Skill и имя шаблона вместе")
    with Registry(root).snapshot() as db:
        for ref in knowledge:
            row = db.execute("SELECT card,digest FROM items WHERE id=? AND status='approved'", (ref.id,)).fetchone()
            if not row:
                raise ValueError(f"Недоступное знание {ref.id}")
            card = json.loads(row["card"])
            if card["version"] != ref.version or issues(db, ref.id):
                raise ValueError(f"Версия или конфликт требует проверки: {ref.id}")
            citations.append(Citation(id=ref.id, version=ref.version, source=card["source"],
                                      path=card["path"], digest=row["digest"]))
            if card["type"] == "skill":
                skills[ref.id] = card["name"]
    template = None
    template_ref = None
    if template_skill:
        if template_skill not in skills:
            raise ValueError("Шаблон должен принадлежать выбранному Skill")
        template_path = project_path(root, ".opencode", "skills", skills[template_skill],
                                     "templates", filename(template_name))
        raw_template = template_path.read_bytes()
        template = nbformat.reads(raw_template.decode("utf-8-sig"), as_version=4)
        template_ref = {"skill": template_skill, "name": template_name,
                        "digest": hashlib.sha256(raw_template).hexdigest()}
    nb = assemble(plan, citations, template)
    if template_ref:
        nb.metadata["ai_data_analyst"]["template"] = template_ref
    save(nb, path)
    return {"status": "validated", "path": path.relative_to(root).as_posix(), "cells": len(nb.cells),
            "executed": False, "knowledge": [c.model_dump() for c in citations]}


def main():
    server.run(transport="stdio")
