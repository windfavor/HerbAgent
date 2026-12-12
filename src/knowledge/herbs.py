import logging
import sqlite3
from uuid import uuid4

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from .database import load_herb_card

router = APIRouter(prefix="/api/v1/herbs")
logger = logging.getLogger(__name__)


def error_response(status: int, code: str, message: str, trace_id: str) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content={"code": code, "message": message, "data": None, "trace_id": trace_id},
    )


@router.get("/{herb_id}")
def get_herb(herb_id: str):
    trace_id = uuid4().hex
    try:
        herb = load_herb_card(herb_id)
    except sqlite3.Error:
        logger.exception("Knowledge database unavailable trace_id=%s", trace_id)
        return error_response(503, "KNOWLEDGE_UNAVAILABLE", "药材资料暂不可用", trace_id)

    if herb is None:
        return error_response(404, "NOT_FOUND", "未找到该药材", trace_id)
    return {"code": "OK", "message": "请求成功", "data": herb, "trace_id": trace_id}
