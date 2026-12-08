from collections import defaultdict
from itertools import combinations

from .ingestion import CatalogError

TYPES = {
    "uses_table": ({"skill", "business-rule", "table"}, {"table"}),
    "uses_rule": ({"skill", "business-rule"}, {"business-rule"}),
    "defines_metric": ({"business-rule"}, {"business-rule"}),
    "belongs_to": ({"skill", "table", "business-rule"}, {"domain"}),
    "contains": ({"domain"}, {"domain", "table", "business-rule", "skill"}),
    "contradicts": ({"business-rule"}, {"business-rule"}),
}


def validate_graph(items):
    for item in items.values():
        seen = set()
        for edge in item.relations:
            target = items.get(edge.target)
            if not target or target.id == item.id:
                raise CatalogError(f"{item.id}: недопустимая ссылка {edge.target}")
            pair = (edge.kind, edge.target)
            if pair in seen:
                raise CatalogError(f"{item.id}: повтор связи {pair}")
            seen.add(pair)
            if edge.kind in TYPES:
                origins, targets = TYPES[edge.kind]
                if item.type not in origins or target.type not in targets:
                    raise CatalogError(f"{item.id}: несовместимые типы для {edge.kind}")
            if edge.kind == "replaces" and item.type != target.type:
                raise CatalogError(f"{item.id}: тип замены отличается")
            if edge.fields and (target.type != "table" or set(edge.fields) - {c.name for c in target.columns}):
                raise CatalogError(f"{item.id}: неверные поля ссылки на {target.id}")


def conflicts(items):
    findings = set()
    groups = defaultdict(list)

    def flag(reason, left, right):
        findings.add((reason, *sorted((left, right))))

    for item in items.values():
        if item.status != "approved":
            continue
        if item.concept:
            groups[("concept", item.type, item.domain, item.concept)].append(item)
        if metric := getattr(item, "metric", None):
            groups[("metric", item.domain, metric)].append(item)
        for edge in item.relations:
            other = items[edge.target]
            if other.status != "approved":
                continue
            if edge.kind in ("contradicts", "replaces"):
                flag(edge.kind, item.id, other.id)
            if edge.kind == "belongs_to" and item.domain != other.domain:
                flag("domain_mismatch", item.id, other.id)
    for group, members in groups.items():
        for left, right in combinations(members, 2):
            if group[0] == "metric":
                if left.definition != right.definition or left.algorithm != right.algorithm:
                    flag("metric_definition", left.id, right.id)
            else:
                flag("active_variants", left.id, right.id)
                if {(r.kind, r.target, tuple(r.fields)) for r in left.relations} != {
                    (r.kind, r.target, tuple(r.fields)) for r in right.relations
                }:
                    flag("relation_mismatch", left.id, right.id)
    return sorted(findings)
