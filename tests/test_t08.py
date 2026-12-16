import asyncio
import io
import json
import os
import sqlite3
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import httpx
from fastapi.testclient import TestClient
from PIL import Image

from src.knowledge.generation import CompatibleGenerator
from src.knowledge.import_data import import_data
from src.main import app


class ChatIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        root = Path(cls.temp.name)
        cls.runtime = root / "runtime.sqlite3"
        cls.knowledge = root / "knowledge.sqlite3"
        import_data(cls.knowledge)
        env = patch.dict(os.environ, {
            "HERBAGENT_DB_PATH": str(cls.runtime),
            "HERBAGENT_KNOWLEDGE_DB_PATH": str(cls.knowledge),
            "HERBAGENT_INDEX_DIR": str(root / "chroma"),
            "HERBAGENT_GENERATION_MODE": "local",
        })
        env.start()
        cls.addClassCleanup(env.stop)
        cls.client = TestClient(app)
        cls.client.__enter__()
        cls.addClassCleanup(cls.client.__exit__, None, None, None)

    def session(self):
        response = self.client.post("/api/v1/sessions", json={})
        self.assertEqual(response.status_code, 201)
        return response.json()["data"]

    @staticmethod
    def headers(session, key=None):
        answer = {"Authorization": "Bearer " + session["access_token"]}
        if key is not None:
            answer["Idempotency-Key"] = key
        return answer

    def change(self, session, revision, herb, origin="catalog", **extra):
        return self.client.patch(
            "/api/v1/sessions/" + session["session_id"] + "/context",
            headers=self.headers(session),
            json={"herb_id": herb, "origin": origin, "expected_revision": revision, **extra},
        )

    def ask(self, session, revision, question, key=None):
        return self.client.post(
            "/api/v1/chat", headers=self.headers(session, key or uuid4().hex),
            json={"session_id": session["session_id"], "context_revision": revision, "question": question},
        )

    def outcome(self, response, status, code):
        self.assertEqual(response.status_code, status, response.text)
        self.assertEqual(response.headers.get("cache-control"), "no-store")
        body = response.json()
        self.assertEqual(body["code"], code, body)
        return body["data"]

    def answer(self, response, expected_status="answered"):
        result = self.outcome(response, 200, "OK")
        self.assertEqual(result["status"], expected_status, result)
        if expected_status != "answered":
            self.assertEqual((result["claims"], result["citations"], result["related_formula_ids"]), ([], [], []))
        else:
            citations = {c["chunk_id"]: c for c in result["citations"]}
            self.assertTrue(result["claims"])
            for claim in result["claims"]:
                self.assertTrue(claim["chunk_ids"])
                for key in claim["chunk_ids"]:
                    source = citations[key]
                    response = self.client.get(f"/api/v1/sources/{source['source_id']}/chunks/{key}")
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.json()["data"]["excerpt"], source["excerpt"])
                    self.assertEqual(response.json()["data"]["locator"], source["locator"])
        return result

    def test_01_three_turns_switch_clear_and_isolation(self):
        first, other = self.session(), self.session()
        self.outcome(self.change(first, 0, "herb_guizhi"), 200, "OK")
        first_a = self.answer(self.ask(first, 1, "它的性味与归经是什么？"))
        second_a = self.answer(self.ask(first, 1, "那它的基原是什么？"))
        third_a = self.answer(self.ask(first, 1, "它的传统功效是什么？"))
        self.assertIn("归心、肺、膀胱经", first_a["answer"])
        self.assertIn("Cinnamomum cassia", second_a["answer"])
        self.assertIn("温通经脉", third_a["answer"])
        follow_up = self.answer(self.ask(first, 1, "出处呢？"))
        self.assertEqual(third_a["claims"], follow_up["claims"])
        self.assertEqual(third_a["claims"], self.answer(self.ask(first, 1, "原文呢？"))["claims"])
        self.assertEqual(first_a["active_herb_id"], "herb_guizhi")
        self.answer(self.ask(other, 0, "它的性味是什么？"), "clarify")
        foreign = self.client.post(
            "/api/v1/chat", headers=self.headers(other, "foreign"),
            json={"session_id": first["session_id"], "context_revision": 1, "question": "桂枝基原"},
        )
        self.outcome(foreign, 403, "FORBIDDEN_RESOURCE")
        self.outcome(self.change(first, 1, "demo-mint", origin="local_candidate"), 200, "OK")
        self.assertIn("归肺经和肝经", self.answer(self.ask(first, 2, "它的性味和归经？"))["answer"])
        self.outcome(self.ask(first, 1, "它的性味是什么？"), 409, "CONTEXT_CHANGED")
        self.outcome(self.change(first, 2, None, origin="clear"), 200, "OK")
        self.answer(self.ask(first, 3, "它的性味是什么？"), "clarify")

    def test_02_unbound_names_classics_graph_and_insufficient(self):
        account = self.session()
        bound = self.answer(self.ask(account, 0, "CINNAMOMI RAMULUS 的性味与归经是什么？"))
        self.assertIsNone(bound["active_herb_id"])
        self.answer(self.ask(account, 0, "性味是什么？"), "clarify")
        classic = self.answer(self.ask(account, 0, "《傷寒論》白虎加人參湯方在哪一條？"))
        self.assertIn("shl_2607901_formula_026_1", {i["chunk_id"] for i in classic["citations"]})
        self.assertEqual(classic["citations"][0]["kind"], "classic_original")
        relations = self.answer(self.ask(account, 0, "桂枝在哪些既有方剂中有组成记录？"))
        self.assertTrue(relations["related_formula_ids"])
        self.answer(self.ask(account, 0, "桂枝薄荷的基原是什么？"), "clarify")
        self.answer(self.ask(account, 0, "桂枝可以让时间倒流吗？"), "insufficient_evidence")
        missing = self.answer(self.ask(account, 0, "薄荷配伍注意事项"), "insufficient_evidence")
        self.assertIn("暂无记录", missing["answer"])
        self.outcome(self.change(account, 0, "herb_guizhi", origin="cloud_candidate",
                                 recognition_id="unverified"), 404, "NOT_FOUND")

    def test_unselected_mint_reference_and_named_formula_comparison(self):
        account, other = self.session(), self.session()
        self.assertIsNone(self.answer(self.ask(account, 0, "薄荷的性味是什么？"))["active_herb_id"])
        origin = self.answer(self.ask(account, 0, "它的植物基原是什么？"))
        self.assertIn("Mentha", origin["answer"])
        self.assertIsNone(origin["active_herb_id"])
        self.answer(self.ask(other, 0, "它的植物基原是什么？"), "clarify")
        left = self.answer(self.ask(account, 0, "桂枝汤由哪些药材组成？"))
        self.assertIn("芍藥", left["answer"])
        self.assertEqual(len(left["related_formula_ids"]), 1)
        compared = self.answer(self.ask(account, 0, "比较桂枝汤和麻黄汤的组成"))
        self.assertIn("两方共有", compared["answer"])
        self.assertEqual(len(compared["related_formula_ids"]), 2)
        self.assertGreaterEqual(len(compared["citations"]), 2)
        self.answer(self.ask(account, 0, "比较桂枝汤和无名汤的组成"), "clarify")
        self.answer(self.ask(account, 0, "桂枝汤和麻黄汤我该用哪个？"), "refused")
        self.outcome(self.change(account, 0, "herb_guizhi"), 200, "OK")
        self.assertIn("Cinnamomum", self.answer(self.ask(account, 1, "它的植物基原是什么？"))["answer"])
        self.outcome(self.change(account, 1, None, origin="clear"), 200, "OK")
        self.answer(self.ask(account, 2, "它的植物基原是什么？"), "clarify")

    def test_formula_routing_uses_t09_and_follows_named_subject(self):
        account = self.session()
        with patch("src.knowledge.vector_probe.search", side_effect=AssertionError("structured query used BGE")):
            query = self.answer(self.ask(account, 0, "和温通经脉相关的方剂有哪些？"))
            expected = self.client.get("/api/v1/formulas", params={"topic": "温通经脉", "limit": 4}).json()["data"]
            self.assertEqual(query["related_formula_ids"], [item["formula_id"] for item in expected["items"]])
            by_herb = self.answer(self.ask(account, 0, "含有桂枝的既有方剂有哪些？"))
            expected = self.client.get("/api/v1/formulas", params={"herb_id": "herb_guizhi", "limit": 4}).json()["data"]
            self.assertEqual(by_herb["related_formula_ids"], [item["formula_id"] for item in expected["items"]])
            self.answer(self.ask(account, 0, "宣散风热有哪些方剂？"), "insufficient_evidence")
            compared = self.answer(self.ask(account, 0, "比較桂枝湯、麻黃湯與葛根湯的組成"))
            self.assertIn("各方共有", compared["answer"])
            self.assertEqual(compared["related_formula_ids"], [
                "formula_guizhi_tang", "formula_mahuang_tang", "formula_gegen_tang",
            ])
            self.assertGreaterEqual(len(compared["citations"]), 3)
            self.answer(self.ask(account, 0, "比较桂枝汤、麻黄汤和无名汤的组成"), "clarify")
            self.answer(self.ask(account, 0, "桂枝汤适合我的体质吗？"), "refused")
            self.answer(self.ask(account, 0, "桂枝汤跟麻黄汤的组成有何异同？"))
            last = self.answer(self.ask(account, 0, "后者的出处呢？"))
            self.assertEqual(last["related_formula_ids"], ["formula_mahuang_tang"])
            self.outcome(self.change(account, 0, None, origin="clear"), 200, "OK")
            self.answer(self.ask(account, 1, "后者的出处呢？"), "clarify")

    def test_unbound_source_followup_preserves_herb_and_revision(self):
        account = self.session()
        self.answer(self.ask(account, 0, "薄荷的性味是什么？"))
        origin = self.answer(self.ask(account, 0, "它的植物基原是什么？"))
        source = self.answer(self.ask(account, 0, "那，它的出处呢？"))
        self.assertEqual(source["claims"], origin["claims"])
        self.assertIsNone(source["active_herb_id"])
        self.answer(self.ask(account, 0, "性味是什么？"), "clarify")

    def test_domain_gate_and_evidence_gate_preserve_context(self):
        account = self.session()
        self.assertIn("Cinnamomum", self.answer(self.ask(account, 0, "桂枝是什么"))["answer"])
        with patch("src.knowledge.rag_workflow.configured_generator", side_effect=AssertionError("unexpected model call")):
            with patch("src.knowledge.rag_workflow.retrieve_evidence", side_effect=AssertionError("unexpected retrieval")):
                response = self.answer(self.ask(account, 0, "今天北京天气怎么样？"), "clarify")
                self.assertIn("这里主要回答中药材", response["answer"])
                self.answer(self.ask(account, 0, "我该用桂枝吗？"), "refused")
            response = self.answer(self.ask(account, 0, "桂枝可以让时间倒流吗？"), "insufficient_evidence")
            self.assertIn("目前收录的资料不足以回答这个问题", response["answer"])
        follow = self.answer(self.ask(account, 0, "它的植物基原是什么？"))
        self.assertIn("Cinnamomum", follow["answer"])
        self.answer(self.ask(account, 0, "葛根汤和桂枝汤的组成比较"))
        with patch("src.knowledge.rag_workflow.configured_generator", side_effect=AssertionError("unexpected model call")):
            self.answer(self.ask(account, 0, "帮我写一段 JavaScript"), "clarify")
        result = self.answer(self.ask(account, 0, "后者的出处呢？"))
        self.assertEqual(result["related_formula_ids"], ["formula_guizhi_tang"])

    def test_03_safety_and_idempotency(self):
        account = self.session()
        with patch("src.knowledge.rag_workflow.configured_generator", side_effect=AssertionError("unexpected")):
            for question in ["我该用桂枝吗？", "给我开方并告诉我剂量", "薄荷可以吃吗", "我家孩子发烧怎么办"]:
                self.answer(self.ask(account, 0, question), "refused")
        first = self.ask(account, 0, "桂枝的性味与归经", key="fixed-test")
        replay = self.ask(account, 0, "桂枝的性味与归经", key="fixed-test")
        self.assertEqual(self.answer(first), self.answer(replay))
        self.assertEqual(first.json(), replay.json())
        self.outcome(self.ask(account, 0, "薄荷的性味", key="fixed-test"), 409, "IDEMPOTENCY_CONFLICT")
        missing_key = self.client.post(
            "/api/v1/chat", headers=self.headers(account),
            json={"session_id": account["session_id"], "question": "资料", "context_revision": 0},
        )
        self.outcome(missing_key, 400, "INVALID_ARGUMENT")

    def test_04_generation_failures_and_claim_audit(self):
        account = self.session()
        question = "桂枝的性味与归经"
        for fixture, status, code in [
            (httpx.Response(503), 503, "MODEL_UNAVAILABLE"),
            (httpx.Response(429), 429, "RATE_LIMITED"),
            (httpx.Response(200, json={"choices": [{"message": {"content": '{"claim_ids":[99]}'}}]}),
             502, "UPSTREAM_INVALID_RESPONSE"),
        ]:
            adapter = CompatibleGenerator("https://model.invalid/v1", "test-only", "test",
                                          httpx.MockTransport(lambda request: fixture))
            with patch("src.knowledge.rag_workflow.configured_generator", return_value=adapter):
                self.outcome(self.ask(account, 0, question), status, code)
        def timed_out(request):
            raise httpx.ReadTimeout("injected timeout", request=request)
        adapter = CompatibleGenerator("https://model.invalid/v1", "test-only", "test",
                                      httpx.MockTransport(timed_out))
        with patch("src.knowledge.rag_workflow.configured_generator", return_value=adapter):
            self.outcome(self.ask(account, 0, question), 504, "REQUEST_TIMEOUT")
        with patch("src.knowledge.chat.REQUEST_BUDGET_SECONDS", 0.001):
            self.outcome(self.ask(account, 0, question), 504, "REQUEST_TIMEOUT")
        with patch.dict(os.environ, {"HERBAGENT_GENERATION_MODE": "compatible",
                                    "HERBAGENT_ALLOW_GENERATION_EGRESS": "0"}):
            self.outcome(self.ask(account, 0, question), 503, "MODEL_UNAVAILABLE")

        def model_reply(request):
            body = json.loads(request.content)
            self.assertEqual(body["response_format"], {"type": "json_object"})
            self.assertNotIn("tools", body)
            request_data = json.loads(body["messages"][1]["content"])
            self.assertEqual(set(request_data), {"question", "claims"})
            self.assertEqual(request_data["question"], question)
            return httpx.Response(200, json={"choices": [{"message": {"content": '{"claim_ids":[0]}'}}]})
        with patch("src.knowledge.rag_workflow.configured_generator", return_value=CompatibleGenerator(
            "https://model.invalid/v1", "test-only", "test", httpx.MockTransport(model_reply),
        )):
            answer = self.answer(self.ask(account, 0, question))
            self.assertEqual(len(answer["claims"]), 1)

    def test_05_late_answer_and_concurrent_guard(self):
        account = self.session()
        self.outcome(self.change(account, 0, "herb_guizhi"), 200, "OK")
        entered, proceed = threading.Event(), threading.Event()
        late_question = "旧查询的性味与归经"

        class PausedGenerator:
            async def choose(self, question, claims):
                entered.set()
                await asyncio.to_thread(proceed.wait, 8)
                return [0]

        with patch("src.knowledge.rag_workflow.configured_generator", return_value=PausedGenerator()):
            with ThreadPoolExecutor(max_workers=1) as executor:
                late = executor.submit(self.ask, account, 1, late_question)
                try:
                    self.assertTrue(entered.wait(8))
                    self.outcome(self.ask(account, 1, "它的基原是什么？"), 409, "REQUEST_IN_PROGRESS")
                    self.outcome(self.change(account, 1, "demo_mint"), 200, "OK")
                finally:
                    proceed.set()
                self.outcome(late.result(8), 409, "CONTEXT_CHANGED")
        with sqlite3.connect(self.runtime) as db:
            self.assertIsNone(db.execute("SELECT 1 FROM chat_messages WHERE question=?", (late_question,)).fetchone())
        self.assertIn("薄荷", self.answer(self.ask(account, 2, "它的基原是什么？"))["answer"])

    def test_06_existing_recognition_and_card(self):
        account = self.session()
        image = io.BytesIO()
        Image.new("RGB", (4, 4), "green").save(image, format="PNG")
        response = self.client.post(
            "/api/v1/images", headers=self.headers(account, "t08-regression"),
            data={"session_id": account["session_id"], "consent_cloud": "true", "parts": "leaf"},
            files={"files": ("t08.png", image.getvalue(), "image/png")},
        )
        self.assertEqual(response.status_code, 201, response.text)
        with patch.dict(os.environ, {"HERBAGENT_DEVELOPER_REVIEW": "0"}):
            self.assertEqual(self.client.get("/demo/preview").status_code, 404)
            self.assertEqual(self.client.get("/demo/onnx/developer").status_code, 404)
        with patch.dict(os.environ, {"HERBAGENT_DEVELOPER_REVIEW": "1"}):
            self.assertEqual(self.client.get("/demo/preview").status_code, 200)
            self.assertNotIn("确认外发并复核", self.client.get("/demo/onnx/").text)
            self.assertIn("确认外发并复核", self.client.get("/demo/onnx/developer").text)
        self.assertEqual(self.client.get("/api/v1/herbs/demo-mint").status_code, 200)
