import argparse
import hashlib
import json
from itertools import combinations
from pathlib import Path

from .database import graph_version, read_knowledge

MIN_COUNT = 2
MIN_CONFIDENCE = 0.6
MIN_LIFT = 1.0
MAX_LEN = 2
METRIC_DECIMALS = 6


def export_transactions() -> tuple[str, list[dict]]:
    with read_knowledge() as db:
        return transactions_for(db)


def transactions_for(db, exclusions: dict[str, str] | None = None) -> tuple[str, list[dict]]:
    version = graph_version(db)
    rows = db.execute(
        """
        SELECT f.formula_id, f.name, f.version, f.chunk_id AS formula_chunk_id,
               i.item_id, i.position, i.raw_name, i.herb_id, i.chunk_id,
               r.edge_id, sc.license_status AS formula_license,
               ic.license_status AS item_license
        FROM formulas AS f
        JOIN chunks AS sc ON sc.chunk_id = f.chunk_id
        LEFT JOIN formula_items AS i ON i.formula_id = f.formula_id
        LEFT JOIN chunks AS ic ON ic.chunk_id = i.chunk_id
        LEFT JOIN relations AS r ON r.from_id = f.formula_id AND r.to_id = i.herb_id
        ORDER BY f.formula_id, i.position
        """
    )
    formulas = {}
    excluded = {}
    for row in rows:
        if row["edge_id"] is None:
            excluded[row["formula_id"]] = "missing_composition_or_graph_edge"
            continue
        if any(row[field] != "verified_for_display" for field in ("formula_license", "item_license")):
            excluded[row["formula_id"]] = "evidence_not_available_for_display"
            continue
        formula = formulas.setdefault(
            row["formula_id"], {
                "formula_id": row["formula_id"], "name": row["name"], "version": row["version"],
                "chunk_id": row["formula_chunk_id"], "items": [],
            },
        )
        formula["items"].append({
            field: row[field] for field in
            ("item_id", "position", "raw_name", "herb_id", "chunk_id", "edge_id")
        })
    for formula in formulas.values():
        formula["herb_ids"] = sorted({item["herb_id"] for item in formula["items"]})
    if exclusions is not None:
        exclusions.update(excluded)
    return version, [formula for key, formula in formulas.items() if key not in excluded]


def frequent_itemsets(baskets: dict[str, set[str]]) -> dict[tuple[str, ...], list[str]]:
    items = sorted(set().union(*baskets.values()))
    candidates = [(item,) for item in items]
    frequent = {}
    for size in range(1, MAX_LEN + 1):
        level = {}
        for candidate in candidates:
            itemset = set(candidate)
            supporting_ids = [key for key, basket in baskets.items() if itemset <= basket]
            if len(supporting_ids) >= MIN_COUNT:
                level[candidate] = supporting_ids
        frequent.update(level)
        if not level or size == MAX_LEN:
            break
        joined = {
            tuple(sorted(set(left) | set(right)))
            for left, right in combinations(level, 2)
            if left[:-1] == right[:-1]
        }
        candidates = sorted(
            itemset for itemset in joined
            if all(subset in level for subset in combinations(itemset, size))
        )
    return frequent


def mine_rules(baskets: dict[str, set[str]]) -> dict:
    count = len(baskets)
    if count < MIN_COUNT:
        raise ValueError("Too few transactions to run the T04 pilot thresholds")
    frequent = frequent_itemsets(baskets)
    candidates, rules = [], []
    for itemset, supporting_ids in frequent.items():
        for lhs_size in range(1, len(itemset)):
            for lhs in combinations(itemset, lhs_size):
                rhs = tuple(item for item in itemset if item not in lhs)
                n_lhs, n_rhs, n_union = len(frequent[lhs]), len(frequent[rhs]), len(supporting_ids)
                support = n_union / count
                confidence = n_union / n_lhs
                lift = confidence / (n_rhs / count)
                rule = {
                    "lhs": list(lhs), "rhs": list(rhs), "n_lhs": n_lhs, "n_rhs": n_rhs,
                    "n_union": n_union, "support": round(support, METRIC_DECIMALS),
                    "confidence": round(confidence, METRIC_DECIMALS),
                    "lift": round(lift, METRIC_DECIMALS), "formula_ids": supporting_ids,
                }
                candidates.append(rule)
                if confidence >= MIN_CONFIDENCE and lift >= MIN_LIFT:
                    rules.append(rule)
    rules.sort(key=lambda r: (-r["lift"], -r["confidence"], -r["support"], r["lhs"], r["rhs"]))
    return {"candidate_rules": candidates, "rules": rules}


def transaction_sha256(transactions: list[dict]) -> str:
    snapshot = json.dumps(transactions, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(snapshot.encode("utf-8")).hexdigest()


def build_report(snapshot: tuple[str, list[dict]] | None = None) -> dict:
    graph_version, transactions = export_transactions() if snapshot is None else snapshot
    baskets = {row["formula_id"]: set(row["herb_ids"]) for row in transactions}
    transaction_digest = transaction_sha256(transactions)
    return {
        "algorithm": "Apriori",
        "implementation_version": "t04-v1",
        "graph_version": graph_version,
        "dataset_version": f"t04-shanghanlun-2607901-{transaction_digest[:12]}",
        "transaction_sha256": transaction_digest,
        "n_transactions": len(transactions),
        "scope": "T04 古籍方剂样本，统计仅解释本快照中的共现",
        "parameters": {"min_count": MIN_COUNT, "min_confidence": MIN_CONFIDENCE,
                       "min_lift": MIN_LIFT, "max_len": MAX_LEN, "metric_decimals": METRIC_DECIMALS},
        "transactions": transactions,
        **mine_rules(baskets),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Apriori on the T04 SQLite pilot.")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = json.dumps(build_report(), ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.write_text(result, encoding="utf-8")
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
