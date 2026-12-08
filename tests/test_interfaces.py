import asyncio
import json
import os
import shutil
import subprocess
import sys
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path

import pytest
import yaml
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from ai_data_analyst.data_sources import dispatch
from ai_data_analyst.notebooks.data import query
from conftest import PROJECT


def test_cli(root, author):
    def invoke(*args):
        p = subprocess.run([sys.executable, "-m", "ai_data_analyst.cli", *args],
                           capture_output=True, encoding="utf-8", env=dict(os.environ, PYTHONIOENCODING="utf-8"))
        return p.returncode, json.loads(p.stdout)
    assert invoke("validate") == (0, {"count": 0, "conflicts": []})
    author("table", "t")
    assert invoke("reindex", "--full")[1]["indexed"] == 1
    assert invoke("status")[1]["count"] == 1
    assert invoke("inspect", "t")[1]["metadata"]["data_source"] == "src"
    assert invoke("list", "--type", "table", "--limit", "1")[1]["items"][0]["id"] == "t"
    assert invoke("inspect", "unknown")[0] == 1
    assert invoke("list", "--limit", "0")[0] == 1


def test_stdio(root):
    async def verify(server, calls):
        executable = Path(sys.executable).with_name(server + "-mcp" + (".exe" if os.name == "nt" else ""))
        options = StdioServerParameters(command=str(executable), env=dict(os.environ, AI_ANALYST_ROOT=str(root)))
        async with stdio_client(options) as (read, write), ClientSession(
            read, write, read_timeout_seconds=timedelta(seconds=15)
        ) as session:
            await session.initialize()
            assert {t.name for t in (await session.list_tools()).tools} == set(calls)
            for name, (args, field, expected) in calls.items():
                result = await session.call_tool(name, arguments=args)
                assert not result.isError, result.content
                assert result.structuredContent[field] == expected
    asyncio.run(verify("knowledge", {
        "search_knowledge": ({"query": "abc"}, "items", []),
        "get_knowledge_item": ({"item_id": "x"}, "status", "not_found"),
        "get_related_knowledge": ({"item_id": "x"}, "items", []),
        "find_relevant_skills": ({"task": "abc"}, "items", []),
        "list_knowledge_domains": ({}, "domains", []),
        "get_catalog_overview": ({}, "count", 0),
        "retrieve_context": ({"task": "abc"}, "status", "not_found")}))
    asyncio.run(verify("data", {
        "get_source_metadata": ({"source": "unknown"}, "code", "source_not_configured"),
        "get_table_schema": ({"source": "unknown", "table": "x"}, "code", "source_not_configured"),
        "execute_approved_query": ({"source": "unknown", "query_id": "x"}, "code", "source_not_configured")}))
    asyncio.run(verify("notebook", {"build_notebook": ({
        "name": "temporary.ipynb", "plan": {"task": "Проверка формата", "cells": [
            {"id": "cell", "source": "Проверка", "kind": "markdown"}]}, "knowledge": []},
        "status", "validated")}))


def test_source_contract(root):
    class Stub:
        @contextmanager
        def connect(self, cfg):
            yield self

        def metadata(self):
            return {}

        def schema(self, table):
            return {"name": table}

        def query(self, sql, *, max_rows, timeout_seconds):
            assert sql == "SELECT k FROM t"
            assert max_rows == 1 and timeout_seconds == 2
            return []

    cfg = dict(adapter="stub", connection_env="FIXTURE", dialect="postgres", tables=["t"],
               queries={"ok": "SELECT k FROM t", "multiple": "SELECT k FROM t; SELECT k FROM t",
                        "write": "DELETE FROM t", "unknown": "SELECT k FROM other"},
               max_rows=1, timeout_seconds=2, allow_metadata=True)
    (root / "config/sources.yaml").write_text(yaml.safe_dump({"sources": {"s": cfg}}), "utf-8")

    def call(action, name=""):
        return dispatch(root, "s", action, name, {"stub": Stub()})

    assert call("schema", "other")["code"] == "access_denied"
    assert call("metadata")["status"] == "ok" and call("schema", "t")["result"]["name"] == "t"
    assert call("query", "ok")["result"] == []
    assert call("query", "bad")["code"] == "query_not_allowed"
    for key in ["multiple", "write", "unknown"]:
        assert call("query", key)["status"] == "error"
    assert dispatch(root, "s", "query", "ok")["code"] == "adapter_unavailable"
    with pytest.raises(RuntimeError, match="source_not_configured"):
        query("absent", "missing")


def test_watch_recovers_from_invalid_edit(root, author, monkeypatch):
    from ai_data_analyst import cli
    from ai_data_analyst.knowledge.registry import Registry

    path = author("table", "watched")
    ticks = iter(["break", "repair", "finish"])
    def tick(_):
        stage = next(ticks)
        if stage == "break":
            path.write_text("[", "utf-8")
        elif stage == "repair":
            author("table", "watched", tags=["исправлено"])
        else:
            raise KeyboardInterrupt
    monkeypatch.setattr(cli.time, "sleep", tick)
    with pytest.raises(KeyboardInterrupt):
        cli.run(cli.parser().parse_args(["watch"]))
    with Registry(root).connect() as db:
        assert json.loads(db.execute("SELECT card FROM items").fetchone()[0])["tags"] == ["исправлено"]


def test_native_skill_discovery(root, author):
    binary = os.environ.get("OPENCODE_TEST_BIN") or shutil.which("opencode")
    if not binary:
        pytest.skip("Для проверки нативного обнаружения укажите OPENCODE_TEST_BIN")
    path = author("skill", "temporary-fixture-method", body="Native fixture marker")
    shutil.copyfile(PROJECT / "opencode.jsonc", root / "opencode.jsonc")
    env = dict(os.environ, OPENCODE_DISABLE_AUTOUPDATE="1")
    for xdg in ("DATA", "CONFIG", "STATE", "CACHE"):
        env["XDG_" + xdg + "_HOME"] = str(root / xdg.lower())
    p = subprocess.run([binary, "debug", "skill"], cwd=root, env=env, encoding="utf-8",
                       errors="replace", capture_output=True, timeout=60, check=True)
    skills = json.loads(p.stdout)
    assert any(s["name"] == path.parent.name and "Native fixture marker" in s["content"] for s in skills)
