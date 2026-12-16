import argparse
import json
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import onnx
import onnxruntime as ort
import torch
import torch.nn.functional as functional
import torchvision
from PIL import Image, ImageOps
from torchvision.models import MobileNet_V3_Small_Weights, mobilenet_v3_small

from .recognition_rejection import calibrate

LABELS = {"demo_mint": "薄荷", "herb_jinyinhua": "金银花"}
IMAGE_TYPES = {".jpg", ".jpeg", ".png", ".webp"}
OPSET = 18
FEATURE_DIM = 576
RESIZE_SHORT = 256
CROP_SIZE = 224
MEAN = (0.485, 0.456, 0.406)
STD = (0.229, 0.224, 0.225)


def image_example(root, path, class_id, seen, expected_sha=None):
    path = path.resolve()
    if not path.is_relative_to(root) or path.suffix.lower() not in IMAGE_TYPES:
        raise ValueError(f"图片不在数据目录内或格式不支持: {path}")
    if expected_sha and sha256(path.read_bytes()).hexdigest() != expected_sha:
        raise ValueError(f"样本哈希与清单不符: {path}")
    relative_path = path.relative_to(root).as_posix()
    with Image.open(path) as raw:
        rgba = ImageOps.exif_transpose(raw).convert("RGBA")
        image = Image.alpha_composite(Image.new("RGBA", rgba.size, "white"), rgba).convert("RGB")
        fingerprint = sha256(str(image.size).encode() + image.tobytes()).hexdigest()
        if fingerprint in seen:
            raise ValueError(f"有重复图片，先整理分组: {seen[fingerprint]} 和 {relative_path}")
        seen[fingerprint] = relative_path
        width, height = image.size
        short = min(width, height)
        size = tuple((length * RESIZE_SHORT * 2 + short) // (short * 2) for length in (width, height))
        resized = image.resize(size, Image.Resampling.BILINEAR)
        left, top = ((length - CROP_SIZE) // 2 for length in size)
        crop = resized.crop((left, top, left + CROP_SIZE, top + CROP_SIZE))
        pixels = np.asarray(crop, dtype=np.float32) / 255.0
        pixels = (pixels - np.array(MEAN, dtype=np.float32)) / np.array(STD, dtype=np.float32)
        tensor = torch.from_numpy(pixels.transpose(2, 0, 1).copy()).unsqueeze(0)
    return relative_path, class_id, tensor


def load_groups(root, groups, seen, split):
    examples = []
    for group in groups:
        parts = Path(group).parts
        if len(parts) != 2 or parts[0] not in LABELS or parts[1] == "..":
            raise ValueError(f"{split} 组必须写成 药材ID/分组名: {group}")
        directory = (root / group).resolve()
        if not directory.is_relative_to(root) or not directory.is_dir():
            raise ValueError(f"找不到数据组: {directory}")
        files = sorted(path for path in directory.iterdir() if path.is_file() and path.suffix.lower() in IMAGE_TYPES)
        if not files:
            raise ValueError(f"目录中没有支持的图片: {directory}")
        examples.extend(image_example(root, path, parts[0], seen) for path in files)
    if {class_id for _, class_id, _ in examples} != set(LABELS):
        raise ValueError(f"{split} 要包含全部类别。")
    return examples


def load_samples(root, plan_path):
    plan_bytes = plan_path.read_bytes()
    plan = json.loads(plan_bytes)
    labels = plan["classes"]
    if not isinstance(labels, dict) or len(labels) < 2 or any(
        not key.strip() or not isinstance(value, str) or not value.strip() for key, value in labels.items()
    ):
        raise ValueError("样本清单须用 classes 声明至少两个药材 ID 和名称。")
    samples = {"train": [], "validation": [], "reject_calibration": [], "control": []}
    groups = {}
    seen = {}
    train_groups = []
    for row in plan["samples"]:
        class_id, split, group = row["herb_id"], row["split"], row["source_group"]
        fingerprint = row["sha256"]
        positive = split in {"train", "validation"}
        if (
            split not in samples or not group.strip()
            or (class_id not in labels if positive else class_id is not None)
            or len(fingerprint) != 64 or any(c not in "0123456789abcdef" for c in fingerprint)
        ):
            raise ValueError(f"样本的类别、分区、来源组或哈希无效: {row['file']}")
        if groups.setdefault(group, (split, class_id)) != (split, class_id):
            raise ValueError(f"同一来源组不能跨分区或类别: {group}")
        samples[split].append(image_example(root, root / row["file"], class_id, seen, fingerprint))
        if split == "train":
            train_groups.append(group)
    if {class_id for _, class_id, _ in samples["train"]} != set(labels):
        raise ValueError("训练分区至少需要每类一张授权照片。")
    if not samples["validation"] and not samples["reject_calibration"]:
        raise ValueError("需要留出验证样本或拒识开发负样本。")
    return labels, samples, np.array(train_groups), {
        "sample_plan_sha256": sha256(plan_bytes).hexdigest(),
        "training_groups": sorted(group for group, (split, _) in groups.items() if split == "train"),
        "validation_groups": sorted(group for group, (split, _) in groups.items() if split == "validation"),
    }


def load_runtime_calibration(path, plan_path, split_info):
    evidence = json.loads(path.read_bytes())
    plan = json.loads(plan_path.read_bytes())
    expected = {row["file"]: (row["split"], row["sha256"]) for row in plan["samples"]
                if row["split"] in {"reject_calibration", "control"}}
    observed = {row["file"]: row for row in evidence["rows"]}
    if (
        evidence["sample_plan_sha256"] != split_info["sample_plan_sha256"]
        or set(expected) != set(observed)
        or len(observed) != len(evidence["rows"])
        or any(row["sha256"] != expected[name][1] for name, row in observed.items())
    ):
        raise ValueError("浏览器校准记录与样本计划不匹配。")
    runtime = {}
    for name, row in observed.items():
        runtime.setdefault(expected[name][0], []).append((row["score"], row["cosine"]))
    for split, scores in runtime.items():
        bounds = np.asarray(scores, dtype=np.float64)
        if not np.isfinite(bounds).all() or np.any(
            (bounds[:, 0] < 0) | (bounds[:, 0] > 1) | (np.abs(bounds[:, 1]) > 1.00001)
        ):
            raise ValueError("浏览器校准分数不在有效范围。")
        runtime[split] = bounds
    return evidence, runtime


def fit_head(embedding, targets, class_count, balanced):
    torch.manual_seed(2026)
    head = torch.nn.Linear(FEATURE_DIM, class_count)
    class_weights = torch.bincount(targets, minlength=class_count).float().reciprocal() if balanced else None
    optimizer = torch.optim.Adam(head.parameters(), lr=0.03)
    for _ in range(80):
        optimizer.zero_grad()
        loss = functional.cross_entropy(head(embedding), targets, weight=class_weights)
        loss.backward()
        optimizer.step()
    return head.eval()


def encode_examples(encoder, examples):
    with torch.no_grad():
        return functional.normalize(torch.cat([encoder(image) for _, _, image in examples]), dim=1)


def export_model(model, example, path, input_name, output_name):
    torch.onnx.export(
        model, (example,), str(path), input_names=[input_name], output_names=[output_name],
        opset_version=OPSET, dynamo=True, external_data=False, verbose=False,
    )
    onnx.checker.check_model(str(path))
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    return ort.InferenceSession(path.read_bytes(), sess_options=options, providers=["CPUExecutionProvider"])


def train_and_export(args):
    dataset = args.dataset.resolve()
    output = args.output.resolve()
    if output.exists():
        raise ValueError(f"输出目录已存在，请换一个新目录: {output}")
    reject_calibration, controls = [], []
    if args.samples_json:
        labels, samples, train_groups, split_info = load_samples(dataset, args.samples_json)
        train, test = samples["train"], samples["validation"]
        reject_calibration, controls = samples["reject_calibration"], samples["control"]
    else:
        if set(args.train_group) & set(args.test_group):
            raise ValueError("同一来源组不能同时放入训练和测试。")
        seen = {}
        labels = LABELS
        train = load_groups(dataset, args.train_group, seen, "训练")
        test = load_groups(dataset, args.test_group, seen, "测试")
        split_info = {"training_groups": args.train_group, "test_groups": args.test_group}
    print(f"{len(labels)} 类，训练 {len(train)} 张，留出验证 {len(test)} 张。", flush=True)

    torch.set_num_threads(2)
    backbone = mobilenet_v3_small(weights=MobileNet_V3_Small_Weights.IMAGENET1K_V1)
    encoder = torch.nn.Sequential(backbone.features, backbone.avgpool, torch.nn.Flatten(1)).eval()
    encoder.requires_grad_(False)
    classes = list(labels)
    embedding = encode_examples(encoder, train)
    targets = torch.tensor([classes.index(class_id) for _, class_id, _ in train])
    head = fit_head(embedding, targets, len(classes), balanced=bool(args.samples_json))
    rejection_info = {}
    runtime_evidence = None
    runtime = {}
    if args.runtime_rejection_scores:
        runtime_evidence, runtime = load_runtime_calibration(
            args.runtime_rejection_scores, args.samples_json, split_info,
        )
    if reject_calibration:
        negatives = encode_examples(encoder, reject_calibration)
        control_embeddings = encode_examples(encoder, controls) if controls else []
        rule, stats = calibrate(head, fit_head, embedding, targets, train_groups, negatives,
                                control_embeddings, split_info["sample_plan_sha256"], runtime)
        rejection_info = {"rejection": rule, "rejection_calibration": stats}
        print(f"拒识开发集通过 {stats['negative_rejected']}/{stats['negative_total']}，阈值 {rule['min_score']:.4f} / {rule['min_cosine']:.4f}。", flush=True)
    print("分类头训练完成，开始导出两个 ONNX 文件。", flush=True)

    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="herbagent-export-", dir=output.parent) as temp:
        staging = Path(temp).resolve() / "models"
        staging.mkdir()
        encoder_path = staging / "encoder.onnx"
        head_path = staging / "head.onnx"
        ort_encoder = export_model(encoder, train[0][2], encoder_path, "images", "features")
        ort_head = export_model(head, embedding[:1], head_path, "embedding", "logits")

        outcomes = []
        encoder_error = 0.0
        head_error = 0.0
        with torch.no_grad():
            for relative_path, expected, tensor in test + reject_calibration + (train[:1] if not test else []):
                features = ort_encoder.run(["features"], {"images": tensor.numpy()})[0]
                torch_features = encoder(tensor)
                np.testing.assert_allclose(features, torch_features.numpy(), atol=1e-4, rtol=1e-4)
                unit = functional.normalize(torch.from_numpy(features), dim=1)
                logits = ort_head.run(["logits"], {"embedding": unit.numpy()})[0]
                torch_logits = head(functional.normalize(torch_features, dim=1)).numpy()
                np.testing.assert_allclose(logits, torch_logits, atol=1e-4, rtol=1e-4)
                encoder_error = max(encoder_error, float(np.max(np.abs(features - torch_features.numpy()))))
                head_error = max(head_error, float(np.max(np.abs(logits - torch_logits))))
                if not test or expected is None:
                    continue
                scores = functional.softmax(torch.from_numpy(logits[0]), dim=0).numpy()
                ranked = np.argsort(-scores, kind="stable")[:3]
                top = [{"herb_id": classes[index], "score": float(scores[index])} for index in ranked]
                predicted = top[0]["herb_id"]
                outcomes.append({"image": relative_path, "expected": expected, "predicted": predicted, "top": top})
                print(f"{relative_path}: 预期 {labels[expected]}，预测 {labels[predicted]}", flush=True)

        models = {path.name: sha256(path.read_bytes()).hexdigest() for path in (encoder_path, head_path)}
        if runtime_evidence and runtime_evidence["model_assets"] != models:
            raise ValueError("导出模型与浏览器测量使用的权重不同，请重新测量。")
        report = {
            "purpose": (
                "development model with source-group rejection calibration" if rejection_info
                else "development model with a source-group holdout" if args.samples_json
                else "two-class pipeline smoke test"
            ),
            "encoder_weights": "MobileNet_V3_Small_Weights.IMAGENET1K_V1",
            "model_opset": OPSET,
            "classes": [{"index": i, "herb_id": class_id, "label": labels[class_id]} for i, class_id in enumerate(classes)],
            **split_info,
            **rejection_info,
            "training_count": len(train),
            "training_class_counts": {key: sum(label == key for _, label, _ in train) for key in classes},
            "validation_class_counts": {key: sum(label == key for _, label, _ in test) for key in classes},
            "test_results": outcomes,
            "versions": {"torch": torch.__version__, "torchvision": torchvision.__version__,
                         "onnx": onnx.__version__, "onnxruntime": ort.__version__},
            "models": models,
            "onnx_comparison": {"encoder_max_absolute_error": encoder_error, "head_max_absolute_error": head_error,
                                "absolute_tolerance": 1e-4, "relative_tolerance": 1e-4},
        }
        (staging / "training-result.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if args.samples_json:
            plan_bytes = args.samples_json.read_bytes()
            if sha256(plan_bytes).hexdigest() != split_info["sample_plan_sha256"]:
                raise ValueError("训练期间样本计划发生变化。")
            (staging / "sample-plan.json").write_bytes(plan_bytes)
        if runtime_evidence:
            (staging / "browser-calibration.json").write_text(
                json.dumps(runtime_evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
            )
        if not staging.is_relative_to(output.parent) or output.exists():
            raise ValueError("发布目录发生变化，已停止以保留原文件。")
        staging.rename(output)
    print(f"ONNX 校验通过，文件已保存到 {output}", flush=True)


def main():
    parser = argparse.ArgumentParser(description="训练 HerbAgent 分类头并导出经验证的 ONNX。")
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--samples-json", type=Path, help="带类别、来源组、分区与哈希的样本计划。")
    parser.add_argument("--runtime-rejection-scores", type=Path, help="同权重网页实测的拒识样本分数。")
    parser.add_argument("--train-group", action="append", metavar="ID/GROUP")
    parser.add_argument("--test-group", action="append", metavar="ID/GROUP")
    args = parser.parse_args()
    if args.runtime_rejection_scores and not args.samples_json:
        parser.error("使用浏览器校准记录时需要 --samples-json。")
    if args.samples_json and (args.train_group or args.test_group):
        parser.error("样本计划与旧版分组参数只能选择一种。")
    if not args.samples_json and not (args.train_group and args.test_group):
        parser.error("需要 --samples-json 或成对的 --train-group 与 --test-group。")
    train_and_export(args)


if __name__ == "__main__":
    main()
