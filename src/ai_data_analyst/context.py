from .knowledge.registry import dumps, get_item, issues, related
from .retrieval import Filters, SQLiteSearch
from .routing import route


def build_context(db, task, filters: Filters, selected=(), budget=12000):
    """Бюджет измеряется в байтах компактного UTF-8 JSON всего ответа."""
    if not 512 <= budget <= 64000:
        raise ValueError("budget должен быть от 512 до 64000")
    routing, cards = route(SQLiteSearch(db), task, filters)
    result = {"status": "ok" if cards else "not_found", "route": routing, "cards": [],
              "related": [], "items": [], "conflicts": [], "truncated": False}

    def fits():
        return len(dumps(result).encode()) <= budget

    def append(key, value):
        result[key].append(value)
        if not fits():
            result[key].pop()
            result["truncated"] = True
            return False
        return True

    if not fits():
        return {"status": "budget_exceeded", "truncated": True}
    by_id = {card["id"]: card for card in cards}
    edges = []
    ambiguous = (len(cards) > 1 and abs(cards[0]["relevance"] - cards[1]["relevance"]) < 1)
    for card in cards:
        for edge in related(db, card["id"], filters.status, filters.kind, filters.domain, filters.limit):
            linked = edge["card"]
            if ((filters.tag and filters.tag not in linked["tags"])
                    or (filters.alias and filters.alias not in linked["aliases"])
                    or (filters.category and filters.category != linked["category"])):
                continue
            if len(edges) < filters.limit and edge not in edges:
                by_id[linked["id"]] = linked
                edges.append(edge)
    routing["data_sources"] = sorted({c["data_source"] for c in by_id.values() if "data_source" in c})
    seen_conflicts = set()
    for item_id in by_id:
        for conflict in issues(db, item_id):
            key = tuple(conflict.values())
            if key not in seen_conflicts:
                seen_conflicts.add(key)
                append("conflicts", conflict)
    if seen_conflicts:
        result["status"] = "conflict"
    elif ambiguous and not selected:
        result["status"] = "ambiguous"
    if selected and any(i not in by_id for i in selected):
        result["status"] = "selection_unavailable"
    if result["status"] == "ok":
        for item_id in list(dict.fromkeys(selected))[:filters.limit]:
            append("items", get_item(db, item_id, filters.status))
    for card in cards:
        append("cards", card)
    for edge in edges:
        append("related", edge)
    if len(selected) > filters.limit:
        result["truncated"] = True
    if not fits():
        return {"status": result["status"], "truncated": True}
    return result
