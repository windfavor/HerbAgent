import argparse
import json
import os
import re
from hashlib import sha256
from math import isfinite
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, HTMLResponse

from .recognition_vision import GraphSnapshot

PROJECT = Path(__file__).resolve().parents[1]
ASSET_ROOT = PROJECT / ".herbagent" / "onnx-web"
RUNTIME_VERSION = "1.23.2"
RUNTIME_FILES = ("ort.wasm.min.mjs", "ort-wasm-simd-threaded.mjs", "ort-wasm-simd-threaded.wasm")
MODEL_FILES = ("encoder.onnx", "head.onnx")
ASSET_FILES = MODEL_FILES + RUNTIME_FILES
PREFIX = "/demo/onnx"
PAGE = Path(__file__).with_name("recognition_onnx.html")
router = APIRouter(prefix=PREFIX)


def file_response(path, *, media_type=None, immutable=False):
    if not path.is_file():
        raise HTTPException(404, "端侧小样文件未准备好。")
    headers = {"Cache-Control": "public, max-age=31536000, immutable" if immutable else "no-cache"}
    return FileResponse(path, media_type=media_type, headers=headers)


@router.get("/", include_in_schema=False)
def recognition_home():
    return render_recognition_page()


def render_recognition_page(*, review=False):
    page = PAGE.read_text(encoding="utf-8")
    knowledge = PAGE.with_name("recognition_onnx_knowledge.html").read_text(encoding="utf-8")
    page = page.replace("<!-- knowledge -->", knowledge)
    if review:
        section = PAGE.with_name("recognition_onnx_review.html").read_text(encoding="utf-8")
        page = page.replace("<!-- developer-review -->", section)
    return HTMLResponse(page, headers={"Cache-Control": "no-cache"})


def developer_review_enabled():
    return os.environ.get("HERBAGENT_DEVELOPER_REVIEW") == "1"


@router.get("/developer", include_in_schema=False)
def onnx_developer_page():
    if not developer_review_enabled():
        raise HTTPException(404)
    response = render_recognition_page(review=True)
    response.headers["Cache-Control"] = "no-store"
    return response


@router.get("/pilot.js", include_in_schema=False)
def onnx_script():
    return file_response(PAGE.with_suffix(".js"), media_type="text/javascript")


@router.get("/worker.js", include_in_schema=False)
def onnx_worker():
    response = file_response(PAGE.with_name("recognition_onnx_worker.js"), media_type="text/javascript")
    response.headers["Service-Worker-Allowed"] = "/"
    return response


@router.get("/mint-plate.jpg", include_in_schema=False)
def onnx_mint_plate():
    return file_response(PAGE.with_name("recognition_mint_plate.jpg"), media_type="image/jpeg")


@router.get("/models/manifest.json", include_in_schema=False)
def onnx_manifest():
    return file_response(ASSET_ROOT / "manifest.json", media_type="application/json")


@router.get("/assets/{release}/{filename}", include_in_schema=False)
def onnx_asset(release: str, filename: str):
    if not re.fullmatch(r"[a-f0-9]{16}", release) or filename not in ASSET_FILES:
        raise HTTPException(404)
    mime = {
        ".mjs": "text/javascript", ".wasm": "application/wasm", ".onnx": "application/octet-stream",
    }
    return file_response(ASSET_ROOT / release / filename, media_type=mime[Path(filename).suffix], immutable=True)


def validate_rejection(rule, class_count):
    if (
        rule.get("version") != "softmax-cosine-v1"
        or not all(0 <= rule[key] <= 1 for key in ("min_score", "min_cosine"))
        or not rule.get("calibration_data_version")
        or len(rule["prototypes"]) != class_count
        or any(not references or any(
            len(vector) != 576 or not all(isfinite(value) for value in vector) for vector in references
        ) for references in rule["prototypes"])
    ):
        raise ValueError("拒识规则与模型的类别或特征维数不匹配。")


