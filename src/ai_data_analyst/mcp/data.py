from mcp.server.fastmcp import FastMCP

from ai_data_analyst.config import project_root
from ai_data_analyst.data_sources import dispatch

server = FastMCP("data")


@server.tool()
def get_source_metadata(source: str) -> dict[str, object]:
    """Получить метаданные настроенного источника."""
    return dispatch(project_root(), source, "metadata")


@server.tool()
def get_table_schema(source: str, table: str) -> dict[str, object]:
    """Получить схему разрешённой таблицы."""
    return dispatch(project_root(), source, "schema", table)


@server.tool()
def execute_approved_query(source: str, query_id: str) -> dict[str, object]:
    """Выполнить запрос из разрешённого списка по его ID."""
    return dispatch(project_root(), source, "query", query_id)


def main():
    server.run(transport="stdio")
