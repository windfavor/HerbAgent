import json
import unittest
from io import BytesIO
from unittest.mock import patch

from fastapi import HTTPException

from src.recognition_cloud import build_recognition
from src.recognition_vision import GraphSnapshot, VisionSettings, call_vision


class RecognitionEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.images = [
            {"image_id": "first-leaf", "part": "leaf", "expires_at": 2000000000},
            {"image_id": "second-flower", "part": "flower", "expires_at": 2000000000},
        ]
        self.settings = VisionSettings("https://example.invalid/v1", "fixture", "fixture")
        self.graph = GraphSnapshot.model_validate({
            "graph_version": "test",
            "herbs": [{"herb_id": "demo_mint", "name": "薄荷", "aliases": []}],
        })

    def make_result(self, evidence):
        return build_recognition(
            {
                "status": "recognized",
                "missing_views": [],
                "candidates": [{"name": "薄荷", "evidence": evidence}],
            },
            self.images, self.settings, self.graph, None, "absent", "recognition-test",
        )

    def test_multiple_observations_on_same_image_are_combined(self):
        result = self.make_result([
            {"view": 2, "observation": "观察二"},
            {"view": 1, "observation": "观察一"},
            {"view": 2, "observation": "观察三"},
        ])
        self.assertEqual(result["candidates"][0]["herb_id"], "demo_mint")
        self.assertEqual(result["candidates"][0]["evidence"], [
            {"image_id": "second-flower", "part": "flower", "observation": "观察二；观察三"},
            {"image_id": "first-leaf", "part": "leaf", "observation": "观察一"},
        ])

    def test_out_of_range_reference_is_rejected(self):
        for bad_view in (0, 3):
            with self.subTest(view=bad_view), self.assertRaises(HTTPException) as error:
                self.make_result([{"view": bad_view, "observation": "观察"}])
            self.assertEqual(error.exception.status_code, 502)
            self.assertIn(f"第 {bad_view} 张图，本次只有 2 张", error.exception.detail["message"])

    def test_missing_and_blank_observations_are_rejected(self):
        cases = (([], "没有返回对应图片"), ([{"view": 1, "observation": "   "}], "空白"))
        for evidence, expected in cases:
            with self.subTest(evidence=evidence), self.assertRaises(HTTPException) as error:
                self.make_result(evidence)
            self.assertEqual(error.exception.status_code, 502)
            self.assertIn(expected, error.exception.detail["message"])

    def test_out_of_catalog_first_candidate_cannot_be_confirmed(self):
        output = {
            "status": "recognized",
            "missing_views": [],
            "candidates": [
                {"name": "库外候选", "evidence": [{"view": 1, "observation": "观察一"}]},
                {"name": "薄荷", "evidence": [{"view": 1, "observation": "观察二"}]},
            ],
        }
        result = build_recognition(output, self.images, self.settings, self.graph, None, "absent", "test")
        self.assertEqual(result["status"], "unknown")
        self.assertEqual([item["name"] for item in result["candidates"]], ["库外候选", "薄荷"])
        self.assertEqual([item["herb_id"] for item in result["candidates"]], [None, None])

    def test_qualified_tentative_name_stays_unmapped(self):
        output = {
            "status": "need_more_views",
            "missing_views": ["flower", "stem", "whole"],
            "candidates": [
                {"name": "薄荷（唇形科薄荷属）", "evidence": [{"view": 1, "observation": "观察"}]},
            ],
        }
        result = build_recognition(output, self.images, self.settings, self.graph, None, "absent", "test")
        self.assertEqual(result["status"], "need_more_views")
        self.assertEqual(result["missing_views"], ["flower", "stem", "whole"])
        self.assertIsNone(result["candidates"][0]["herb_id"])

    def test_provider_labels_each_image_in_request_order(self):
        for item in self.images:
            item.update({"content": b"local fixture", "media_type": "image/png"})
        provider_data = {"choices": [{"message": {"content": '{"status":"unknown"}'}}]}

        with patch("src.recognition_vision.build_opener") as create_opener:
            adapter = create_opener.return_value
            adapter.open.return_value = BytesIO(json.dumps(provider_data).encode("utf-8"))
            self.assertEqual(call_vision(self.settings, self.images, "", None), {"status": "unknown"})
            request = adapter.open.call_args.args[0]

        user_message = json.loads(request.data)["messages"][1]["content"]
        self.assertEqual([item["type"] for item in user_message],
                         ["text", "text", "image_url", "text", "image_url"])
        self.assertIn("图片编号 1，拍摄部位 leaf", user_message[1]["text"])
        self.assertIn("图片编号 2，拍摄部位 flower", user_message[3]["text"])
