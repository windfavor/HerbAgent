import os
import re
from pathlib import Path

from .catalog import normalize_name
from .database import graph_version, load_herb_card, read_knowledge
from .formulas import find_formulas, load_formula
from .graph import walk_graph
from .herbs import KnowledgeError

MEDICAL = re.compile(
    r"(适合我|適合我|根据我的|根據我的|新方|加减方|加減方|自拟方|自擬方|剂量|劑量|开方|開方|开药|開藥|处方推荐|處方推薦|给我.*(?:配方|方子|配药)|"
    r"(?:我|家人|孩子|孕妇|孕婦|宝宝|寶寶).{0,18}(?:吃|用(?!途|于|於|法|来|來|以)|服|治|调理|調理)|"
    r"(?:吃|喝|服|用|煎|泡).{0,6}(?:多少|几克|幾克|几次|幾次|几片|幾片)|"
    r"(?:能|可以|能不能|可不可以|适合|適合|是否).{0,5}(?:吃|喝|服用|食用|用藥|用药)|"
    r"怎么(?:吃|喝|用药|服|煎|治)|怎麼(?:吃|喝|用藥|服|煎|治)|治我的|配什么药|配什麼藥|(?:不舒服|咳嗽|发烧|發燒|头痛|頭痛).{0,8}(?:怎么办|怎麼辦)|"
    r"(?:用量|吃法|服法|煎法|用法用量)|"
    r"(?:个人|個人|患者|小孩|儿童|兒童|产妇|產婦).{0,12}(?:用药|用藥|服用))"
)
TOPICS = {
    "properties": r"性味|归经|歸經|性寒|性温|性溫|寒凉|寒涼",
    "origin": r"基原|来源植物|學名|学名|药用部位|藥用部位|鲜干|鮮乾|干燥|乾燥",
    "cautions": r"配伍|禁忌|注意事项|注意事項",
    "authenticity_guide": r"鉴别|鑑別|真伪|真偽|性状|性狀|辨别|辨別",
    "harvest_season": r"采集|採集|采收|採收|季节|季節",
    "classic": r"伤寒论|傷寒論|古籍|原文|卷[一二三四五六七八九十]",
    "graph": r"图谱|圖譜|关系|關係|方剂|方劑|哪些方|收录在哪",
    "effects": r"传统功效|傳統功效|功效|功能|传统用途|傳統用途",
}
OVERVIEW = re.compile(r"介绍|介紹|资料|資料|记载|記載|知识卡|知識卡|是什么|是什麼")
FOLLOW_UP = re.compile(r"^(那|那么|那麼|它|此药|此藥|还有|還有|接着|接著|再说|再說|刚才|剛才|上一|出处|出處|为什么|為什麼)")
HERB_REFERENCE = re.compile(r"(?:^|[，,。])(?:那(?:么|麼)?[，, ]*)?(?:它|此药|此藥|该药材|該藥材|这味药|這味藥)")
FORMULA_LIST = re.compile(r"方[剂劑]|哪些方|有什[么麼]方|哪[几幾]首方|方子")
SOURCE_REQUEST = re.compile(r"(?:那[么麼]?[，, ]*)?(?:(?:它|此药|此藥)的)?(?:原文|出处|出處)(?:呢|在哪里|在哪裡)?[？?]?")
FORMULA_REFERENCE = re.compile(r"前者|后者|後者|这[首个]方|這[首個]方|这[几两]首方|這[幾兩]首方|这几方|這幾方")
FORMULA_LIMIT = 4
FORMULA_COMPARISON = re.compile(r"比较|比較|对比|對比|区别|區別|差异|差異|异同|異同|一样|一樣")
SIMPLIFIED = str.maketrans("傷論湯黃藥臟陽陰經參薑歸術瀉梔棗錄稱調氣龍溫風熱脈", "伤论汤黄药脏阳阴经参姜归术泻栀枣录称调气龙温风热脉")


def topic_for(question: str, history: list) -> str | None:
    if history and SOURCE_REQUEST.fullmatch(question):
        return history[-1]["topic"]
    for name, pattern in TOPICS.items():
        if re.search(pattern, question):
            return name
    if FOLLOW_UP.match(question) and history:
        return history[-1]["topic"]
    if OVERVIEW.search(question):
        return "overview"
    return None


