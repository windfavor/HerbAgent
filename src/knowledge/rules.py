import argparse
import hashlib
import json
import platform
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

from .apriori import build_report, transaction_sha256, transactions_for
from .catalog import USAGE_NOTICE
from .database import PROJECT_ROOT, read_knowledge
from .herbs import KnowledgeError

RULES_PATH = PROJECT_ROOT / "data" / "rules.json"
MIN_TRANSACTIONS = 30
PUBLIC_FIELDS = (
    "dataset_version", "rules_version", "mining_run_id", "graph_version",
    "n_transactions", "data_scope", "generated_at", "parameters",
)


def digest(value) -> str:
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def publish(path: Path) -> None:
    exclusions = {}
    with read_knowledge() as db:
        snapshot = transactions_for(db, exclusions)
    if len(snapshot[1]) < MIN_TRANSACTIONS:
        raise ValueError("T09 requires at least 30 effective transactions")
    report = build_report(snapshot)
    for rule in report["rules"]:
        rule["rule_id"] = "rule_" + digest([rule["lhs"], rule["rhs"]])[:16]
    report["rules"].sort(key=rule_order)
    report.update(
        rules_version="t09-v1-" + digest([report["transaction_sha256"], report["parameters"]])[:12],
        generated_at=datetime.now(timezone.utc).isoformat(),
        data_scope="《伤寒论》古籍方剂样本，按规范药材 ID 在各方内部去重",
        command="python -m src.knowledge.rules",
        exclusions=exclusions,
        python_version=platform.python_version(),
        sqlite_version=sqlite3.sqlite_version,
    )
    report["mining_run_id"] = "run_" + digest(report)[:16]
    with NamedTemporaryFile(dir=path.parent, delete=False, mode="w", encoding="utf-8") as file:
        temporary = Path(file.name)
        try:
            sections = []
            for key, value in report.items():
                encoded = json.dumps(value, ensure_ascii=False)
                if key in {"transactions", "candidate_rules", "rules"} and value:
                    rows = [json.dumps(row, ensure_ascii=False) for row in value]
                    encoded = "[\n    " + ",\n    ".join(rows) + "\n  ]"
                sections.append(f'  "{key}": {encoded}')
            file.write("{\n" + ",\n".join(sections) + "\n}\n")
            file.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def rule_order(rule):
    return (-rule["lift"], -rule["confidence"], -rule["support"], rule["rule_id"])


def load_rules(db, herb_id: str | None, limit: int) -> dict:
    version, transactions = transactions_for(db)
    count = len(transactions)
    if count < MIN_TRANSACTIONS:
        raise KnowledgeError(503, "INSUFFICIENT_TRANSACTIONS", "有效方剂事务不足")
    try:
        report = json.loads(RULES_PATH.read_text(encoding="utf-8"))
        metadata = {key: report[key] for key in PUBLIC_FIELDS}
        run_id = report.pop("mining_run_id")
        if (
            run_id != "run_" + digest(report)[:16]
            or report["graph_version"] != version
            or report["n_transactions"] != count
            or report["transaction_sha256"] != transaction_sha256(transactions)
        ):
            raise ValueError("Unavailable rule snapshot")
        rules = sorted(report["rules"], key=rule_order)
        selected = [
            rule for rule in rules
            if herb_id is None or herb_id in rule["lhs"] or herb_id in rule["rhs"]
        ]
    except (OSError, ValueError, TypeError, KeyError) as error:
        raise KnowledgeError(503, "RULES_UNAVAILABLE", "规则结果暂不可用") from error
    return {
        **metadata,
        "rules": selected[:limit],
        "empty_reason": None if selected else "filter_no_match" if rules else "below_threshold",
        "usage_notice": USAGE_NOTICE,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Publish the T09 association-rule snapshot.")
    parser.add_argument("--output", type=Path, default=RULES_PATH)
    publish(parser.parse_args().output)
