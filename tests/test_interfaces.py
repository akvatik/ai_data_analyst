import asyncio
import json
import os
import shutil
import subprocess
import sys
from datetime import timedelta
from pathlib import Path

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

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
    asyncio.run(verify("metadata", {
        "list_catalog_tables": ({"catalog": "unknown"}, "code", "catalog_not_configured"),
        "search_catalog_tables": ({"catalog": "unknown", "text": "x"}, "code", "catalog_not_configured"),
        "get_table_schema": ({"catalog": "unknown", "table_id": "x"}, "code", "catalog_not_configured"),
        "get_catalog_overview": ({}, "catalogs", [])}))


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
