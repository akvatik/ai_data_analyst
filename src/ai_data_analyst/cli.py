import argparse
import importlib.metadata
import json
import sqlite3
import sys
import time
from pathlib import Path

from .config import project_root
from .knowledge.ingestion import mapping
from .knowledge.registry import Registry, get_item, overview, validate
from .models import MODELS
from .retrieval import Filters, SQLiteSearch


def doctor(root):
    from .data_sources import Sources
    from .mcp import data, knowledge, notebook
    from importlib.util import find_spec

    with Registry(root).snapshot() as db:
        data_config = Sources.model_validate(mapping((root / "config/sources.yaml").read_text("utf-8-sig")))
        oc = json.loads((root / "opencode.jsonc").read_text("utf-8-sig"))
        commands = {key: (root / spec["command"][0]).is_file() for key, spec in oc["mcp"].items()}
        return {"status": "ok" if all(commands.values()) else "error", "python": sys.version.split()[0],
                "packages": {p: importlib.metadata.version(p) for p in ("mcp", "nbformat", "pydantic", "sqlglot")},
                "sqlite": sqlite3.sqlite_version, "fts5": db.execute("SELECT count(*) FROM search").fetchone()[0],
                "catalog": overview(db), "mcp_launchers": commands,
                "configured_sources": list(data_config.sources), "nbclient": find_spec("nbclient") is not None}


def parser():
    cli = argparse.ArgumentParser(description="Администрирование платформы знаний")
    commands = cli.add_subparsers(dest="command", required=True)
    for name in ("validate", "status", "doctor"):
        commands.add_parser(name)
    index = commands.add_parser("reindex")
    index.add_argument("--full", action="store_true")
    watch = commands.add_parser("watch")
    watch.add_argument("--interval", type=float, default=3)
    listing = commands.add_parser("list")
    listing.add_argument("--query", default="")
    listing.add_argument("--type", dest="kind", choices=list(MODELS))
    for key in ("domain", "category", "alias", "tag"):
        listing.add_argument("--" + key)
    listing.add_argument("--limit", type=int, default=50)
    inspect = commands.add_parser("inspect")
    inspect.add_argument("id")
    for p in (listing, inspect):
        p.add_argument("--status", default="approved")
    run = commands.add_parser("execute-notebook")
    run.add_argument("input", type=Path)
    run.add_argument("output", type=Path)
    run.add_argument("--kernel", required=True)
    run.add_argument("--timeout", type=int, default=60)
    return cli


def emit(value):
    print(json.dumps(value, ensure_ascii=False, indent=2), flush=True)


def run(args):
    from .notebooks.runtime import execute
    if args.command == "execute-notebook":
        return execute(args.input, args.output, args.kernel, args.timeout)
    root = project_root()
    registry = Registry(root)
    if args.command == "validate":
        return validate(root)
    if args.command == "doctor":
        return doctor(root)
    if args.command == "reindex":
        with registry.connect() as db:
            return registry.sync(db, args.full)
    if args.command == "watch":
        if not 0.1 <= args.interval <= 3600:
            raise ValueError("Интервал должен быть в диапазоне 0.1–3600 секунд")
        while True:
            try:
                with registry.connect() as db:
                    stats = registry.sync(db)
                if stats["indexed"] or stats["deleted"]:
                    emit(stats)
            except (ValueError, OSError, sqlite3.Error) as exc:
                emit({"status": "error", "detail": str(exc)})
            time.sleep(args.interval)
    with registry.snapshot() as db:
        if args.command == "status":
            return overview(db)
        if args.command == "inspect":
            return get_item(db, args.id, Filters(status=args.status).status)
        filters = Filters.model_validate({k: v for k, v in vars(args).items() if k in Filters.model_fields})
        return {"items": SQLiteSearch(db).search(args.query, filters)}


def main():
    try:
        result = run(parser().parse_args())
        emit(result)
        return 0 if result.get("status", "ok") in {"ok", "executed"} else 1
    except KeyboardInterrupt:
        return 130
    except Exception as exc:
        emit({"status": "error", "detail": str(exc)})
        return 1


if __name__ == "__main__":
    sys.exit(main())