def resolve_herb(question: str, active_id: str | None) -> dict:
    query = normalize_name(question)
    with read_knowledge() as db:
        names = db.execute("""
            SELECT herb_id, name AS term FROM herbs
            UNION ALL
            SELECT a.herb_id, a.alias FROM herb_aliases AS a JOIN chunks c USING (chunk_id)
            WHERE c.license_status='verified_for_display'
        """).fetchall()
    positions = []
    for row in names:
        term = normalize_name(row["term"])
        if len(term) >= 2:
            positions.extend((match.start(), match.end(), row["herb_id"])
                             for match in re.finditer(re.escape(term), query))
    chosen = {
        key for left, right, key in positions
        if not any(a <= left and right <= b and (a, b) != (left, right) for a, b, _ in positions)
    }
    if len(chosen) > 1 or (active_id and chosen and active_id not in chosen):
        return {"ambiguous": True}
    return {"ambiguous": False, "herb_id": active_id or next(iter(chosen), None)}


def formula_targets(question: str):
    query = normalize_name(question).translate(SIMPLIFIED)
    with read_knowledge() as db:
        rows = db.execute("SELECT formula_id, name FROM formulas ORDER BY formula_id")
        matches = sorted(
            (match.start(), match.end(), row["formula_id"])
            for row in rows
            for match in re.finditer(re.escape(normalize_name(row["name"]).translate(SIMPLIFIED)), query)
        )
        topics = [
            row["label"] for row in db.execute("SELECT label FROM graph_entities WHERE type = 'Topic' ORDER BY id")
            if normalize_name(row["label"]).translate(SIMPLIFIED) in query
        ] if FORMULA_LIST.search(question) else []
    longest = [(left, right, key) for left, right, key in matches if not any(
        a <= left and right <= b and (a, b) != (left, right) for a, b, _ in matches
    )]
    ids = list(dict.fromkeys(key for _, _, key in longest))
    spans = [(left, right) for left, right, _ in longest]
    remainder = "".join(char if not any(a <= i < b for a, b in spans) else " " for i, char in enumerate(query))
    unknown_formula = bool(re.search(r"[\u3400-\u9fff]{1,24}[汤丸散丹膏](?=方|的|[\s、和与及或，。？！?！]|$)", remainder))
    ambiguous = len(set(spans)) < len(longest)
    return ids, topics, ambiguous, unknown_formula


def named_formula_evidence(db, ids, documents, compare):
    lines, names, groups, sources = [], [], [], []
    for key in ids:
        formula = load_formula(db, key)
        if formula is None:
            return []
        refs = [formula["source"], *(item["source"] for item in formula["items"])]
        if any(ref["chunk_id"] not in documents for ref in refs):
            return []
        name = formula["name"]
        names.append(name)
        groups.append({item["herb_id"]: item["name"] for item in formula["items"]})
        composition = "、".join(item["raw_name"] for item in formula["items"])
        lines.append(f"《{name}》的原方组成：{composition}。")
        sources.extend(refs)
    if compare:
        all_shared = set.intersection(*(set(group) for group in groups))
        shared = "、".join(name for key, name in groups[0].items() if key in all_shared) or "无"
        collective = "两方" if len(groups) == 2 else "各方"
        lines.append(f"按规范药材名比较，{collective}共有：{shared}。")
        for index, (name, group) in enumerate(zip(names, groups)):
            others = set.union(*(set(item) for i, item in enumerate(groups) if i != index))
            unique = "、".join(label for key, label in group.items() if key not in others) or "无"
            lines.append(f"《{name}》独有：{unique}。")
    claims = []
    add_claim(claims, "\n".join(lines), sources)
    return claims


def formula_query_evidence(version, documents, ids, herb_id, topic, compare):
    with read_knowledge() as db:
        if graph_version(db) != version["graph_version"]:
            raise KnowledgeError(503, "KNOWLEDGE_UNAVAILABLE", "知识版本已变化，请重试")
        if ids:
            return named_formula_evidence(db, ids, documents, compare), ids
        claims, related = [], []
        for formula in find_formulas(db, herb_id, normalize_name(topic or ""), FORMULA_LIMIT):
            refs = [formula["source"]]
            for path in formula["paths"]:
                for edge in path["edges"]:
                    refs.extend(edge["sources"])
            if any(ref["chunk_id"] not in documents for ref in refs):
                continue
            name = formula["name"]
            paths = dict.fromkeys(" → ".join(node["label"] for node in path["nodes"]) for path in formula["paths"])
            add_claim(claims, f"《{name}》：{formula['reason']}（{'；'.join(paths)}）。", refs)
            related.append(formula["formula_id"])
        return claims, related


def terms(text: str) -> set[str]:
    normalized = normalize_name(text).translate(SIMPLIFIED)
    segments = re.findall(r"[\u3400-\u9fff]+|[a-z0-9]{3,}", normalized)
    return {
        segment[i:i + 4]
        for segment in segments for i in range(len(segment) - 3)
    }


