import json
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

import yaml

from ai_data_analyst.models import MODELS
from .ingestion import CatalogError, discover
from .validation import conflicts, validate_graph


DDL = """
CREATE TABLE IF NOT EXISTS items(
 id TEXT PRIMARY KEY, path TEXT UNIQUE NOT NULL, digest TEXT NOT NULL,
 type TEXT NOT NULL, domain TEXT NOT NULL, status TEXT NOT NULL, category TEXT,
 card TEXT NOT NULL, metadata TEXT NOT NULL, body TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS item_filter ON items(status,type,domain);
CREATE TABLE IF NOT EXISTS edges(origin TEXT, kind TEXT, target TEXT, fields TEXT,
 PRIMARY KEY(origin,kind,target));
CREATE INDEX IF NOT EXISTS incoming ON edges(target);
CREATE TABLE IF NOT EXISTS conflicts(reason TEXT, a TEXT, b TEXT, PRIMARY KEY(reason,a,b));
CREATE VIRTUAL TABLE IF NOT EXISTS search USING fts5(id, heading, keywords, content,
 tokenize='unicode61');
"""


def dumps(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def parse(source):
    try:
        return source.parse()
    except (ValueError, TypeError, yaml.YAMLError) as exc:
        raise CatalogError(f"{source.path}: {exc}") from exc


def add_unique(items, item):
    if item.id in items:
        raise CatalogError(f"Повтор ID {item.id}")
    items[item.id] = item


def validate(root):
    items = {}
    for source in discover(root):
        item, _ = parse(source)
        add_unique(items, item)
    validate_graph(items)
    return {"count": len(items), "conflicts": conflicts(items)}


def content_strings(value):
    if isinstance(value, dict):
        for v in value.values():
            yield from content_strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from content_strings(v)
    elif isinstance(value, str):
        yield value


def insert(db, source, item, body):
    meta = item.model_dump(mode="json")
    keys = ("id", "type", "domain", "name", "description", "tags", "aliases", "status",
            "version", "source", "category", "applicability")
    card = {k: meta[k] for k in keys}
    card["path"] = source.path
    if item.type == "table":
        card["data_source"] = item.data_source
    db.execute("INSERT INTO items VALUES(?,?,?,?,?,?,?,?,?,?)",
               (item.id, source.path, source.digest, item.type, item.domain, item.status,
                item.category, dumps(card), dumps(meta), body))
    db.executemany("INSERT INTO edges VALUES(?,?,?,?)", [
        (item.id, r.kind, r.target, dumps(r.fields)) for r in item.relations])
    keywords = [item.domain, item.category or "", *item.tags, *item.aliases, *item.applicability]
    details = {k: v for k, v in meta.items() if k not in keys and k not in {
        "history", "created_at", "updated_at", "relations"}}
    db.execute("INSERT INTO search VALUES(?,?,?,?)", (item.id, item.name + " " + item.description,
               " ".join(keywords), " ".join([*content_strings(details), body])))


class Registry:
    def __init__(self, root: Path):
        self.root = root.resolve()
        self.path = self.root / "state/registry.sqlite3"

    @contextmanager
    def connect(self):
        self.path.parent.mkdir(exist_ok=True)
        with closing(sqlite3.connect(self.path, timeout=30)) as db:
            db.row_factory = sqlite3.Row
            db.executescript(DDL)
            yield db

    def sync(self, db, full=False):
        db.execute("BEGIN IMMEDIATE")
        try:
            result = self._update(db, full)
            db.commit()
            return result
        except BaseException:
            db.rollback()
            raise

    def _update(self, db, full):
        previous = {r["path"]: r for r in db.execute("SELECT id,path,digest FROM items")}
        keep = set()
        changed = []
        for source in discover(self.root):
            old = previous.get(source.path)
            if not full and old and old["digest"] == source.digest:
                keep.add(source.path)
            else:
                changed.append((source, *parse(source)))
        removed = set(previous) - keep
        if changed or removed or full:
            for path in removed:
                item_id = previous[path]["id"]
                db.execute("DELETE FROM search WHERE id=?", (item_id,))
                db.execute("DELETE FROM edges WHERE origin=?", (item_id,))
                db.execute("DELETE FROM items WHERE id=?", (item_id,))
            items = {r["id"]: MODELS[r["type"]].model_validate_json(r["metadata"])
                     for r in db.execute("SELECT id,type,metadata FROM items")}
            for source, item, body in changed:
                add_unique(items, item)
                insert(db, source, item, body)
            validate_graph(items)
            db.execute("DELETE FROM conflicts")
            db.executemany("INSERT INTO conflicts VALUES(?,?,?)", conflicts(items))
        return {"count": len(keep) + len(changed), "indexed": len(changed),
                "deleted": len(removed - {s.path for s, _, _ in changed})}

    @contextmanager
    def snapshot(self):
        with self.connect() as db:
            self.sync(db)
            db.execute("BEGIN")
            yield db


def issues(db, item_id):
    return [dict(row) for row in db.execute(
        "SELECT * FROM conflicts WHERE a=? OR b=? ORDER BY reason,a,b", (item_id, item_id))]


def get_item(db, item_id, status="approved"):
    row = db.execute("SELECT card,metadata,body FROM items WHERE id=? AND status=?", (item_id, status)).fetchone()
    if not row:
        return {"status": "not_found", "id": item_id}
    card = json.loads(row["card"])
    result = {"status": "ok", "card": card, "conflicts": issues(db, item_id)}
    if card["type"] != "skill":
        result.update(metadata=json.loads(row["metadata"]), body=row["body"])
    return result


def related(db, item_id, status="approved", kind=None, domain=None, limit=10):
    sql = """
    SELECT i.card,e.kind,e.fields,e.origin,e.target FROM edges e
    JOIN items base ON base.id=? AND base.status=?
    JOIN items i ON i.id=CASE WHEN base.id=e.origin THEN e.target ELSE e.origin END
    WHERE (base.id=e.origin OR base.id=e.target) AND i.status=?
    AND (? IS NULL OR i.type=?) AND (? IS NULL OR i.domain=?)
    ORDER BY i.id,e.kind LIMIT ?
    """
    return [{"card": json.loads(r["card"]), "relation": r["kind"], "fields": json.loads(r["fields"]),
             "origin": r["origin"], "target": r["target"]} for r in db.execute(
        sql, (item_id, status, status, kind, kind, domain, domain, min(50, max(1, limit))))]


def overview(db):
    counts = [dict(r) for r in db.execute(
        "SELECT type,status,count(*) AS count FROM items GROUP BY type,status ORDER BY type,status")]
    return {"count": sum(r["count"] for r in counts), "groups": counts,
            "conflicts": db.execute("SELECT count(*) FROM conflicts").fetchone()[0]}
