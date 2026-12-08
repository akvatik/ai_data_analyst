import json
import subprocess
import sys

import nbformat
import pytest

from ai_data_analyst.notebooks.validation import notebook_report, validate_workspace


def make_notebook():
    return nbformat.v4.new_notebook(
        metadata={"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
                  "language_info": {"name": "python"}, "custom": {"kept": True}},
        cells=[nbformat.v4.new_markdown_cell("# Header", id="header"),
               nbformat.v4.new_code_cell("raise RuntimeError('never run')", id="analysis"),
               nbformat.v4.new_raw_cell("Notes", id="notes")])


@pytest.mark.parametrize("command", ["validate", "inspect"])
def test_notebook_cli(tmp_path, command):
    path = tmp_path / "fixture.ipynb"
    nbformat.write(make_notebook(), path)
    original = path.read_bytes()
    result = subprocess.run([sys.executable, "-m", "ai_data_analyst.cli", "notebook", command, str(path)],
                            capture_output=True, encoding="utf-8", check=True)
    report = json.loads(result.stdout)
    assert report["status"] == "ok" and report["cell_count"] == 3
    if command == "inspect":
        assert [(c["id"], c["type"]) for c in report["cells"]] == [
            ("header", "markdown"), ("analysis", "code"), ("notes", "raw")]
        assert report["metadata"] == make_notebook().metadata
    assert path.read_bytes() == original


@pytest.mark.parametrize("case", ["duplicate", "missing-id", "invalid-type", "invalid-content",
                                  "invalid-minor", "invalid-major", "invalid-metadata"])
def test_invalid_notebook(tmp_path, case):
    nb = make_notebook()
    if case == "duplicate":
        nb.cells[1].id = "header"
    elif case == "missing-id":
        del nb.cells[0]["id"]
    elif case == "invalid-type":
        nb.cells[0].cell_type = "other"
    elif case == "invalid-content":
        nb.cells[0].source = [1]
    elif case == "invalid-minor":
        nb.nbformat_minor = 99
    elif case == "invalid-major":
        nb.nbformat = 99
    else:
        del nb.metadata.kernelspec["display_name"]
    path = tmp_path / "broken.ipynb"
    original = json.dumps(nb)
    path.write_text(original, "utf-8")
    with pytest.raises(ValueError):
        notebook_report(path)
    assert path.read_text("utf-8") == original


def test_legacy_and_directory(root):
    path = root / "notebooks" / "nested" / "legacy.ipynb"
    path.parent.mkdir(parents=True)
    old = make_notebook()
    old.nbformat_minor = 4
    for cell in old.cells:
        del cell["id"]
    path.write_text(json.dumps(old), "utf-8")
    assert notebook_report(path, inspect=True)["cells"][0]["id"] is None
    invalid = path.with_name("broken.ipynb")
    invalid.write_text('{ "cells": [], "cells": [] }', "utf-8")
    report = validate_workspace(root)
    assert report["status"] == "error"
    assert [(entry["status"]) for entry in report["notebooks"]] == ["error", "ok"]
