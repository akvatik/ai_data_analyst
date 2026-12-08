import re

from .retrieval import Filters, SearchBackend

INTENTS = [
    (r"метрик|расч[её]т|metric|formula", "calculation", "business-rule"),
    (r"схем|таблиц|schema|table", "schema_lookup", "table"),
    (r"глоссар|термин|glossary|domain", "domain_lookup", "domain"),
    (r"ноутбук|notebook|ipynb", "notebook", "skill"),
]


def route(backend: SearchBackend, task: str, filters: Filters):
    intent, preferred = "analysis", None
    for pattern, label, kind in INTENTS:
        if re.search(pattern, task, re.I):
            intent, preferred = label, kind
            break
    cards = backend.search(task, filters.model_copy(update={"limit": 50})) if task.strip() else []
    for card in cards:
        if card["type"] == preferred:
            card["relevance"] += 2
    cards.sort(key=lambda c: (-c["relevance"], c["id"]))
    cards = cards[:filters.limit]
    return {"task_type": intent, "domains": sorted({c["domain"] for c in cards}),
            "skills": [c["id"] for c in cards if c["type"] == "skill"],
            "knowledge_types": sorted({c["type"] for c in cards} | ({preferred} if preferred else set())),
            "data_sources": sorted({c["data_source"] for c in cards if "data_source" in c})}, cards
