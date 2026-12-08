from contextlib import AbstractContextManager, contextmanager
from importlib.metadata import entry_points
from pathlib import Path
from typing import Protocol

from pydantic import ConfigDict, StrictBool, ValidationError

from .knowledge.ingestion import mapping
from .models import Id, Model, Text


class CatalogConfig(Model):
    adapter: Id
    connection_env: Text | None = None


class Catalogs(Model):
    catalogs: dict[Id, CatalogConfig]


class Metadata(Model):
    model_config = ConfigDict(extra="forbid", revalidate_instances="always")


class CatalogInfo(Metadata):
    id: Text
    name: Text
    namespaces: list[Text]


class TableSummary(Metadata):
    id: Text
    name: Text
    full_name: Text
    namespace: Text
    description: str | None = None


class ColumnSchema(Metadata):
    name: Text
    data_type: Text
    description: str | None = None
    nullable: StrictBool | None = None


class StructuralRelation(Metadata):
    target_table_id: Text
    target_full_name: Text | None = None
    columns: list[Text] | None = None
    target_columns: list[Text] | None = None


class TableSchema(TableSummary):
    columns: list[ColumnSchema]
    primary_key: list[Text] | None = None
    foreign_keys: list[StructuralRelation] | None = None
    partition_by: list[Text] | None = None
    relations: list[StructuralRelation] | None = None


class CatalogConnection(Protocol):
    def overview(self) -> CatalogInfo: ...

    def list_tables(self, *, namespace: str | None, offset: int, limit: int) -> list[TableSummary]: ...

    def search_tables(self, *, text: str, namespace: str | None, offset: int, limit: int) -> list[TableSummary]: ...

    def table_schema(self, table_id: str) -> TableSchema | None: ...


class CatalogAdapter(Protocol):
    def connect(self, config: CatalogConfig) -> AbstractContextManager[CatalogConnection]: ...


def load_catalogs(root: Path) -> Catalogs:
    path = root / "config/catalogs.yaml"
    return Catalogs.model_validate(mapping(path.read_text(encoding="utf-8-sig")))


class CatalogError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@contextmanager
def connect(configs: Catalogs, catalog: str):
    config = configs.catalogs.get(catalog)
    if config is None:
        raise CatalogError("catalog_not_configured")
    try:
        plugins = entry_points(group="ai_data_analyst.catalogs", name=config.adapter)
        if len(plugins) != 1:
            raise CatalogError("adapter_unavailable")
        adapter: CatalogAdapter = next(iter(plugins)).load()()
        with adapter.connect(config) as connection:
            yield connection
    except CatalogError:
        raise
    except ValidationError:
        raise CatalogError("invalid_catalog_response") from None
    except Exception:
        # Ответы каталога и исключения адаптеров могут содержать конфиденциальные данные.
        raise CatalogError("catalog_error") from None
