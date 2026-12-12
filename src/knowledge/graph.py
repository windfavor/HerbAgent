from collections import defaultdict
from itertools import combinations

from .database import SOURCE_COLUMNS, source_ref

MAX_EDGES = 200
RULE_VERSION = "t07-rules-v1"


def placeholders(values) -> str:
    return ",".join("?" for _ in values)


def edges_for(db, ids: set[str]) -> dict:
    if not ids:
        return {}
    keys = sorted(ids)
    marks = placeholders(keys)
    rows = db.execute(
        f"""
        SELECT g.edge_id, g.from_id, g.to_id, g.predicate, g.scope, {SOURCE_COLUMNS}
        FROM graph_edge_evidence AS g
        JOIN chunks AS c ON c.chunk_id = g.chunk_id
        JOIN sources AS s ON s.source_id = c.source_id
        WHERE (g.from_id IN ({marks}) OR g.to_id IN ({marks}))
          AND c.license_status = 'verified_for_display'
        ORDER BY g.edge_id, c.chunk_id
        """, keys + keys,
    )
    edges = {}
    for row in rows:
        edge = edges.setdefault(row["edge_id"], {
            "id": row["edge_id"], "from_id": row["from_id"], "to_id": row["to_id"],
            "type": row["predicate"], "scope": row["scope"], "sources": [],
        })
        edge["sources"].append(source_ref(row))
    return edges


def nodes_for(db, ids: set[str]) -> list[dict]:
    return [
        dict(row) for row in db.execute(
            f"SELECT id, type, label FROM graph_entities WHERE id IN ({placeholders(ids)}) ORDER BY type, id",
            sorted(ids),
        )
    ]


def nodes_for_edges(db, edges: list[dict]) -> list[dict]:
    return nodes_for(db, {edge[field] for edge in edges for field in ("from_id", "to_id")})


def inference(rule_id, from_id, to_id, kind, text, edges):
    premises = [edge["id"] for edge in edges]
    return {
        "inference_id": ":".join([rule_id, *premises]), "rule_id": rule_id,
        "rule_version": RULE_VERSION,
        "conclusion": {"from_id": from_id, "to_id": to_id, "type": kind, "text": text},
        "premise_edge_ids": premises,
    }


def infer(edges: dict) -> list[dict]:
    by_formula = defaultdict(dict)
    topics = defaultdict(list)
    cautions = defaultdict(list)
    for edge in edges.values():
        start, end = edge["from_id"], edge["to_id"]
        if edge["type"] == "CONTAINS":
            by_formula[start][end] = edge
        elif edge["type"] == "HAS_TOPIC":
            topics[start].append(edge)
        elif edge["type"] == "CAUTION_WITH":
            cautions[(start, end)].append(edge)

    results = []
    for formula_id, ingredients in by_formula.items():
        for herb_id, contains in ingredients.items():
            for topic in topics[herb_id]:
                results.append(inference(
                    "R-INF-01", formula_id, topic["to_id"], "FORMULA_TOPIC_ASSOCIATION",
                    "该方剂含有与此主题相关的药材，出处见两条前提关系。",
                    [contains, topic],
                ))
        for first, second in combinations(sorted(ingredients), 2):
            for caution in cautions[(first, second)]:
                results.append(inference(
                    "R-INF-02", formula_id, first, "CAUTION_REVIEW",
                    "该方剂包含资料中列为需核对的药材组合，请查阅原文适用条件。",
                    [ingredients[first], ingredients[second], caution],
                ))
    return results


def walk_graph(db, herb_id: str, hops: int) -> dict:
    visited, frontier = {herb_id}, {herb_id}
    edges = {}
    truncated = False
    for _ in range(hops):
        discovered = set()
        for edge_id, edge in edges_for(db, frontier).items():
            if edge_id in edges:
                continue
            if len(edges) >= MAX_EDGES:
                truncated = True
                break
            edges[edge_id] = edge
            discovered.update((edge["from_id"], edge["to_id"]))
        frontier = discovered - visited
        visited.update(discovered)
        if truncated or not frontier:
            break
    return {
        "nodes": nodes_for(db, visited), "edges": list(edges.values()),
        "inferences": infer(edges), "truncated": truncated,
    }


def formula_caution_inferences(db, formula_id: str) -> list[dict]:
    edges = {
        key: edge for key, edge in edges_for(db, {formula_id}).items()
        if edge["type"] == "CONTAINS"
    }
    herbs = {edge["to_id"] for edge in edges.values()}
    edges.update({
        key: edge for key, edge in edges_for(db, herbs).items()
        if edge["type"] == "CAUTION_WITH" and {edge["from_id"], edge["to_id"]} <= herbs
    })
    results = []
    for conclusion in infer(edges):
        premises = [edges[key] for key in conclusion["premise_edge_ids"]]
        results.append({"inference": conclusion, "nodes": nodes_for_edges(db, premises), "edges": premises})
    return results
