from ai_data_analyst.config import project_root
from ai_data_analyst.data_sources import dispatch


def query(source: str, query_id: str) -> list[dict]:
    """Выполнить из ядра именованный запрос по тем же правилам, что и Data MCP."""
    result = dispatch(project_root(), source, "query", query_id)
    if result["status"] != "ok":
        raise RuntimeError(f"{source}/{query_id}: {result['code']}")
    return result["result"]
