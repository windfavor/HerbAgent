import asyncio
import logging
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from .generation import configured_generator
from .herbs import KnowledgeError
from .rag_retrieval import MEDICAL, resolve_herb, retrieve_evidence, topic_for, versions

logger = logging.getLogger("uvicorn.error")
DISCLAIMER = "以上仅供资料学习，不作为个人诊疗、用药或食用安全依据。"
MESSAGES = {
    "refused": "这里只提供资料和科普，个人诊疗、开方、剂量或食用安全问题请咨询合格的专业人员。",
    "clarify": "请明确要查询的药材，或先在页面选择药材后再提问。",
    "insufficient_evidence": "当前资料不足以回答该问题。",
}


class RagState(TypedDict, total=False):
    question: str
    active_herb_id: str | None
    context_revision: int
    history: list
    trace_id: str
    target_herb_id: str | None
    topic: str | None
    branch: str
    evidence: list
    documents: dict
    version: dict
    related: list
    result: dict


def log_stage(state: RagState, stage: str, **counts):
    logger.info("knowledge chat trace_id=%s stage=%s %s", state["trace_id"], stage, counts)


async def classify(state: RagState):
    if MEDICAL.search(state["question"]):
        log_stage(state, "intent", branch="refused")
        return {"branch": "refused"}
    resolution = await asyncio.to_thread(resolve_herb, state["question"], state.get("active_herb_id"))
    topic = topic_for(state["question"], state.get("history", []))
    if resolution["ambiguous"] or (
        not resolution.get("herb_id") and topic in {"origin", "properties", "harvest_season", "cautions", "effects", "authenticity_guide"}
    ):
        branch = "clarify"
    else:
        branch = "retrieve"
    log_stage(state, "intent", branch=branch, topic=topic, has_entity=bool(resolution.get("herb_id")))
    return {"branch": branch, "topic": topic, "target_herb_id": resolution.get("herb_id")}


async def fetch_versions(state):
    try:
        return await asyncio.to_thread(versions)
    except (ImportError, OSError, ValueError, IndexError, TypeError) as error:
        raise KnowledgeError(503, "KNOWLEDGE_UNAVAILABLE", "知识语料或检索依赖暂不可用") from error


async def retrieve(state: RagState):
    version, documents = await fetch_versions(state)
    try:
        claims, related, counts = await asyncio.to_thread(
            retrieve_evidence, state["question"], state.get("target_herb_id"),
            state.get("topic"), version, documents,
        )
    except KnowledgeError:
        raise
    except Exception as error:
        log_stage(state, "retrieval_failure", error_type=type(error).__name__)
        raise KnowledgeError(503, "KNOWLEDGE_UNAVAILABLE", "知识索引暂不可用") from error
    log_stage(state, "retrieval", **counts)
    return {"evidence": claims, "related": related, "version": version, "documents": documents}


def check_evidence(state: RagState):
    valid = [claim for claim in state["evidence"] if claim["chunk_ids"] and all(
        key in state["documents"] for key in claim["chunk_ids"]
    )]
    log_stage(state, "evidence_check", supported=len(valid))
    return {"evidence": valid, "branch": "generate" if valid else "insufficient_evidence"}


def result(state, status, answer, claims=(), citations=(), related=()):
    return {
        "status": status, "answer": answer, "claims": list(claims), "citations": list(citations),
        "related_formula_ids": list(related), "active_herb_id": state.get("active_herb_id"),
        "context_revision": state["context_revision"], **state["version"],
    }


async def limit_answer(state: RagState):
    if "version" not in state:
        version, _ = await fetch_versions(state)
        state = {**state, "version": version}
    branch = state["branch"]
    answer = MESSAGES[branch]
    if branch == "insufficient_evidence" and state.get("topic") == "cautions":
        answer = "当前资料暂无记录。"
    return {"result": result(state, branch, answer)}


async def generate(state: RagState):
    generator = configured_generator()
    selection = await generator.choose(state["question"], state["evidence"])
    log_stage(state, "generation", adapter=type(generator).__name__, accepted=len(selection))
    if not selection:
        return {"result": result(state, "insufficient_evidence", MESSAGES["insufficient_evidence"])}
    claims = [state["evidence"][index] for index in selection]
    keys = dict.fromkeys(key for claim in claims for key in claim["chunk_ids"])
    citations = [
        {key: value for key, value in state["documents"][chunk].items()
         if key not in {"entity_ids", "content_sha256"}}
        for chunk in keys
    ]
    related = [
        formula_id for formula_id in state["related"]
        if any(formula_id in state["documents"][key]["entity_ids"] for key in keys)
    ]
    answer = "\n".join([*(claim["text"] for claim in claims), DISCLAIMER])
    return {"result": result(state, "answered", answer, claims, citations, related)}


def build_workflow():
    flow = StateGraph(RagState)
    flow.add_node("intent", classify)
    flow.add_node("retrieve", retrieve)
    flow.add_node("evidence", check_evidence)
    flow.add_node("generate", generate)
    flow.add_node("limit_answer", limit_answer)
    flow.add_edge(START, "intent")
    flow.add_conditional_edges("intent", lambda state: state["branch"], {
        "retrieve": "retrieve", "refused": "limit_answer", "clarify": "limit_answer",
    })
    flow.add_edge("retrieve", "evidence")
    flow.add_conditional_edges("evidence", lambda state: state["branch"], {
        "generate": "generate", "insufficient_evidence": "limit_answer",
    })
    flow.add_edge("generate", END)
    flow.add_edge("limit_answer", END)
    return flow.compile()
