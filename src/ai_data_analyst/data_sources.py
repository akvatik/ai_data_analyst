from contextlib import AbstractContextManager
from importlib.metadata import entry_points
from pathlib import Path
from typing import Protocol

import sqlglot
from pydantic import Field
from sqlglot import exp
from sqlglot.errors import SqlglotError

from .knowledge.ingestion import mapping
from .models import Id, Model, Text


class SourceConfig(Model):
    adapter: Id
    connection_env: str
    dialect: str
    allow_metadata: bool = False
    tables: list[Text] = []
    queries: dict[Id, Text] = {}
    max_rows: int = Field(default=100, ge=1, le=10000)
    timeout_seconds: int = Field(default=30, ge=1, le=300)


class Sources(Model):
    sources: dict[Id, SourceConfig]


class Connection(Protocol):
    def metadata(self) -> dict: ...
    def schema(self, table: str) -> dict: ...
    def query(self, sql: str, *, max_rows: int, timeout_seconds: int) -> list[dict]: ...


class Adapter(Protocol):
    def connect(self, config: SourceConfig) -> AbstractContextManager[Connection]: ...


def checked_sql(sql, config):
    try:
        expressions = sqlglot.parse(sql, read=config.dialect)
    except (SqlglotError, ValueError) as exc:
        raise ValueError("Неверный SQL или диалект") from exc
    if len(expressions) != 1 or not isinstance(expressions[0], exp.Query):
        raise ValueError("Требуется один разрешённый SELECT")
    tree = expressions[0]
    if any(isinstance(n, (exp.DDL, exp.DML, exp.Into, exp.Command, exp.Lock)) for n in tree.walk()):
        raise ValueError("Операция запрещена")
    allowed = set(config.tables)
    for table in tree.find_all(exp.Table):
        if not isinstance(table.this, exp.Identifier) or ".".join(p.name for p in table.parts) not in allowed:
            raise ValueError("Таблица не разрешена")
    return sql


def dispatch(root: Path, source: str, action: str, target="", adapters=None):
    config_file = root / "config/sources.yaml"
    try:
        configs = Sources.model_validate(mapping(config_file.read_text(encoding="utf-8-sig")))
        cfg = configs.sources.get(source)
        if cfg is None:
            return {"status": "error", "code": "source_not_configured", "source": source}
        if action in ("metadata", "schema") and not cfg.allow_metadata:
            return {"status": "error", "code": "access_denied"}
        if action == "schema" and target not in cfg.tables:
            return {"status": "error", "code": "access_denied"}
        if action == "query":
            if target not in cfg.queries:
                return {"status": "error", "code": "query_not_allowed"}
            sql = checked_sql(cfg.queries[target], cfg)
        if adapters is None:
            plugins = entry_points(group="ai_data_analyst.sources", name=cfg.adapter)
            if len(plugins) != 1:
                return {"status": "error", "code": "adapter_unavailable", "adapter": cfg.adapter}
            adapter = next(iter(plugins)).load()()
        else:
            adapter = adapters[cfg.adapter]
        with adapter.connect(cfg) as conn:
            if action == "metadata":
                value = conn.metadata()
            elif action == "schema":
                value = conn.schema(target)
            elif action == "query":
                value = conn.query(sql, max_rows=cfg.max_rows, timeout_seconds=cfg.timeout_seconds)
                if len(value) > cfg.max_rows:
                    raise ValueError("Адаптер превысил лимит строк")
            else:
                raise ValueError("Неизвестная операция")
        return {"status": "ok", "source": source, "result": value}
    except Exception as exc:
        # Драйверы могут включать DSN и параметры запроса в текст исключения.
        return {"status": "error", "code": "source_error", "error_type": type(exc).__name__}
