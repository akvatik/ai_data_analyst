from concurrent.futures import ThreadPoolExecutor

import pytest

from ai_data_analyst.context import build_context
from ai_data_analyst.knowledge.registry import dumps, get_item, related, validate
from ai_data_analyst.retrieval import Filters, SQLiteSearch


def test_empty(root, registry):
    assert validate(root) == {"count": 0, "conflicts": []}
    with registry.snapshot() as db:
        assert build_context(db, "термин", Filters())["status"] == "not_found"
        assert get_item(db, "absent")["status"] == "not_found"


@pytest.mark.parametrize("kind,md", [("table", False), ("domain", True), ("skill", True),
                                     ("business-rule", True), ("business-rule", False)])
def test_formats(author, root, registry, kind, md):
    author(kind, "entry", md=md, body="confidentialmethod")
    assert validate(root)["count"] == 1
    with registry.snapshot() as db:
        item = get_item(db, "entry")
        assert item["card"]["version"] == "1.0.0"
        hits = SQLiteSearch(db).search("confidentialmethod", Filters())
        assert bool(hits) == (kind != "skill" and md)
        assert ("metadata" in item) == (kind != "skill")


@pytest.mark.parametrize("kwargs", [
    {"status": "current"}, {"version": "01.2.3"}, {"updated_at": "2021-01-01T00:00:00Z"},
    {"history": []}, {"primary_key": ["absent"]}, {"relations": [{"kind": "other", "target": "abc"}]},
    {"relations": [{"kind": "belongs_to", "target": "absent"}]},
    {"columns": []}, {"id": "../escape"}, {"description": ""}])
def test_invalid(author, root, kwargs):
    author("table", "entry", **kwargs)
    with pytest.raises(ValueError):
        validate(root)


@pytest.mark.parametrize("content", ["id: a\nid: b\n", "[", "---\nid: x\n", "[]"])
def test_malformed(author, root, content):
    path = author("domain", "bad") if "---" in content else author("table", "bad")
    path.write_text(content, "utf-8")
    with pytest.raises(ValueError):
        validate(root)


def test_atomic_duplicates_and_incremental(author, registry):
    path = author("table", "first")
    with registry.connect() as db:
        assert registry.sync(db)["indexed"] == 1
        assert registry.sync(db)["indexed"] == 0
        dup = path.with_name("copy.yaml")
        dup.write_bytes(path.read_bytes())
        with pytest.raises(ValueError, match="Повтор ID"):
            registry.sync(db)
        assert db.execute("SELECT COUNT(*) FROM search").fetchone()[0] == 1
        dup.unlink()
        author("table", "first", aliases=["revised"])
        assert registry.sync(db)["indexed"] == 1
        assert registry.sync(db, full=True)["indexed"] == 1
        path.rename(path.with_name("renamed.yaml"))
        assert registry.sync(db)["deleted"] == 1
        assert SQLiteSearch(db).search("revised", Filters())[0]["id"] == "first"
        path.with_name("renamed.yaml").unlink()
        assert registry.sync(db)["deleted"] == 1
        assert SQLiteSearch(db).search("revised", Filters()) == []


def test_snapshot_concurrency(author, registry):
    author("table", "first")
    def count(_):
        with registry.snapshot() as db:
            return db.execute("SELECT count(*) FROM search").fetchone()[0]
    with ThreadPoolExecutor(max_workers=4) as pool:
        assert list(pool.map(count, range(8))) == [1] * 8


def test_search_context_and_links(author, registry):
    author("table", "key", aliases=["термин"], tags=["словарь"], category="cat")
    author("business-rule", "rule", md=True, body="термин отдельныйтокен", relations=[
        dict(kind="uses_table", target="key", fields=["k"])])
    author("domain", "draft", status="draft", body="термин")
    with registry.snapshot() as db:
        search = SQLiteSearch(db).search
        assert [x["id"] for x in search("термин", Filters())] == ["key", "rule"]
        assert search("key", Filters(limit=1))[0]["id"] == "key"
        assert search("термин", Filters(kind="domain")) == []
        assert search("", Filters(status="draft"))[0]["id"] == "draft"
        assert search("", Filters(alias="термин", tag="словарь", category="cat"))[0]["id"] == "key"
        assert search("отдельныйтокен", Filters(domain="другая")) == []
        assert related(db, "key")[0]["origin"] == "rule"
        assert related(db, "rule")[0]["fields"] == ["k"]
        assert get_item(db, "draft")["status"] == "not_found"
        first = build_context(db, "отдельныйтокен", Filters())
        assert not first["items"] and first["related"][0]["card"]["id"] == "key"
        second = build_context(db, "отдельныйтокен", Filters(), ["key"])
        assert second["items"][0]["metadata"]["columns"]
        assert build_context(db, "отдельныйтокен", Filters(), ["draft"])["status"] == "selection_unavailable"
        for budget in (512, 650, 1024, 2000):
            small = build_context(db, "отдельныйтокен", Filters(), ["key"], budget)
            assert len(dumps(small).encode()) <= budget
        assert build_context(db, "неизвестный термин никому невероятный", Filters())["status"] == "not_found"


def test_invalid_links(author, root):
    author("table", "tbl")
    for rel in [dict(kind="belongs_to", target="tbl"), dict(kind="uses_table", target="tbl", fields=["x"])]:
        author("business-rule", "r", relations=[rel])
        with pytest.raises(ValueError):
            validate(root)


def test_conflicts_and_ambiguity(author, registry):
    for item in ("one", "two"):
        author("business-rule", item, metric="m", concept="c", definition=item,
               tags=["одинаково"], relations=[dict(kind="contradicts", target="two")] if item == "one" else [])
    with registry.snapshot() as db:
        c = build_context(db, "одинаково", Filters(), ["one"])
        assert c["status"] == "conflict" and not c["items"]
        assert {x["reason"] for x in c["conflicts"]} == {
            "active_variants", "metric_definition", "relation_mismatch", "contradicts"}
    author("domain", "a", aliases=["синоним"])
    author("domain", "b", aliases=["синоним"])
    with registry.snapshot() as db:
        assert build_context(db, "синоним", Filters())["status"] == "ambiguous"


def test_routing(author, registry):
    author("skill", "method", aliases=["расчёт метрики"])
    author("table", "tbl", aliases=["расчёт метрики"])
    with registry.snapshot() as db:
        result = build_context(db, "расчёт метрики", Filters())["route"]
        assert result["skills"] == ["method"] and result["data_sources"] == ["src"]
        assert result["domains"] == ["fixture"] and result["task_type"] == "calculation"
