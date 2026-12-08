from typing import Annotated

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from ai_data_analyst.config import project_root
from ai_data_analyst.context import build_context
from ai_data_analyst.knowledge.registry import Registry, get_item, overview, related
from ai_data_analyst.models import Id, Status
from ai_data_analyst.retrieval import Filters, SQLiteSearch

server = FastMCP("knowledge")
Query = Annotated[str, Field(max_length=4000)]


def snapshot():
    return Registry(project_root()).snapshot()


@server.tool()
def search_knowledge(query: Query, filters: Filters | None = None) -> dict[str, object]:
    """Найти карточки знаний по тексту, ID или фильтрам. Пустая строка даёт список."""
    with snapshot() as db:
        return {"items": SQLiteSearch(db).search(query, filters or Filters())}


@server.tool()
def get_knowledge_item(item_id: Id, status: Status = "approved") -> dict[str, object]:
    """Получить выбранное знание. Для Skill возвращается только карточка."""
    with snapshot() as db:
        return get_item(db, item_id, status)


@server.tool()
def get_related_knowledge(item_id: Id, status: Status = "approved", limit: Annotated[int, Field(ge=1, le=50)] = 10) -> dict[str, object]:
    """Получить исходящие и входящие связи видимых знаний."""
    with snapshot() as db:
        return {"items": related(db, item_id, status, limit=limit)}


@server.tool()
def find_relevant_skills(task: Query, filters: Filters | None = None) -> dict[str, object]:
    """Найти метаданные навыков для нативной загрузки по имени."""
    f = (filters or Filters()).model_copy(update={"kind": "skill"})
    with snapshot() as db:
        return {"items": SQLiteSearch(db).search(task, f) if task.strip() else []}


@server.tool()
def list_knowledge_domains(status: Status = "approved") -> dict[str, object]:
    """Перечислить области, содержащие знания выбранного статуса."""
    with snapshot() as db:
        return {"domains": [r[0] for r in db.execute(
            "SELECT DISTINCT domain FROM items WHERE status=? ORDER BY domain", (status,))]}


@server.tool()
def get_catalog_overview() -> dict[str, object]:
    """Посчитать элементы по типу и статусу и потенциальные конфликты."""
    with snapshot() as db:
        return overview(db)


@server.tool()
def retrieve_context(task: Query, filters: Filters | None = None,
                     selected_ids: Annotated[list[Id], Field(max_length=50)] | None = None,
                     budget: Annotated[int, Field(ge=512, le=64000)] = 12000) -> dict[str, object]:
    """Получить маршрут и карточки. Передать выбранные ID для раскрытия в пределах бюджета UTF-8."""
    with snapshot() as db:
        return build_context(db, task, filters or Filters(), selected_ids or [], budget)


def main():
    server.run(transport="stdio")