def versions():
    # RAG dependencies are optional for installations that only run recognition/cards.
    from .vector_probe import index_metadata, load_corpus
    version, docs = load_corpus()
    if not docs:
        raise KnowledgeError(503, "KNOWLEDGE_UNAVAILABLE", "知识语料暂不可用")
    meta = index_metadata(version, docs)
    return {"graph_version": version, "corpus_version": meta["corpus_version"],
            "index_version": meta["index_version"]}, docs


def add_claim(claims, text, sources):
    keys = sorted({source["chunk_id"] for source in sources})
    if text and keys:
        claims.append({"text": text, "chunk_ids": keys})


def retrieve_evidence(question: str, herb_id: str | None, topic: str | None, version: dict, documents: dict):
    from .vector_probe import INDEX_DIR, MODEL_DIR, search

    card = load_herb_card(herb_id) if herb_id else None
    if herb_id and (not card or card["graph_version"] != version["graph_version"]):
        raise KnowledgeError(503, "KNOWLEDGE_UNAVAILABLE", "知识版本已变化，请重试")
    query = " ".join(part for part in [card["name"] if card else None, topic_hint(topic), question] if part)
    vector = search(
        query, 12,
        Path(os.environ.get("HERBAGENT_MODEL_DIR") or MODEL_DIR),
        Path(os.environ.get("HERBAGENT_INDEX_DIR") or INDEX_DIR),
        snapshot=(version["graph_version"], documents),
    )
    if vector["index"]["index_version"] != version["index_version"]:
        raise KnowledgeError(503, "KNOWLEDGE_UNAVAILABLE", "知识索引版本不一致")

    query_terms = terms(query)
    keyword = {
        key: len(query_terms & terms(doc["locator"]["label"] + " " + doc["excerpt"]))
        for key, doc in documents.items()
    }
    ranks = {doc["chunk_id"]: rank for rank, doc in enumerate(vector["hits"], 1)}
    claims = []
    graph = {"nodes": [], "edges": []}
    with read_knowledge() as db:
        if graph_version(db) != version["graph_version"]:
            raise KnowledgeError(503, "KNOWLEDGE_UNAVAILABLE", "知识版本已变化，请重试")
        if herb_id:
            graph = walk_graph(db, herb_id, 1)

    if card:
        if topic in ("origin", "overview"):
            for row in card["origins"]:
                name = row["botanical_name"]
                scientific = f"（{row['scientific_name']}）" if row["scientific_name"] else ""
                part = f"，药用部位为{row['medicinal_part']}" if row["medicinal_part"] else ""
                shape = {"fresh": "鲜品", "dried": "干燥品", "processed": "加工品"}.get(row["material_state"])
                text = f"资料列出的基原植物为{name}{scientific}{part}"
                if shape:
                    text += f"，记载的药材形态为{shape}"
                if row["scope"]:
                    text += f"（资料范围：{row['scope']}）"
                add_claim(claims, text + "。", row["sources"])
        for fact in card["facts"]:
            if fact["field"] == topic or topic == "overview" and fact["field"] in ("properties", "effects"):
                value = fact["value"]
                text = value["text"] + (f"（资料范围：{value['scope']}）" if value.get("scope") else "")
                add_claim(claims, text, fact["sources"])

    if topic == "classic" and not claims:
        for key in sorted(keyword, key=lambda k: (-keyword[k], ranks.get(k, 99), k)):
            doc = documents[key]
            if (keyword[key] >= 2 and doc["kind"] == "classic_original"
                    and (not herb_id or herb_id in doc["entity_ids"] or card["name"] in doc["excerpt"])):
                add_claim(claims, f"古籍片段记载：「{doc['excerpt']}」", [doc])
                break
    claims = [claim for claim in claims if all(key in documents for key in claim["chunk_ids"])]
    claims.sort(key=lambda claim: (
        -max(keyword[key] for key in claim["chunk_ids"]),
        min(ranks.get(key, 99) for key in claim["chunk_ids"]),
    ))
    return claims[:8], [], {"keyword_hits": sum(score > 0 for score in keyword.values()),
                                     "vector_hits": len(ranks), "graph_edges": len(graph["edges"])}


def topic_hint(topic):
    return {
        "origin": "基原 药用部位", "properties": "性味 归经", "effects": "传统功效",
        "cautions": "配伍 注意事项", "authenticity_guide": "鉴别 性状", "harvest_season": "采集季节",
    }.get(topic, "")