def publish(artifacts, package, graph_path=None):
    training = json.loads((artifacts / "training-result.json").read_text(encoding="utf-8"))
    package_info = json.loads((package / "package.json").read_text(encoding="utf-8"))
    if package_info["name"] != "onnxruntime-web" or package_info["version"] != RUNTIME_VERSION:
        raise ValueError(f"需要 onnxruntime-web@{RUNTIME_VERSION}。")
    models = {name: (artifacts / name).read_bytes() for name in MODEL_FILES}
    for name, content in models.items():
        if sha256(content).hexdigest() != training["models"][name]:
            raise ValueError(f"{name} 与桌面测试记录中的哈希不一致。")
    classes = training["classes"]
    herb_ids = [item["herb_id"] for item in classes]
    if (len(herb_ids) < 2 or len(herb_ids) != len(set(herb_ids))
            or any(not herb_id.strip() for herb_id in herb_ids)
            or any(not item["label"].strip() for item in classes)
            or [item["index"] for item in classes] != list(range(len(classes)))):
        raise ValueError("模型清单需要连续类别索引及唯一的非空药材 ID。")

    content = models | {name: (package / "dist" / name).read_bytes() for name in RUNTIME_FILES}
    hashes = {name: sha256(value).hexdigest() for name, value in content.items()}
    release_data = [hashes, classes]
    rejection = training.get("rejection")
    if rejection is not None:
        validate_rejection(rejection, len(classes))
        release_data.append(rejection)
    release = sha256(json.dumps(release_data, sort_keys=True).encode()).hexdigest()[:16]
    classes = [dict(item, class_id=item["herb_id"]) for item in classes]
    graph = GraphSnapshot.model_validate_json(graph_path.read_bytes()) if graph_path else None
    if graph is not None and not set(herb_ids).issubset({herb.herb_id for herb in graph.herbs}):
        raise ValueError("图谱快照需覆盖当前模型的类别 ID。")

    base = f"{PREFIX}/assets/{release}/"
    manifest = {
        "schema_version": "herbagent-onnx-pilot-v1",
        "model_version": release,
        "runtime_version": RUNTIME_VERSION,
        "opset": training["model_opset"],
        "classes": classes,
        "class_map_version": sha256(json.dumps(classes, sort_keys=True).encode()).hexdigest()[:16],
        "fusion": {
            "version": "t05-laplacian-v1",
            "method": "l2_quality_weighted_l2",
            "quality": "laplacian_variance",
            "quality_cap": 500,
        },
        "assets": {name: {"url": base + name, "sha256": digest} for name, digest in hashes.items()},
    }

    if graph is not None:
        manifest["graph_version"] = graph.graph_version
    if rejection is not None:
        manifest["rejection"] = rejection

    ASSET_ROOT.mkdir(parents=True, exist_ok=True)
    target = ASSET_ROOT / release
    with TemporaryDirectory(prefix="publish-", dir=ASSET_ROOT) as staging_path:
        staging = Path(staging_path).resolve()
        pending_release = staging / "assets"
        pending_release.mkdir()
        for name, value in content.items():
            (pending_release / name).write_bytes(value)
        if not target.exists():
            if not staging.is_relative_to(ASSET_ROOT.resolve()):
                raise ValueError("临时资源路径超出模型目录。")
            pending_release.rename(target)
        else:
            for name, digest in hashes.items():
                if sha256((target / name).read_bytes()).hexdigest() != digest:
                    raise ValueError(f"本机已发布资源不完整: {name}")
        pending_manifest = staging / "manifest.json"
        pending_manifest.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        pending_manifest.replace(ASSET_ROOT / "manifest.json")
    print(f"{len(classes)} 类端侧资源已准备，模型版本 {release}。")


def main():
    parser = argparse.ArgumentParser(description="准备 HerbAgent 本机 ONNX 网页资源。")
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--runtime", type=Path, default=PROJECT / ".herbagent/onnx-web-deps/node_modules/onnxruntime-web")
    parser.add_argument("--graph", type=Path, help="当前云端复核使用的药材图谱快照，供端云对照。")
    args = parser.parse_args()
    publish(args.artifacts, args.runtime, args.graph)


if __name__ == "__main__":
    main()
