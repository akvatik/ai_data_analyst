from contextlib import contextmanager

from ai_data_analyst import metadata_catalog
from ai_data_analyst.mcp import metadata


def test_catalog_adapter(root, monkeypatch):
    (root / "config/catalogs.yaml").write_text("catalogs:\n  technical:\n    adapter: fixture\n", "utf-8")
    summary = {"id": "object:42", "name": "temporary", "full_name": "fixture.temporary",
               "namespace": "fixture", "description": "Описание объекта"}
    schema = dict(summary, columns=[{"name": "key", "data_type": "bigint", "nullable": False}],
                  primary_key=["key"], partition_by=["key"],
                  foreign_keys=[{"target_table_id": "object:1", "columns": ["key"]}],
                  relations=[{"target_table_id": "object:1"}])

    class Adapter:
        @contextmanager
        def connect(self, config):
            assert config.adapter == "fixture"
            yield self

        def overview(self):
            return {"id": "catalog:42", "name": "Fixture", "namespaces": ["fixture"]}

        def list_tables(self, *, namespace, offset, limit):
            assert namespace == "fixture" and limit == 1
            return [summary] if offset == 0 else []

        def search_tables(self, *, text, namespace, offset, limit):
            return [summary] if text.casefold() in summary["description"].casefold() else []

        def table_schema(self, table_id):
            if table_id == summary["id"]:
                return schema

    class EntryPoint:
        def load(self):
            return Adapter

    def entries(group, name):
        assert (group, name) == ("ai_data_analyst.catalogs", "fixture")
        return [EntryPoint()]

    monkeypatch.setattr(metadata_catalog, "entry_points", entries)
    listing = metadata.list_catalog_tables("technical", "fixture", limit=1)
    assert listing["tables"] == [summary] and listing["next_offset"] == 1
    assert metadata.list_catalog_tables("technical", "fixture", offset=1, limit=1)["next_offset"] is None
    assert metadata.search_catalog_tables("technical", "оБъеКта")["tables"] == [summary]
    assert metadata.search_catalog_tables("technical", "незнакомое")["tables"] == []
    result = metadata.get_table_schema("technical", summary["id"])["table"]
    assert result["primary_key"] == result["partition_by"] == ["key"]
    assert result["columns"][0]["nullable"] is False
    assert result["foreign_keys"][0]["target_table_id"] == result["relations"][0]["target_table_id"]
    assert metadata.get_table_schema("technical", "unknown")["code"] == "table_not_found"
    assert metadata.get_catalog_overview()["catalogs"] == [
        {"catalog": "technical", "id": "catalog:42", "name": "Fixture", "namespaces": ["fixture"]}]

    schema["columns"][0]["profile"] = None
    assert metadata.get_table_schema("technical", summary["id"]) == {
        "status": "error", "catalog": "technical", "code": "invalid_catalog_response"}
    summary["sample"] = None
    assert metadata.list_catalog_tables("technical", "fixture", limit=1)["code"] == "invalid_catalog_response"
    monkeypatch.setattr(metadata_catalog, "entry_points", lambda **kwargs: [])
    assert metadata.get_catalog_overview("technical")["code"] == "adapter_unavailable"
    assert metadata.get_catalog_overview()["status"] == "error"
