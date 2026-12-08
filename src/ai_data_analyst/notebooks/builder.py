import os
import re
from copy import deepcopy
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Annotated, Literal

import nbformat
from pydantic import Field

from ai_data_analyst.models import Id, Model, Text, Version


class Citation(Model):
    id: Id
    version: Version
    source: Text
    path: Text
    digest: str = Field(pattern=r"^[a-f0-9]{64}$")


CellId = Annotated[str, Field(pattern=r"^[a-zA-Z0-9_-]{1,64}$")]


class Cell(Model):
    id: CellId
    kind: Literal["markdown", "python", "sql", "check"]
    source: str = Field(min_length=1, max_length=200000)
    before: CellId | None = None


class Plan(Model):
    task: Text
    cells: Annotated[list[Cell], Field(min_length=1, max_length=256)]


def assemble(plan: Plan, citations: list[Citation], template=None):
    nb = deepcopy(template) if template is not None else nbformat.v4.new_notebook()
    if nb.nbformat != 4:
        raise ValueError("Требуется шаблон nbformat 4")
    if nb.nbformat_minor < 5:
        used = {c.id for c in nb.cells if "id" in c}
        for index, cell in enumerate(nb.cells):
            if "id" not in cell:
                candidate = f"template-{index}"
                while candidate in used:
                    candidate += "-x"
                cell.id = candidate
                used.add(candidate)
        nb.nbformat_minor = 5
    if len({c.get("id") for c in nb.cells}) != len(nb.cells):
        raise ValueError("Повтор ID в шаблоне")
    nbformat.validate(nb)
    positions = {c.id: c for c in nb.cells}
    if len({c.id for c in plan.cells}) != len(plan.cells):
        raise ValueError("Повтор ID в плане ячеек")
    for step in plan.cells:
        old = positions.get(step.id)
        cell = (nbformat.v4.new_markdown_cell if step.kind == "markdown"
                else nbformat.v4.new_code_cell)(source=step.source, id=step.id)
        if old is not None:
            cell.metadata = deepcopy(old.metadata)
            if cell.cell_type == old.cell_type == "markdown" and "attachments" in old:
                cell.attachments = deepcopy(old.attachments)
        cell.metadata["analyst_role"] = step.kind
        if step.before is not None:
            anchor = positions.get(step.before)
            if anchor is None or step.id == step.before:
                raise ValueError(f"Недопустимый якорь {step.before}")
            if old is not None:
                nb.cells.remove(old)
            nb.cells.insert(nb.cells.index(anchor), cell)
        elif old is None:
            nb.cells.append(cell)
        else:
            nb.cells[nb.cells.index(old)] = cell
        positions[step.id] = cell
    for cell in nb.cells:
        if cell.cell_type == "code":
            cell.outputs = []
            cell.execution_count = None
    nb.metadata["ai_data_analyst"] = {"task": plan.task,
        "knowledge": [c.model_dump() for c in citations]}
    nbformat.validate(nb)
    return nb


def filename(name):
    if not re.fullmatch(r"[a-zA-Z0-9_-][a-zA-Z0-9_.-]{0,100}\.ipynb", name) or Path(name).is_reserved():
        raise ValueError("Требуется простое имя файла .ipynb")
    return name


def project_path(root, *parts):
    path = root.joinpath(*parts)
    if path.resolve() != path or not path.is_relative_to(root):
        raise ValueError("Путь выходит за разрешённый каталог")
    return path


def save(nb, path, overwrite=False):
    nbformat.validate(nb)
    data = nbformat.writes(nb).encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp_path = Path(tmp.name)
        try:
            tmp.write(data)
        except BaseException:
            tmp.close()
            tmp_path.unlink(missing_ok=True)
            raise
    try:
        if overwrite:
            os.replace(tmp_path, path)
        else:
            try:
                os.link(tmp_path, path)
            except FileExistsError:
                if path.read_bytes() != data:
                    raise ValueError("Имя занято другим ноутбуком")
    finally:
        tmp_path.unlink(missing_ok=True)
