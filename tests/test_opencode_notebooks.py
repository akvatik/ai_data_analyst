import json
import os
import shutil
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

import pytest

from ai_data_analyst.notebooks.validation import notebook_report
from conftest import PROJECT


def test_native_notebook_tools(root, author):
    binary = os.environ.get("OPENCODE_TEST_BIN") or shutil.which("opencode")
    if not binary or os.name != "nt":
        pytest.skip("Требуется Windows и OPENCODE_TEST_BIN")
    subprocess.run(["git", "init", "-q"], cwd=root, check=True, capture_output=True)
    shutil.copyfile(PROJECT / ".gitignore", root / ".gitignore")
    author("skill", "temporary-fixture-method", body="Native fixture marker")
    (root / "notebooks").mkdir()
    (root / "state").mkdir()
    (root / "state/marker.txt").write_text("private state", "utf-8")
    (root / "src").mkdir()
    source = root / "src/marker.py"
    source.write_text("# protected", "utf-8")
    for launcher in ("analyst", "knowledge-mcp", "metadata-mcp"):
        target = root / ".venv/Scripts" / f"{launcher}.exe"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(Path(sys.executable).with_name(target.name), target)
    config = json.loads((PROJECT / "opencode.jsonc").read_text("utf-8"))
    config["snapshot"] = False
    path = root / "notebooks/work.ipynb"
    initial = {"nbformat": 4, "nbformat_minor": 5, "metadata": {"custom": "kept"},
               "cells": [{"cell_type": "markdown", "id": "header", "metadata": {}, "source": "# Header"},
                         {"cell_type": "markdown", "id": "other", "metadata": {}, "source": "Keep"}]}
    actions = iter([
        ("skill", {"name": "temporary-fixture-method"}),
        ("knowledge_get_catalog_overview", {}),
        ("metadata_get_catalog_overview", {}),
        ("write", {"filePath": str(path), "content": json.dumps(initial, indent=2)}),
        ("read", {"filePath": str(root / "notebooks")}),
        ("read", {"filePath": str(path)}),
        ("edit", {"filePath": str(path), "oldString": "# Header", "newString": "# Revised"}),
        ("bash", {"command": "./.venv/Scripts/analyst.exe notebook validate notebooks", "description": "Validate notebooks"}),
        ("read", {"filePath": str(root / "state/marker.txt")}),
        ("read", {"filePath": str(root / "knowledge/tables")}),
        ("edit", {"filePath": str(source), "oldString": "# protected", "newString": "# changed"}),
        ("write", {"filePath": str(root / "notebooks/out.txt"), "content": "blocked"}),
        ("bash", {"command": "echo forbidden", "description": "Attempt disallowed shell command"}),
    ])
    exposed = set()

    class Provider(BaseHTTPRequestHandler):
        def do_POST(self):
            request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            exposed.update(tool["function"]["name"] for tool in request.get("tools", []))
            action = next(actions, None) if request.get("tools") else None
            if action is None:
                chunks = [({"role": "assistant", "content": "Done"}, None), ({}, "stop")]
            else:
                name, arguments = action
                chunks = [({"role": "assistant", "tool_calls": [
                    {"index": 0, "id": "call_" + name + "_" + str(len(request["messages"])),
                     "type": "function", "function": {"name": name, "arguments": json.dumps(arguments)}}]}, None),
                          ({}, "tool_calls")]
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            for delta, reason in chunks:
                chunk = {"id": "fixture", "object": "chat.completion.chunk", "model": "fixture", "created": 1,
                         "choices": [{"index": 0, "delta": delta, "finish_reason": reason}]}
                self.wfile.write(("data: " + json.dumps(chunk) + "\n\n").encode())
            self.wfile.write(b"data: [DONE]\n\n")

        def log_message(self, *_):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Provider) as server:
        config["provider"] = {"fixture": {
            "npm": "@ai-sdk/openai-compatible", "name": "Local mock",
            "options": {"baseURL": f"http://127.0.0.1:{server.server_port}/v1", "apiKey": "fixture"},
            "models": {"fixture": {"name": "Fixture", "tool_call": True,
                                   "limit": {"context": 100000, "output": 2000}}}}}
        (root / "opencode.jsonc").write_text(json.dumps(config), "utf-8")
        env = dict(os.environ, OPENCODE_DISABLE_AUTOUPDATE="1", OPENCODE_DISABLE_MODELS_FETCH="1",
                   OPENCODE_DISABLE_LSP_DOWNLOAD="1")
        for xdg in ("DATA", "CONFIG", "STATE", "CACHE"):
            env["XDG_" + xdg + "_HOME"] = str(root.parent / ("xdg-" + xdg.lower()))
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            completed = subprocess.run(
                [binary, "run", "--model", "fixture/fixture", "--agent", "build", "--format", "json", "Fixture"],
                cwd=root, env=env, encoding="utf-8", errors="replace", timeout=60, capture_output=True)
        finally:
            server.shutdown()
            worker.join()

    assert completed.returncode == 0, completed.stderr
    events = [json.loads(line) for line in completed.stdout.splitlines() if line.startswith("{")]
    tools = [(event["part"]["tool"], event["part"]["state"]) for event in events if event["type"] == "tool_use"]
    expected = ["skill", "knowledge_get_catalog_overview", "metadata_get_catalog_overview",
                "write", "read", "read", "edit", "bash", "read", "read", "edit", "write", "bash"]
    if [name for name, _ in tools] != expected:
        pytest.fail("\n".join([str(sorted(exposed)), *[
            f"{name}: {state['status']} {state.get('error', '')}" for name, state in tools],
            completed.stderr]), pytrace=False)
    assert [state["status"] for _, state in tools] == ["completed"] * 8 + ["error"] * 5, tools
    assert "Native fixture marker" in tools[0][1]["output"]
    assert "work.ipynb" in tools[4][1]["output"] and "# Header" in tools[5][1]["output"]
    assert '"cell_count": 2' in tools[7][1]["output"]
    assert {"grep", "glob"}.isdisjoint(exposed)
    report = notebook_report(path, inspect=True)
    assert [c["source"] for c in report["cells"]] == ["# Revised", "Keep"]
    assert [c["id"] for c in report["cells"]] == ["header", "other"]
    assert report["metadata"] == initial["metadata"]
    assert source.read_text("utf-8") == "# protected" and not (root / "notebooks/out.txt").exists()
