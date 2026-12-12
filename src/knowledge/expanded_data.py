import hashlib
import json

from .database import PROJECT_ROOT

GRAPH_VERSION = "graph_t04_poc_v3"


def import_expansion(db) -> None:
    path = PROJECT_ROOT / "data" / "graph" / "shanghanlun-expanded.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    source_id = data["source_id"]
    edition = db.execute("SELECT edition FROM sources WHERE source_id = ?", (source_id,)).fetchone()[0]
    db.executemany(
        "INSERT INTO herbs VALUES (?, ?) ON CONFLICT (herb_id) DO NOTHING",
        ((herb["herb_id"], herb["name"]) for herb in data["herbs"]),
    )
    db.executemany(
        """
        INSERT INTO chunks VALUES (?, ?, ?, ?, ?, ?, 'verified_for_display')
        ON CONFLICT (chunk_id) DO NOTHING
        """,
        (
            (c["chunk_id"], source_id, c["locator_label"], c["locator_anchor"], c["excerpt"],
             hashlib.sha256(c["excerpt"].encode("utf-8")).hexdigest())
            for c in data["chunks"]
        ),
    )
    for formula in data["formulas"]:
        formula_id = formula["formula_id"]
        chunk_id = formula["chunk_id"]
        db.execute(
            "INSERT INTO formulas VALUES (?, ?, ?, ?) ON CONFLICT (formula_id) DO NOTHING",
            (formula_id, formula["name"], edition, chunk_id),
        )
        db.executemany(
            "INSERT INTO formula_items VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (item_id) DO NOTHING",
            (
                (f"{formula_id}_{position}", formula_id, item["herb_id"], position, item["raw_name"], chunk_id)
                for position, item in enumerate(formula["items"], 1)
            ),
        )
    db.execute(
        """
        UPDATE knowledge_snapshot SET graph_version = ?
        WHERE singleton = 1 AND graph_version = 'graph_t04_poc_v2'
        """, (GRAPH_VERSION,),
    )
