import json
import os
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

SOURCE_COLUMNS = """
    s.source_id, c.chunk_id, s.title, s.edition, s.kind, c.locator_label, c.locator_anchor
"""


def knowledge_db_path() -> Path:
    default = PROJECT_ROOT / ".herbagent" / "knowledge.sqlite3"
    return Path(os.environ.get("HERBAGENT_KNOWLEDGE_DB_PATH") or default)


def source_ref(row: sqlite3.Row) -> dict:
    return {
        "source_id": row["source_id"],
        "chunk_id": row["chunk_id"],
        "title": row["title"],
        "edition": row["edition"],
        "kind": row["kind"],
        "locator": {"label": row["locator_label"], "anchor": row["locator_anchor"]},
    }


@contextmanager
def read_knowledge():
    db_uri = knowledge_db_path().resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(db_uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        yield db


def load_herb_card(herb_id: str) -> dict | None:
    with read_knowledge() as db:
        snapshot = db.execute("SELECT graph_version FROM knowledge_snapshot").fetchone()
        if snapshot is None:
            raise sqlite3.DatabaseError("Knowledge snapshot has not been imported")

        herb = db.execute(
            """
            SELECT herb_id, name FROM herbs
            WHERE herb_id = COALESCE(
                (SELECT herb_id FROM herb_route_ids WHERE route_id = ?), ?
            )
            """, (herb_id, herb_id),
        ).fetchone()
        if herb is None:
            return None

        origins = db.execute(
            f"""
            SELECT t.taxon_id, t.botanical_name, t.scientific_name,
                   p.part_id, p.name AS medicinal_part, o.material_state, o.scope,
                   {SOURCE_COLUMNS}
            FROM herb_origins AS o
            JOIN taxa AS t ON t.taxon_id = o.taxon_id
            LEFT JOIN parts AS p ON p.part_id = o.part_id
            JOIN chunks AS c ON c.chunk_id = o.chunk_id
            JOIN sources AS s ON s.source_id = c.source_id
            WHERE o.herb_id = ? AND c.license_status = 'verified_for_display'
            ORDER BY o.relation_id
            """, (herb["herb_id"],),
        )
        origin_fields = (
            "taxon_id", "botanical_name", "scientific_name",
            "part_id", "medicinal_part", "material_state", "scope",
        )
        origin_cards = [
            {**{field: row[field] for field in origin_fields}, "sources": [source_ref(row)]}
            for row in origins
        ]

        evidence = db.execute(
            f"""
            SELECT f.fact_id, f.field, f.value_json, {SOURCE_COLUMNS}
            FROM facts AS f
            JOIN fact_evidence AS e ON e.fact_id = f.fact_id
            JOIN chunks AS c ON c.chunk_id = e.chunk_id
            JOIN sources AS s ON s.source_id = c.source_id
            WHERE f.herb_id = ? AND c.license_status = 'verified_for_display'
            ORDER BY f.fact_id, c.chunk_id
            """, (herb["herb_id"],),
        )
        facts = {}
        for row in evidence:
            fact_id = row["fact_id"]
            if fact_id not in facts:
                facts[fact_id] = {
                    "fact_id": fact_id, "field": row["field"],
                    "value": json.loads(row["value_json"]), "sources": [],
                }
            facts[fact_id]["sources"].append(source_ref(row))

        return {
            **dict(herb),
            "aliases": [],
            "origins": origin_cards,
            "facts": list(facts.values()),
            "graph_version": snapshot["graph_version"],
        }
