import nbformat
import pytest

from ai_data_analyst.mcp.notebook import Reference, build_notebook
from ai_data_analyst.notebooks.builder import Cell, Plan, assemble, save
from ai_data_analyst.notebooks.runtime import execute


def make_plan():
    return Plan(task="Временная проверка", cells=[
        Cell(id="explain", kind="markdown", source="# Проверка"),
        Cell(id="setup", kind="python", source="value = 2"),
        Cell(id="verify", kind="check", source="assert value == 2")])


def test_build_template_and_provenance(root, author):
    skill_path = author("skill", "method")
    path = skill_path.parent / "templates/base.ipynb"
    path.parent.mkdir()
    original = nbformat.v4.new_notebook(metadata={"custom": {"nested": True}}, cells=[
        nbformat.v4.new_code_cell("pass", id="setup", metadata={"tags": ["preserve"]}, execution_count=1),
        nbformat.v4.new_markdown_cell("end", id="end")])
    nbformat.write(original, path)
    plan = make_plan()
    plan.cells[0].before = "setup"
    plan.cells[2].before = "end"
    ref = Reference(id="method", version="1.0.0")
    result = build_notebook("test.ipynb", plan, [ref], "method", "base.ipynb")
    output = root / result["path"]
    first = output.read_bytes()
    nb = nbformat.read(output, as_version=4)
    nbformat.validate(nb)
    assert [c.id for c in nb.cells] == ["explain", "setup", "verify", "end"]
    assert nb.cells[1].metadata.tags == ["preserve"]
    assert nb.cells[1].execution_count is None and not nb.cells[1].outputs
    assert nb.metadata.custom.nested
    assert nb.metadata.ai_data_analyst.knowledge[0].version == "1.0.0"
    build_notebook("test.ipynb", plan, [ref], "method", "base.ipynb")
    assert output.read_bytes() == first
    with pytest.raises(ValueError, match="Версия"):
        build_notebook("test.ipynb", plan, [Reference(id="method", version="2.0.0")])
    with pytest.raises(ValueError, match="выбранному"):
        build_notebook("test.ipynb", plan, [], "method", "base.ipynb")
    with pytest.raises(ValueError, match="Имя занято"):
        build_notebook("test.ipynb", make_plan(), [])
    assert output.read_bytes() == first
    assert nbformat.read(path, as_version=4) == original


@pytest.mark.parametrize("name", ["../outside.ipynb", "out.py", "C:/file.ipynb", "x:secret.ipynb"])
def test_name_boundary(root, name):
    with pytest.raises(ValueError):
        build_notebook(name, make_plan(), [])


def test_missing_kernel(root):
    p = root / "generated.ipynb"
    save(assemble(make_plan(), []), p)
    status = execute(p, root / "executed.ipynb", "unconfigured-fixture", 5)["status"]
    assert status in {"kernel_unavailable", "runtime_unavailable"}
    assert p.is_file() and not (root / "executed.ipynb").exists()


def test_legacy_template(root):
    template = nbformat.v4.new_notebook(cells=[nbformat.v4.new_markdown_cell("Текст")])
    template.nbformat_minor = 4
    del template.cells[0]["id"]
    first = assemble(make_plan(), [], template)
    assert first.cells[0].id == "template-0"
    assert first == assemble(make_plan(), [], template)
    assert "id" not in template.cells[0]


def test_catalog_to_notebook(root, author):
    from ai_data_analyst.mcp.knowledge import retrieve_context
    from ai_data_analyst.retrieval import Filters

    author("table", "tbl")
    author("business-rule", "rule", relations=[dict(kind="uses_table", target="tbl", fields=["k"])])
    author("skill", "method", aliases=["маркер"], relations=[
        dict(kind="uses_rule", target="rule"), dict(kind="uses_table", target="tbl")])
    task = "маркер"
    cards = retrieve_context(task, Filters())
    assert cards["route"]["skills"] == ["method"] and cards["route"]["data_sources"] == ["src"]
    chosen = [cards["cards"][0]["id"], *[edge["card"]["id"] for edge in cards["related"]]]
    context = retrieve_context(task, Filters(), chosen)
    assert context["status"] == "ok" and len(context["items"]) == 3
    refs = [Reference(id=item["card"]["id"], version=item["card"]["version"]) for item in context["items"]]
    result = build_notebook("pipeline.ipynb", make_plan(), refs)
    nb = nbformat.read(root / result["path"], as_version=4)
    assert {k.id for k in nb.metadata.ai_data_analyst.knowledge} == {"method", "rule", "tbl"}
    assert result["executed"] is False


def test_runtime(root, monkeypatch):
    pytest.importorskip("ipykernel")
    monkeypatch.setenv("JUPYTER_RUNTIME_DIR", str(root / "runtime"))
    monkeypatch.setenv("IPYTHONDIR", str(root / "ipython"))
    p, out = root / "input.ipynb", root / "out.ipynb"
    plan = make_plan()
    save(assemble(plan, []), p)
    result = execute(p, out, "python3", 30)
    assert result["status"] == "executed", result
    assert nbformat.read(out, as_version=4).cells[-1].execution_count == 2
    assert nbformat.read(p, as_version=4).cells[-1].execution_count is None
    plan.cells[-1].source = "assert False"
    save(assemble(plan, []), p, overwrite=True)
    failed = root / "failed.ipynb"
    assert execute(p, failed, "python3", 30)["status"] == "execution_failed"
    assert not failed.exists()
