import asyncio
import logging
import re
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from .catalog import USAGE_NOTICE
from .generation import configured_generator
from .herbs import KnowledgeError
from .rag_retrieval import (
    FORMULA_COMPARISON, FORMULA_LIMIT, FORMULA_LIST, FORMULA_REFERENCE, HERB_REFERENCE,
    MEDICAL, SOURCE_REQUEST, formula_query_evidence, formula_targets, resolve_herb,
    retrieve_evidence, topic_for, versions,
)

logger = logging.getLogger("uvicorn.error")
BRIEF_FOLLOW_UP = re.compile(r"(?:那[么麼]?[，, ]*)?(?:还有呢|還有呢|为什么|為什麼|继续|繼續|它呢|此药呢|此藥呢)[？?]?")
DOMAIN_TERMS = re.compile(
    r"中药|中藥|药材|藥材|药用|藥用|本草|方[剂劑]|伤寒论|傷寒論|古籍|"
    r"基原|植物来源|來源植物|药典|藥典|归经|歸經|性味|配伍|禁忌|"
    r"药性|藥性|采收|採收|采集季节|採集季節"
)
MESSAGES = {
    "refused": "这里只提供资料和科普，个人诊疗、开方、剂量或食用安全问题请咨询合格的专业人员。",
    "clarify": "请明确要查询的药材，或先在页面选择药材后再提问。",
    "insufficient_evidence": "目前收录的资料不足以回答这个问题。",
    "out_of_scope": "这里主要回答中药材、既有方剂和古籍记载。你可以试试问『桂枝汤由哪些药材组成？』",
    "clarify_formula": f"请提供库内方剂的完整名称；比较时可列出 2 至 {FORMULA_LIMIT} 首。",
    "clarify_formula_list": "请提供一味药材的名称，或提供一个库内主题（例如温通经脉）。",
}


class RagState(TypedDict, total=False):
    question: str
    active_herb_id: str | None
    context_revision: int
    history: list
    trace_id: str
    target_herb_id: str | None
    named_formula_ids: list[str]
    formula_topic: str | None
    compare_formulas: bool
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
    question = state["question"]
    active = state.get("active_herb_id")
    history = state.get("history", [])
    previous = history[-1] if history else {}
    formulas, topics, ambiguous_formula, unknown_formula = await asyncio.to_thread(formula_targets, question)
    compare = bool(FORMULA_COMPARISON.search(question) or len(formulas) > 1)
    formula_reference = FORMULA_REFERENCE.search(question)
    prior_formulas = previous.get("formula_ids", [])
    if not formulas and not unknown_formula and (formula_reference or prior_formulas and SOURCE_REQUEST.fullmatch(question)):
        formulas = prior_formulas
        if formula_reference and formula_reference.group() in {"前者", "后者", "後者"}:
            if len(formulas) != 2:
                return {"branch": "clarify_formula"}
            formulas = formulas[:1] if formula_reference.group() == "前者" else formulas[-1:]
        elif len(formulas) != 1 and formula_reference and formula_reference.group() in {"这首方", "這首方", "这个方", "這個方"}:
            return {"branch": "clarify_formula"}
        if not formulas:
            return {"branch": "clarify_formula"}
    if ambiguous_formula or (unknown_formula and (formulas or compare or formula_reference or FORMULA_LIST.search(question) or "组成" in question or "組成" in question)):
        return {"branch": "clarify_formula"}
    if formulas:
        if len(formulas) > FORMULA_LIMIT or compare and len(formulas) < 2:
            return {"branch": "clarify_formula"}
        log_stage(state, "intent", branch="retrieve", topic="formula", formulas=len(formulas))
        return {"branch": "retrieve", "topic": "formula", "named_formula_ids": formulas, "compare_formulas": compare}

    refers_back = bool(HERB_REFERENCE.search(question) or SOURCE_REQUEST.fullmatch(question))
    formula_list = bool(FORMULA_LIST.search(question))
    selected = active if not formula_list or not topics or refers_back else None
    resolution = await asyncio.to_thread(resolve_herb, question, None)
    explicit_herb = resolution.get("herb_id")
    if selected and explicit_herb and selected != explicit_herb:
        resolution["ambiguous"] = True
    elif not resolution["ambiguous"] and not explicit_herb:
        resolution["herb_id"] = selected
    if refers_back and history and not resolution.get("herb_id") and not resolution["ambiguous"]:
        resolution["herb_id"] = history[-1]["target_herb_id"]
    use_history = active or (refers_back and resolution.get("herb_id"))
    topic = topic_for(question, history if use_history else [])
    standalone_topic = topic_for(question, [])
    follow_up = bool(resolution.get("herb_id") and history) and (
        SOURCE_REQUEST.fullmatch(question) or BRIEF_FOLLOW_UP.fullmatch(question)
        or refers_back and standalone_topic in {
            "origin", "properties", "cautions", "effects", "authenticity_guide", "harvest_season",
        }
    )
    if not (explicit_herb or resolution["ambiguous"] or formula_list or DOMAIN_TERMS.search(question) or follow_up):
        log_stage(state, "intent", branch="out_of_scope")
        return {"branch": "out_of_scope"}
    if formula_list or (topic == "graph" and resolution.get("herb_id")):
        if resolution["ambiguous"] or len(topics) > 1 or not (resolution.get("herb_id") or topics):
            return {"branch": "clarify_formula_list"}
        return {"branch": "retrieve", "topic": "formula_list", "target_herb_id": resolution.get("herb_id"),
                "formula_topic": topics[0] if topics else None}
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
        if state.get("topic") in {"formula", "formula_list"}:
            claims, related = await asyncio.to_thread(
                formula_query_evidence, version, documents, state.get("named_formula_ids", []),
                state.get("target_herb_id"), state.get("formula_topic"), state.get("compare_formulas", False),
            )
            counts = {"formula_matches": len(related)}
        else:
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
    if branch == "insufficient_evidence":
        if state.get("topic") == "cautions":
            answer = "当前资料暂无记录。"
        elif state.get("topic") == "formula_list":
            answer = "当前知识库没有找到符合条件且有可展示出处的方剂。"
    return {"result": result(state, "clarify" if branch.startswith("clarify") or branch == "out_of_scope" else branch, answer)}


async def generate(state: RagState):
    if state.get("topic") in {"formula", "formula_list"}:
        selection = range(len(state["evidence"]))
        log_stage(state, "structured_answer", accepted=len(selection))
    else:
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
    answer = "\n".join([*(claim["text"] for claim in claims), USAGE_NOTICE])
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
        "clarify_formula": "limit_answer", "clarify_formula_list": "limit_answer", "out_of_scope": "limit_answer",
    })
    flow.add_edge("retrieve", "evidence")
    flow.add_conditional_edges("evidence", lambda state: state["branch"], {
        "generate": "generate", "insufficient_evidence": "limit_answer",
    })
    flow.add_edge("generate", END)
    flow.add_edge("limit_answer", END)
    return flow.compile()
