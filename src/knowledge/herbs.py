import logging
import sqlite3
from uuid import uuid4

from fastapi import APIRouter, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute

from .catalog import load_cautions, load_source, lookup_herbs, normalize_name
from .database import find_herb, graph_version, load_herb_card, read_knowledge
from .graph import nodes_for, placeholders, walk_graph

logger = logging.getLogger(__name__)


class KnowledgeError(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status = status
        self.code = code
        self.message = message


def envelope(trace_id: str, code: str, message: str, data=None) -> dict:
    return {"code": code, "message": message, "data": data, "trace_id": trace_id}


class KnowledgeRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def run(request):
            trace_id = uuid4().hex
            request.state.knowledge_trace_id = trace_id
            try:
                return await handler(request)
            except RequestValidationError:
                return JSONResponse(envelope(trace_id, "INVALID_ARGUMENT", "查询参数无效"), status_code=400)
            except KnowledgeError as error:
                return JSONResponse(envelope(trace_id, error.code, error.message), status_code=error.status)
            except sqlite3.Error:
                logger.exception("Knowledge database unavailable trace_id=%s", trace_id)
                return JSONResponse(
                    envelope(trace_id, "KNOWLEDGE_UNAVAILABLE", "药材资料暂不可用"), status_code=503,
                )

        return run


router = APIRouter(prefix="/api/v1", route_class=KnowledgeRoute)


def invalid():
    return KnowledgeError(400, "INVALID_ARGUMENT", "查询参数无效")


def not_found(message="未找到该药材"):
    return KnowledgeError(404, "NOT_FOUND", message)


def checked_query(request: Request, *keys: str, repeated: str | None = None):
    queries = request.query_params
    if set(queries).difference(keys) or any(
        len(queries.getlist(key)) > 1 for key in keys if key != repeated
    ):
        raise invalid()


def success(request, data):
    return envelope(request.state.knowledge_trace_id, "OK", "请求成功", data)


@router.get("/herbs")
def search_herbs(request: Request, q: str, limit: int = Query(10, ge=1, le=20)):
    checked_query(request, "q", "limit")
    query = normalize_name(q)
    if not query:
        raise invalid()
    with read_knowledge() as db:
        return success(request, {**lookup_herbs(db, query, limit), "graph_version": graph_version(db)})


@router.get("/herbs/{herb_id}")
def get_herb(request: Request, herb_id: str):
    checked_query(request)
    herb = load_herb_card(herb_id)
    if herb is None:
        raise not_found()
    return success(request, herb)


@router.get("/graph/nodes/{node_id}")
def explore_graph_node(request: Request, node_id: str, max_hops: int = Query(1, ge=1, le=2)):
    checked_query(request, "max_hops")
    with read_knowledge() as db:
        version = graph_version(db)
        if not nodes_for(db, {node_id}):
            raise not_found("未找到该图谱节点")
        graph = walk_graph(db, node_id, max_hops)
        taxa = [node for node in graph["nodes"] if node["type"] == "Taxon"]
        if taxa:
            marks = placeholders(taxa)
            scientific_names = dict(db.execute(
                f"SELECT taxon_id, scientific_name FROM taxa WHERE taxon_id IN ({marks})",
                [node["id"] for node in taxa],
            ).fetchall())
            for node in taxa:
                node["scientific_name"] = scientific_names.get(node["id"])
        return success(request, {"graph_version": version, **graph})


@router.get("/graph")
def get_graph(request: Request, herb_id: str, max_hops: int = Query(2, ge=1, le=2)):
    checked_query(request, "herb_id", "max_hops")
    if not herb_id.strip():
        raise invalid()
    with read_knowledge() as db:
        version = graph_version(db)
        herb = find_herb(db, herb_id)
        if herb is None:
            raise not_found()
        return success(request, {"graph_version": version, **walk_graph(db, herb["herb_id"], max_hops)})


@router.get("/sources/{source_id}/chunks/{chunk_id}")
def get_source(request: Request, source_id: str, chunk_id: str):
    checked_query(request)
    with read_knowledge() as db:
        source = load_source(db, source_id, chunk_id)
    if source is None:
        raise not_found("未找到该资料片段")
    if source["license_status"] == "withdrawn":
        raise KnowledgeError(410, "SOURCE_WITHDRAWN", "此出处片段已撤回")
    return success(request, source)


@router.get("/cautions")
def get_cautions(
    request: Request, herb_id: list[str] | None = Query(None), formula_id: str | None = None,
):
    checked_query(request, "herb_id", "formula_id", repeated="herb_id")
    if (herb_id is None) == (formula_id is None) or any(not key.strip() for key in herb_id or []):
        raise invalid()
    if formula_id is not None and not formula_id.strip():
        raise invalid()
    with read_knowledge() as db:
        version = graph_version(db)
        canonical = set()
        for key in dict.fromkeys(herb_id or []):
            herb = find_herb(db, key)
            if herb is None:
                raise not_found()
            canonical.add(herb["herb_id"])
        if formula_id and db.execute("SELECT 1 FROM formulas WHERE formula_id = ?", (formula_id,)).fetchone() is None:
            raise not_found("未找到该方剂")
        return success(request, {**load_cautions(db, canonical, formula_id), "graph_version": version})


@router.get("/knowledge-ui/herb-directory")
def herb_directory(request: Request):
    checked_query(request)
    with read_knowledge() as db:
        version = graph_version(db)
        items = {
            row["herb_id"]: {**dict(row), "aliases": []}
            for row in db.execute("SELECT herb_id, name FROM herbs ORDER BY name, herb_id")
        }
        for row in db.execute("""
            SELECT DISTINCT herb_id, alias FROM herb_aliases JOIN chunks USING (chunk_id)
            WHERE license_status = 'verified_for_display' ORDER BY alias
        """):
            items[row["herb_id"]]["aliases"].append(row["alias"])
        return success(request, {"items": list(items.values()), "graph_version": version})
