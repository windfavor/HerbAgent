import json
import os
import unicodedata
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .recognition_store import api_error, iso_time

Part = Literal["leaf", "stem", "root", "fruit", "flower", "whole", "unknown"]
Nonempty = Annotated[str, Field(min_length=1)]
Score = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]


class StrictObject(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")


class LocalCandidate(StrictObject):
    class_id: Nonempty
    herb_id: Nonempty
    score: Score


class LocalResult(StrictObject):
    model_version: Nonempty
    class_map_version: Nonempty
    status: Literal["recognized", "unknown"]
    candidates: list[LocalCandidate] = Field(max_length=3)
    fusion_weights: list[Score] = Field(min_length=1, max_length=3)


class RecognitionRequest(StrictObject):
    session_id: Nonempty
    image_ids: list[Nonempty] = Field(min_length=1, max_length=3)
    notes: str = Field(default="", max_length=300)
    consent_cloud: bool
    local_result: LocalResult | None = None


class CloudEvidence(StrictObject):
    view: int
    observation: str = Field(min_length=1, max_length=300)


class CloudCandidate(StrictObject):
    name: str = Field(min_length=1, max_length=100)
    evidence: list[CloudEvidence] = Field(max_length=3)


class VisionOutput(StrictObject):
    status: Literal["recognized", "unknown", "need_more_views"]
    candidates: list[CloudCandidate] = Field(max_length=3)
    missing_views: list[Part] = Field(max_length=7)


def validated_local(local_result, image_count, graph):
    if local_result is None:
        return None, "absent"

    manifest_path = os.environ.get("HERBAGENT_VISION_MANIFEST")
    try:
        manifest = json.loads(Path(manifest_path).read_bytes()) if manifest_path else {}
        version_matches = (
            local_result.model_version == manifest.get("model_version")
            and local_result.class_map_version == manifest.get("class_map_version")
            and graph.graph_version == manifest.get("graph_version")
        )
        if not version_matches:
            return None, "version_mismatch"
        mapping = {entry["class_id"]: entry["herb_id"] for entry in manifest["classes"]}
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise api_error(503, "KNOWLEDGE_UNAVAILABLE", "端侧模型的类别映射无法读取。") from error

    weights = local_result.fusion_weights
    candidates = local_result.candidates
    labels = [candidate.class_id for candidate in candidates]
    scores = [candidate.score for candidate in candidates]
    herb_ids = {herb.herb_id for herb in graph.herbs}
    if (len(weights) != image_count or abs(sum(weights) - 1.0) > 1e-4
            or (local_result.status == "recognized") != bool(candidates)
            or len(set(labels)) != len(labels) or scores != sorted(scores, reverse=True)
            or any(mapping.get(candidate.class_id) != candidate.herb_id
                   or candidate.herb_id not in herb_ids for candidate in candidates)):
        raise api_error(400, "INVALID_ARGUMENT", "端侧候选、类别映射或融合权重不符合当前契约。")
    return local_result.model_dump(), "accepted"


def normalize_name(name):
    return unicodedata.normalize("NFKC", name).strip().casefold()


def build_recognition(output, images, settings, graph, local_result, local_status, recognition_id):
    try:
        vision = VisionOutput.model_validate(output)
    except ValidationError as error:
        raise api_error(502, "UPSTREAM_INVALID_RESPONSE", "图文模型输出不符合复核结果格式。") from error

    if ((vision.status == "need_more_views") != bool(vision.missing_views)
            or len(set(vision.missing_views)) != len(vision.missing_views)
            or (vision.status == "unknown" and vision.candidates)
            or (vision.status == "recognized" and not vision.candidates)):
        raise api_error(502, "UPSTREAM_INVALID_RESPONSE", "图文模型的状态和候选不一致。")

    labels = {}
    for herb in graph.herbs:
        for label in (herb.name, *herb.aliases):
            labels.setdefault(normalize_name(label), set()).add(herb.herb_id)

    candidates = []
    for candidate in vision.candidates:
        name = candidate.name.strip()
        if not name:
            raise api_error(502, "UPSTREAM_INVALID_RESPONSE", "图文模型没有返回有效的候选名称。")

        observations_by_view = {}
        for entry in candidate.evidence:
            if not 1 <= entry.view <= len(images):
                raise api_error(
                    502, "UPSTREAM_INVALID_RESPONSE",
                    f"图文模型引用了第 {entry.view} 张图，本次只有 {len(images)} 张。请重试。",
                )
            observation = entry.observation.strip()
            if not observation:
                raise api_error(502, "UPSTREAM_INVALID_RESPONSE", "图文模型返回了空白的图片观察依据。")

            observations = observations_by_view.setdefault(entry.view, [])
            if observation not in observations:
                observations.append(observation)

        if vision.status == "recognized" and not observations_by_view:
            raise api_error(502, "UPSTREAM_INVALID_RESPONSE", "图文模型给出了候选，但没有返回对应图片的观察依据。")

        ids = labels.get(normalize_name(name), set())
        candidates.append({
            "herb_id": next(iter(ids)) if len(ids) == 1 else None,
            "name": name,
            "evidence": [
                {
                    "image_id": images[view - 1]["image_id"],
                    "part": images[view - 1]["part"],
                    "observation": "；".join(observations),
                } for view, observations in observations_by_view.items()
            ],
        })

    status = vision.status
    if status == "recognized" and candidates[0]["herb_id"] is None:
        status = "unknown"
        for candidate in candidates:
            candidate["herb_id"] = None

    comparison = "not_comparable"
    if (status == "recognized" and candidates[0]["herb_id"] is not None
            and local_result is not None and local_result["status"] == "recognized"):
        comparison = (
            "agreement" if candidates[0]["herb_id"] == local_result["candidates"][0]["herb_id"]
            else "conflict"
        )
    return {
        "recognition_id": recognition_id,
        "status": status,
        "candidates": candidates,
        "missing_views": vision.missing_views,
        "comparison": comparison,
        "local_result": local_result,
        "local_input_status": local_status,
        "model_version": settings.model,
        "graph_version": graph.graph_version,
        "expires_at": iso_time(min(image["expires_at"] for image in images)),
    }
