import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from src.knowledge import rules
from src.knowledge.import_data import import_data
from src.main import app


class FormulaIntegration(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.database = Path(temp.name) / "knowledge.sqlite3"
        import_data(self.database)
        env = patch.dict(os.environ, {"HERBAGENT_KNOWLEDGE_DB_PATH": str(self.database)})
        env.start()
        self.addCleanup(env.stop)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def response(self, path, status=200, code="OK", **params):
        result = self.client.get("/api/v1/" + path, params=params)
        self.assertEqual(result.status_code, status, result.text)
        self.assertEqual(result.json()["code"], code)
        return result.json()["data"]

    def test_formula_queries_and_provenance(self):
        herb = self.response("formulas", herb_id="herb_guizhi", limit=10)
        topic = self.response("formulas", topic=" 温通经脉 ", limit=10)
        both = self.response("formulas", herb_id="herb_guizhi", topic="温通经脉", limit=10)
        self.assertTrue(herb["items"] and topic["items"] and both["items"])
        self.assertTrue(all(len(path["edges"]) == 2 for item in topic["items"] for path in item["paths"]))
        for item in both["items"]:
            paths = item["paths"]
            self.assertEqual(paths[0]["nodes"][-1]["id"], "herb_guizhi")
            self.assertTrue(any(path["nodes"][-1]["label"] == "温通经脉" for path in paths))
            for path in paths:
                self.assertEqual(path["edge_ids"], [edge["id"] for edge in path["edges"]])
                for start, edge, end in zip(path["nodes"], path["edges"], path["nodes"][1:]):
                    self.assertEqual((start["id"], end["id"]), (edge["from_id"], edge["to_id"]))
        item = both["items"][0]
        detail = self.response("formulas/" + item["formula_id"])
        self.assertEqual(detail["items"], item["items"])
        self.assertEqual(detail["usage_notice"], both["usage_notice"])
        self.assertIn(detail["cautions"]["status"], {"recorded", "no_record"})
        for source in [detail["source"], *(entry["source"] for entry in detail["items"])]:
            excerpt = self.response(f"sources/{source['source_id']}/chunks/{source['chunk_id']}")
            self.assertEqual(excerpt["locator"], source["locator"])
            self.assertTrue(excerpt["excerpt"])
        for bad in ("不存在", "温通"):
            self.assertEqual(self.response("formulas", topic=bad)["items"], [])
        self.assertEqual(self.response("formulas", herb_id="demo_mint")["items"], [])
        self.assertEqual(self.response("formulas", herb_id="demo_mint", topic="温通经脉")["items"], [])
        self.response("formulas", 404, "NOT_FOUND", herb_id="missing")
        self.response("formulas/missing", 404, "NOT_FOUND")
        self.response("formulas", 400, "INVALID_ARGUMENT", question="新增一个方子")
        self.response("formulas", 400, "INVALID_ARGUMENT", limit=11)

    def test_graph_exploration_from_formula_and_empty_entity(self):
        root = self.response("graph", herb_id="herb_renshen", max_hops=1)
        formula = next(node for node in root["nodes"] if node["label"] == "白虎加人参汤")
        branch = self.response("graph/nodes/" + formula["id"], max_hops=1)
        nodes = {node["id"] for node in branch["nodes"]}
        self.assertEqual(len(nodes), len(branch["nodes"]))
        self.assertTrue({"herb_renshen", "herb_shigao", "herb_jingmi"} <= nodes)
        for edge in branch["edges"]:
            self.assertEqual(edge["from_id"], formula["id"])
            self.assertEqual(edge["type"], "CONTAINS")
            self.assertTrue(edge["sources"])
        expanded = self.response("graph/nodes/" + formula["id"], max_hops=2)
        self.assertGreater(len(expanded["nodes"]), len(nodes))
        self.assertEqual(self.response("graph/nodes/tw_thp4_2021")["edges"], [])
        self.response("graph/nodes/unknown", 404, "NOT_FOUND")

    def test_rule_counts_filter_and_empty_results(self):
        result = self.response("association-rules", limit=100)
        self.assertEqual(result["n_transactions"], 30)
        self.assertEqual(len(result["rules"]), 53)
        self.assertEqual(result["rules"], sorted(result["rules"], key=rules.rule_order))
        self.assertEqual(len({rule["rule_id"] for rule in result["rules"]}), 53)
        selected = self.response("association-rules", herb_id="herb_baizhu", limit=100)
        self.assertEqual(selected["n_transactions"], 30)
        self.assertEqual(selected["rules"], [
            rule for rule in result["rules"] if "herb_baizhu" in rule["lhs"] + rule["rhs"]
        ])
        self.assertEqual(self.response("association-rules", herb_id="demo_mint")["empty_reason"], "filter_no_match")
        self.response("association-rules", 404, "NOT_FOUND", herb_id="missing")
        report = json.loads(rules.RULES_PATH.read_text(encoding="utf-8"))
        self.assertEqual(len(report["candidate_rules"]), 122)
        baskets = {item["formula_id"]: set(item["herb_ids"]) for item in report["transactions"]}
        self.assertEqual(len(baskets), 30)
        for rule in report["candidate_rules"]:
            lhs, rhs = set(rule["lhs"]), set(rule["rhs"])
            n_lhs = sum(lhs <= basket for basket in baskets.values())
            n_rhs = sum(rhs <= basket for basket in baskets.values())
            support_ids = [key for key, basket in baskets.items() if (lhs | rhs) <= basket]
            count = len(support_ids)
            self.assertEqual((n_lhs, n_rhs, count), (rule["n_lhs"], rule["n_rhs"], rule["n_union"]))
            self.assertEqual(support_ids, rule["formula_ids"])
            self.assertEqual(round(count / 30, 6), rule["support"])
            self.assertEqual(round(count / n_lhs, 6), rule["confidence"])
            self.assertEqual(round((count / n_lhs) / (n_rhs / 30), 6), rule["lift"])
        report.pop("mining_run_id")
        report["rules"] = []
        report["mining_run_id"] = "run_" + rules.digest(report)[:16]
        file = self.database.with_name("empty.json")
        file.write_text(json.dumps(report), encoding="utf-8")
        with patch.object(rules, "RULES_PATH", file):
            self.assertEqual(self.response("association-rules")["empty_reason"], "below_threshold")
            file.write_text("{}", encoding="utf-8")
            self.response("association-rules", 503, "RULES_UNAVAILABLE")
        with patch.object(rules, "RULES_PATH", file.with_name("missing.json")):
            self.response("association-rules", 503, "RULES_UNAVAILABLE")

    def test_snapshot_changes_and_withdrawn_evidence(self):
        import_data(self.database)
        with sqlite3.connect(self.database) as db:
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
            self.assertEqual(db.execute("SELECT count(*) FROM formulas").fetchone()[0], 30)
            db.execute("UPDATE formula_items SET raw_name = raw_name || 'X' WHERE position = 1")
            db.commit()
            self.response("association-rules", 503, "RULES_UNAVAILABLE")
            formula, chunk = db.execute("SELECT formula_id, chunk_id FROM formulas LIMIT 1").fetchone()
            db.execute("UPDATE chunks SET license_status = 'withdrawn' WHERE chunk_id = ?", (chunk,))
        self.response("formulas/" + formula, 404, "NOT_FOUND")
        self.response("association-rules", 503, "INSUFFICIENT_TRANSACTIONS")
