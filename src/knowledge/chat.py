import asyncio
import hashlib
import json
from typing import Literal

from fastapi import APIRouter, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from langsmith import tracing_context
from pydantic import BaseModel, ConfigDict, Field, StrictInt

from .catalog import load_source
from .database import find_herb, graph_version, read_knowledge
from .herbs import KnowledgeError, KnowledgeRoute, checked_query, envelope, invalid, not_found
from .rag_workflow import build_workflow

REQUEST_BUDGET_SECONDS = 25
RETRY_AFTER_SECONDS = 3
workflow = build_workflow()


class PrivateRoute(KnowledgeRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def private(request):
            response = await handler(request)
            response.headers["Cache-Control"] = "no-store"
            if response.status_code == 429:
                response.headers["Retry-After"] = str(RETRY_AFTER_SECONDS)
            return response

        return private


router = APIRouter(prefix="/api/v1", route_class=PrivateRoute)


class ChatInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    session_id: str = Field(min_length=1)
    question: str
    context_revision: StrictInt = Field(ge=0)


class ContextInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    herb_id: str | None
    origin: Literal["catalog", "local_candidate", "cloud_candidate", "clear"]
    expected_revision: StrictInt = Field(ge=0)
    recognition_id: str | None = None


def canonical_herb(herb_id: str) -> str:
    with read_knowledge() as db:
        graph_version(db)
        herb = find_herb(db, herb_id)
        if herb is None:
            raise not_found()
        return herb["herb_id"]


def authorization(request: Request) -> str:
    headers = request.headers.getlist("authorization")
    return headers[0] if len(headers) == 1 else ""


@router.patch("/sessions/{session_id}/context")
def change_context(request: Request, session_id: str, body: ContextInput):
    checked_query(request)
    store = request.app.state.chat_store
    store.authorize(authorization(request), session_id)
    if body.origin == "clear":
        if body.herb_id is not None or body.recognition_id is not None:
            raise invalid()
        herb_id = None
    else:
        if body.herb_id is None or not body.herb_id.strip():
            raise invalid()
        if body.origin == "cloud_candidate":
            if body.recognition_id is None or not body.recognition_id.strip():
                raise invalid()
            if not request.app.state.upload_store.has_recognized_candidate(
                session_id, body.recognition_id, body.herb_id,
            ):
                raise not_found("没有可核验的当前会话识别记录")
        elif body.recognition_id is not None:
            raise invalid()
        herb_id = canonical_herb(body.herb_id)
    data = store.change(session_id, body.expected_revision, herb_id)
    return envelope(request.state.knowledge_trace_id, "OK", "请求成功", data)


def verify_citations(data):
    if not data or not data.get("citations"):
        return
    with read_knowledge() as db:
        if graph_version(db) != data["graph_version"]:
            raise KnowledgeError(503, "KNOWLEDGE_UNAVAILABLE", "知识版本已变化，请重新提问")
        for citation in data["citations"]:
            current = load_source(db, citation["source_id"], citation["chunk_id"])
            if (not current or current["license_status"] != "verified_for_display"
                    or current["excerpt"] != citation["excerpt"] or current["locator"] != citation["locator"]):
                raise KnowledgeError(503, "KNOWLEDGE_UNAVAILABLE", "部分引用已变化，请重新提问")


@router.post("/chat")
async def chat(request: Request, body: ChatInput):
    checked_query(request)
    question = body.question.strip()
    keys = request.headers.getlist("idempotency-key")
    if not 1 <= len(question) <= 1000 or len(keys) != 1 or not keys[0].strip():
        raise invalid()
    store = request.app.state.chat_store
    session_id = await run_in_threadpool(store.authorize, authorization(request), body.session_id)
    trace_id = request.state.knowledge_trace_id
    fingerprint = hashlib.sha256(
        json.dumps([body.context_revision, question], ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    reservation = await run_in_threadpool(store.begin, session_id, body.context_revision, keys[0], fingerprint)
    if "replay" in reservation:
        status, payload = reservation["replay"]
        await run_in_threadpool(verify_citations, payload["data"])
        return JSONResponse(payload, status_code=status)

    async def run():
        async with request.app.state.chat_capacity:
            with tracing_context(enabled=False):
                return await workflow.ainvoke({
                    "active_herb_id": reservation["active_herb_id"],
                    "context_revision": body.context_revision, "history": reservation["history"],
                    "trace_id": trace_id, "question": question,
                })

    attempt = reservation["attempt"]
    topic = target_herb_id = None
    formula_ids = []
    try:
        try:
            state = await asyncio.wait_for(run(), timeout=REQUEST_BUDGET_SECONDS)
            await run_in_threadpool(verify_citations, state["result"])
            topic = state.get("topic")
            target_herb_id = state.get("target_herb_id")
            if topic in {"formula", "formula_list"}:
                formula_ids = state["result"]["related_formula_ids"]
            status, payload = 200, envelope(trace_id, "OK", "请求成功", state["result"])
        except asyncio.TimeoutError:
            status, payload = 504, envelope(trace_id, "REQUEST_TIMEOUT", "本轮问答超时，请重试")
        except KnowledgeError as error:
            status, payload = error.status, envelope(trace_id, error.code, error.message)
        await run_in_threadpool(
            store.finish, session_id, body.context_revision, keys[0], attempt, status, payload, question, topic, target_herb_id, formula_ids,
        )
        return JSONResponse(payload, status_code=status)
    finally:
        await run_in_threadpool(store.release, session_id, attempt)
