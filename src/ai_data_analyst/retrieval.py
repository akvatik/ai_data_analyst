import json
import re
from collections import Counter
from typing import Protocol

from pydantic import Field

from .models import Kind, Model, Status


class Filters(Model):
    kind: Kind | None = None
    domain: str | None = None
    category: str | None = None
    tag: str | None = None
    alias: str | None = None
    status: Status = "approved"
    limit: int = Field(default=10, ge=1, le=50)


class SearchBackend(Protocol):
    def search(self, query: str, filters: Filters) -> list[dict]: ...


STOP = set("и в на с для по как что это из от к о об или мне найти покажи the in a for of is and to".split())


class SQLiteSearch:
    def __init__(self, db):
        self.db = db

    def search(self, query, filters):
        query = query.strip().casefold()
        tokens = list(dict.fromkeys(t for t in re.findall(r"[^\W_]+", query) if t not in STOP))[:24]
        where = ["status=?"]
        args = [filters.status]
        for column, value in (("domain", filters.domain), ("type", filters.kind),
                              ("category", filters.category)):
            if value is not None:
                where.append(f"{column}=?")
                args.append(value)
        for key, value in (("tags", filters.tag), ("aliases", filters.alias)):
            if value is not None:
                where.append(f"EXISTS (SELECT 1 FROM json_each(card,'$.{key}') WHERE value=?)")
                args.append(value)
        hits = Counter()
        weights = Counter()
        if query:
            for token in tokens:
                for row in self.db.execute(
                    "SELECT id,bm25(search,6,4,3,1) AS score FROM search WHERE search MATCH ?",
                    ('"' + token + '"',)):
                    hits[row["id"]] += 1
                    weights[row["id"]] -= row["score"]
            where.append("(id=? OR id IN (SELECT value FROM json_each(?)))")
            args.extend((query, json.dumps(list(hits))))
        candidates = []
        for row in self.db.execute("SELECT card FROM items WHERE " + " AND ".join(where), args):
            card = json.loads(row["card"])
            score = 0.0
            if query:
                exact_id = query == card["id"]
                aliases = {x.casefold() for x in card["aliases"]}
                tags = {x.casefold() for x in card["tags"]}
                exact_label = query in aliases | tags | {card["name"].casefold()}
                coverage = hits[card["id"]] / max(1, len(tokens))
                if not exact_id and not exact_label and coverage < 0.45:
                    continue
                score = (100 * exact_id + 40 * exact_label + 20 * coverage
                         + 4 * bool(tags.intersection(tokens)) + 4 * (card["domain"].casefold() in tokens)
                         + 3 * (filters.kind == card["type"]) + min(9, weights[card["id"]]))
            candidates.append(dict(card, relevance=round(score, 6)))
        candidates.sort(key=lambda c: (-c["relevance"], c["id"]))
        return candidates[:filters.limit]
