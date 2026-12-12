import hashlib
import sqlite3
import unicodedata

from .database import SOURCE_COLUMNS, fact_records, source_ref
from .graph import formula_caution_inferences

USAGE_NOTICE = "仅供既有资料学习，请勿用于个人诊疗、处方、剂量或食用安全判断。"


def normalize_name(name: str) -> str:
    return unicodedata.normalize("NFKC", name).strip().casefold()


def lookup_herbs(db, query: str, limit: int) -> dict:
    matches = {}
    for herb in db.execute("SELECT herb_id, name FROM herbs ORDER BY herb_id"):
        if normalize_name(herb["name"]) == query:
            matches[herb["herb_id"]] = {**dict(herb), "matched_name": herb["name"], "match_type": "canonical"}
    aliases = db.execute(
        """
        SELECT h.herb_id, h.name, a.alias
        FROM herb_aliases AS a JOIN herbs AS h USING (herb_id)
        JOIN chunks AS c USING (chunk_id)
        WHERE a.normalized_alias = ? AND c.license_status = 'verified_for_display'
        ORDER BY h.herb_id, a.alias, a.chunk_id
        """, (query,),
    )
    for row in aliases:
        matches.setdefault(row["herb_id"], {
            "herb_id": row["herb_id"], "name": row["name"],
            "matched_name": row["alias"], "match_type": "alias",
        })
    status = "ambiguous" if len(matches) > 1 else "matched" if matches else "no_match"
    return {"status": status, "items": list(matches.values())[:limit]}


def load_source(db, source_id: str, chunk_id: str) -> dict | None:
    row = db.execute(
        f"""
        SELECT {SOURCE_COLUMNS}, c.excerpt, c.content_sha256, c.license_status
        FROM chunks AS c JOIN sources AS s USING (source_id)
        WHERE c.source_id = ? AND c.chunk_id = ?
        """, (source_id, chunk_id),
    ).fetchone()
    if row is None:
        return None
    if row["license_status"] == "withdrawn":
        return {"license_status": "withdrawn"}
    if hashlib.sha256(row["excerpt"].encode("utf-8")).hexdigest() != row["content_sha256"]:
        raise sqlite3.DatabaseError("Source content hash mismatch")
    return {
        **source_ref(row), "excerpt": row["excerpt"], "content_sha256": row["content_sha256"],
        "license_status": row["license_status"],
    }


def load_cautions(db, herb_ids: set[str], formula_id: str | None) -> dict:
    direct = []
    for owner, fact in fact_records(db, field="cautions"):
        value = fact["value"]
        related = set(value.get("herb_ids", []))
        recorded_formula = value.get("formula_id")
        if formula_id:
            include = recorded_formula == formula_id
        elif len(herb_ids) == 1:
            include = recorded_formula is None and owner in herb_ids
        else:
            include = recorded_formula is None and len(related) >= 2 and related <= herb_ids
        if include:
            direct.append(fact)
    inferences = formula_caution_inferences(db, formula_id) if formula_id else []
    return {
        "cautions": {
            "status": "recorded" if direct or inferences else "no_record",
            "facts": direct, "inferences": inferences,
            "notice": "请核对资料所列适用条件。" if direct or inferences else "当前资料暂无记录",
        },
        "usage_notice": USAGE_NOTICE,
    }
