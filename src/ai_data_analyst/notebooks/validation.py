import json
from os import walk
from pathlib import Path

import nbformat
from nbformat.validator import iter_validate


def strict_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Повторяющийся ключ JSON: {key}")
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError(f"Недопустимое значение JSON: {value}")


def notebook_report(path: Path, *, inspect: bool = False):
    if path.suffix.lower() != ".ipynb":
        raise ValueError("Ожидается файл .ipynb")
    raw = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=strict_object,
                     parse_constant=reject_constant)
    if not isinstance(raw, dict):
        raise ValueError("Ожидается JSON-объект Jupyter Notebook")
    major = raw.get("nbformat")
    minor = raw.get("nbformat_minor")
    if type(major) is not int or major != nbformat.current_nbformat:
        raise ValueError(f"Поддерживается nbformat {nbformat.current_nbformat}.x")
    if type(minor) is not int or not 0 <= minor <= nbformat.current_nbformat_minor:
        raise ValueError("Неподдерживаемая младшая версия nbformat")

    # Проверяем исходный JSON: чтение и нормализация могут исправить ID и скрыть ошибки.
    error = next(iter_validate(raw, version=major, version_minor=minor), None)
    if error is not None:
        location = ".".join(map(str, error.absolute_path)) or "<корень>"
        raise ValueError(f"{location}: {error.message}")
    cells = raw["cells"]
    ids = set()
    for cell in cells:
        if "id" not in cell:
            continue
        cell_id = cell["id"]
        if cell_id in ids:
            raise ValueError(f"Повторяющийся ID ячейки: {cell_id}")
        ids.add(cell_id)
    result = {"status": "ok", "path": str(path), "nbformat": major,
              "nbformat_minor": minor, "cell_count": len(cells)}
    if inspect:
        result["metadata"] = raw["metadata"]
        result["cells"] = [
            {"index": index, "id": cell.get("id"), "type": cell["cell_type"],
             "source": cell["source"], "metadata": cell["metadata"]}
            for index, cell in enumerate(cells)
        ]
    return result


def validate_workspace(root: Path):
    directory = root / "notebooks"
    if not directory.is_dir() or directory.resolve() != directory:
        raise ValueError("Требуется локальный каталог notebooks/")
    reports = []
    for folder, directories, filenames in walk(directory):
        parent = Path(folder)
        directories[:] = [name for name in sorted(directories) if (parent / name).resolve() == parent / name]
        for name in sorted(filenames):
            path = parent / name
            if path.suffix.lower() != ".ipynb":
                continue
            try:
                if path.resolve() != path or not path.is_file():
                    raise ValueError("Ожидается обычный файл в notebooks/")
                reports.append(notebook_report(path))
            except (OSError, ValueError) as exc:
                reports.append({"status": "error", "path": str(path), "detail": str(exc)})
    return {"status": "error" if any(r["status"] == "error" for r in reports) else "ok",
            "notebooks": reports}
