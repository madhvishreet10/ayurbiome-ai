"""Select bounded citation-linked evidence without mutating the full source cards."""
import json
from collections import defaultdict


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def evidence(context):
    facts = defaultdict(list)
    graphs = context.get("plant_graphs", []) + [context.get("selected_plant_graph", {})]
    for graph in graphs:
        nodes = {n["id"]:n["label"] for n in graph.get("nodes", [])}
        for edge in graph.get("edges", []):
            key = (edge.get("source_file") or edge.get("source_databases") or "Curated source",
                   edge.get("source_identifier") or "", edge.get("source_url") or "")
            if len(facts[key]) < 10:
                facts[key].append(dict(edge, subject=nodes.get(edge["from"]), object=nodes.get(edge["to"])))
    for row in context.get("target_evidence", []):
        key = (row.get("source_databases_raw"), "", "")
        if len(facts[key]) < 10:
            facts[key].append(row)
    result = []
    remaining = 36000
    for source in context["source_catalog"]:
        item = {k:source[k] for k in ("source_id","source_name","source_identifier","evidence_type",
                "locator_kind","original_passage") if source.get(k)}
        if "original_passage" in item:
            item["original_passage"] = item["original_passage"][:1400]
        else:
            key = (source["source_name"], source["source_identifier"], source["citation_or_url"])
            if not facts.get(key):
                continue
            item["records"] = facts[key]
        size = len(encode(item).encode()) + 1
        if size <= remaining:
            result.append(item)
            remaining -= size
    return result
