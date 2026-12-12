import sqlite3
from collections import defaultdict

from fastapi import APIRouter, Query, Request

from .catalog import USAGE_NOTICE, load_cautions, normalize_name
from .database import SOURCE_COLUMNS, find_herb, graph_version, read_knowledge, source_ref
from .graph import edges_for, nodes_for
from .herbs import KnowledgeError, KnowledgeRoute, checked_query, invalid, not_found, success
from .rules import load_rules

router = APIRouter(prefix="/api/v1", route_class=KnowledgeRoute)


def load_formula(db, formula_id: str) -> dict | None:
    formula = db.execute(
        f"""
        SELECT f.formula_id, f.name, f.version, {SOURCE_COLUMNS}
        FROM formulas AS f JOIN chunks AS c USING (chunk_id) JOIN sources AS s USING (source_id)
        WHERE f.formula_id = ? AND c.license_status = 'verified_for_display'
        """, (formula_id,),
    ).fetchone()
    if formula is None:
        return None
    rows = db.execute(
        f"""
        SELECT i.item_id, i.herb_id, h.name, i.raw_name, i.position, c.license_status, {SOURCE_COLUMNS}
        FROM formula_items AS i JOIN herbs AS h USING (herb_id)
        JOIN chunks AS c USING (chunk_id) JOIN sources AS s USING (source_id)
        WHERE i.formula_id = ? ORDER BY i.position
        """, (formula_id,),
    ).fetchall()
    if not rows or any(row["license_status"] != "verified_for_display" for row in rows):
        return None
    fields = ("item_id", "herb_id", "name", "raw_name", "position")
    return {
        **{key: formula[key] for key in ("formula_id", "name", "version")},
        "source": source_ref(formula),
        "items": [
            {**{key: row[key] for key in fields}, "source": source_ref(row)} for row in rows
        ],
        "cautions": load_cautions(db, set(), formula_id)["cautions"],
    }


def matching_paths(db, herb_id: str | None, topic: str):
    topic_paths = defaultdict(list)
    if topic:
        topics = {
            row["id"] for row in db.execute("SELECT id, label FROM graph_entities WHERE type = 'Topic'")
            if normalize_name(row["label"]) == topic
        }
        by_herb = defaultdict(list)
        for edge in edges_for(db, topics).values():
            if edge["type"] == "HAS_TOPIC" and edge["to_id"] in topics:
                by_herb[edge["from_id"]].append(edge)
        for edge in edges_for(db, set(by_herb)).values():
            if edge["type"] == "CONTAINS" and edge["to_id"] in by_herb:
                topic_paths[edge["from_id"]].extend([edge, link] for link in by_herb[edge["to_id"]])
        if herb_id is None:
            return topic_paths
    paths = {}
    for edge in edges_for(db, {herb_id}).values():
        if edge["type"] == "CONTAINS" and edge["to_id"] == herb_id:
            formula_id = edge["from_id"]
            if not topic or formula_id in topic_paths:
                paths[formula_id] = [[edge], *topic_paths.get(formula_id, [])]
    return paths


def describe_path(db, edges):
    ids = [edges[0]["from_id"], *(edge["to_id"] for edge in edges)]
    nodes = {node["id"]: node for node in nodes_for(db, set(ids))}
    return {"nodes": [nodes[key] for key in ids], "edges": edges,
            "edge_ids": [edge["id"] for edge in edges]}


def canonical_id(db, herb_id):
    if herb_id is None:
        return None
    if not herb_id.strip():
        raise invalid()
    herb = find_herb(db, herb_id)
    if herb is None:
        raise not_found()
    return herb["herb_id"]


def find_formulas(db, herb_id: str | None, topic: str, limit: int) -> list[dict]:
    paths = matching_paths(db, herb_id, topic)
    items = []
    for formula_id in sorted(paths, key=lambda key: (min(map(len, paths[key])), key)):
        formula = load_formula(db, formula_id)
        if formula is None:
            continue
        reason = "同时匹配所选药材及主题" if herb_id and topic else "原方含所选药材" if herb_id else "方中药材有相关主题资料"
        items.append({
            **formula, "reason": reason,
            "paths": [describe_path(db, edges) for edges in paths[formula_id]],
        })
        if len(items) == limit:
            break
    return items


@router.get("/formulas")
def search_formulas(
    request: Request, herb_id: str | None = None, topic: str | None = None,
    limit: int = Query(5, ge=1, le=10),
):
    checked_query(request, "herb_id", "topic", "limit")
    topic = normalize_name(topic or "")
    if herb_id is None and not topic:
        raise invalid()
    with read_knowledge() as db:
        version = graph_version(db)
        key = canonical_id(db, herb_id)
        items = find_formulas(db, key, topic, limit)
        return success(request, {"items": items, "graph_version": version, "usage_notice": USAGE_NOTICE})


@router.get("/formulas/{formula_id}")
def formula_detail(request: Request, formula_id: str):
    checked_query(request)
    with read_knowledge() as db:
        version = graph_version(db)
        formula = load_formula(db, formula_id)
        if formula is None:
            raise not_found("未找到该方剂")
        return success(request, {**formula, "graph_version": version, "usage_notice": USAGE_NOTICE})


@router.get("/association-rules")
def association_rules(request: Request, herb_id: str | None = None, limit: int = Query(20, ge=1, le=100)):
    checked_query(request, "herb_id", "limit")
    try:
        with read_knowledge() as db:
            return success(request, load_rules(db, canonical_id(db, herb_id), limit))
    except sqlite3.Error as error:
        raise KnowledgeError(503, "RULES_UNAVAILABLE", "规则结果暂不可用") from error
