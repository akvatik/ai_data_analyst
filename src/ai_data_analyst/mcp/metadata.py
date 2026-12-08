from typing import Annotated

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from ai_data_analyst.config import project_root
from ai_data_analyst.metadata_catalog import (
    CatalogError, CatalogInfo, TableSchema, TableSummary, connect, load_catalogs,
)
from ai_data_analyst.models import Id, Text

server = FastMCP("metadata")
Limit = Annotated[int, Field(ge=1, le=100)]
Offset = Annotated[int, Field(ge=0)]
SearchText = Annotated[Text, Field(max_length=1024)]


def error(code, catalog=None):
    return {"status": "error", "catalog": catalog, "code": code}


def configs():
    try:
        return load_catalogs(project_root())
    except Exception:
        raise CatalogError("catalog_configuration_error") from None


def table_page(catalog, namespace, offset, limit, text=None):
    try:
        with connect(configs(), catalog) as connection:
            args = {"namespace": namespace, "offset": offset, "limit": limit}
            page = connection.list_tables(**args) if text is None else connection.search_tables(text=text, **args)
            if not isinstance(page, list) or len(page) > limit:
                raise CatalogError("invalid_catalog_response")
            tables = [TableSummary.model_validate(item).model_dump(mode="json") for item in page]
        return {"status": "ok", "catalog": catalog, "tables": tables, "offset": offset,
                "limit": limit, "next_offset": offset + limit if len(tables) == limit else None}
    except CatalogError as exc:
        return error(exc.code, catalog)


@server.tool()
def list_catalog_tables(catalog: Id, namespace: Text | None = None, offset: Offset = 0,
                        limit: Limit = 50) -> dict[str, object]:
    """Перечислить технические карточки доступных таблиц в каталоге."""
    return table_page(catalog, namespace, offset, limit)


@server.tool()
def search_catalog_tables(catalog: Id, text: SearchText, namespace: Text | None = None,
                          offset: Offset = 0, limit: Limit = 50) -> dict[str, object]:
    """Искать таблицы по названию, полному имени и описанию."""
    return table_page(catalog, namespace, offset, limit, text)


@server.tool()
def get_table_schema(catalog: Id, table_id: Text) -> dict[str, object]:
    """Получить техническую структуру таблицы по идентификатору объекта каталога."""
    try:
        with connect(configs(), catalog) as connection:
            item = connection.table_schema(table_id)
            if item is None:
                return error("table_not_found", catalog)
            schema = TableSchema.model_validate(item)
            if schema.id != table_id:
                raise CatalogError("invalid_catalog_response")
        return {"status": "ok", "catalog": catalog, "table": schema.model_dump(mode="json")}
    except CatalogError as exc:
        return error(exc.code, catalog)


@server.tool()
def get_catalog_overview(catalog: Id | None = None) -> dict[str, object]:
    """Перечислить настроенные каталоги и доступные в них пространства имён."""
    try:
        settings = configs()
    except CatalogError as exc:
        return error(exc.code, catalog)
    catalogs, errors = [], []
    for key in list(settings.catalogs) if catalog is None else [catalog]:
        try:
            with connect(settings, key) as connection:
                info = CatalogInfo.model_validate(connection.overview())
            catalogs.append({"catalog": key, **info.model_dump(mode="json")})
        except CatalogError as exc:
            if catalog is not None:
                return error(exc.code, key)
            errors.append(error(exc.code, key))
    status = "ok" if not errors else ("partial" if catalogs else "error")
    return {"status": status, "catalogs": catalogs, "errors": errors}


def main():
    server.run(transport="stdio")
