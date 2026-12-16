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

LABELS = {"demo_mint": "薄荷", "herb_jinyinhua": "金银花"}
IMAGE_TYPES = {".jpg", ".jpeg", ".png", ".webp"}
OPSET = 18
FEATURE_DIM = 576
RESIZE_SHORT = 256
CROP_SIZE = 224
MEAN = (0.485, 0.456, 0.406)
STD = (0.229, 0.224, 0.225)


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
        for path in files:
            with Image.open(path) as raw:
                rgba = ImageOps.exif_transpose(raw).convert("RGBA")
                image = Image.alpha_composite(Image.new("RGBA", rgba.size, "white"), rgba).convert("RGB")
                fingerprint = sha256(str(image.size).encode() + image.tobytes()).hexdigest()
                relative_path = path.relative_to(root).as_posix()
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
            examples.append((relative_path, parts[0], tensor))
    if {class_id for _, class_id, _ in examples} != set(LABELS):
        raise ValueError(f"{split} 要包含薄荷和金银花两类。")
    return examples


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
    if set(args.train_group) & set(args.test_group):
        raise ValueError("同一来源组不能同时放入训练和测试。")

    seen = {}
    train = load_groups(dataset, args.train_group, seen, "训练")
    test = load_groups(dataset, args.test_group, seen, "测试")
    print(f"训练 {len(train)} 张，独立测试 {len(test)} 张。", flush=True)

    torch.set_num_threads(2)
    torch.manual_seed(2026)
    backbone = mobilenet_v3_small(weights=MobileNet_V3_Small_Weights.IMAGENET1K_V1)
    encoder = torch.nn.Sequential(backbone.features, backbone.avgpool, torch.nn.Flatten(1)).eval()
    encoder.requires_grad_(False)
    head = torch.nn.Linear(FEATURE_DIM, len(LABELS))
    classes = list(LABELS)
    with torch.no_grad():
        embedding = functional.normalize(torch.cat([encoder(image) for _, _, image in train]), dim=1)
    targets = torch.tensor([classes.index(class_id) for _, class_id, _ in train])
    optimizer = torch.optim.Adam(head.parameters(), lr=0.03)
    for _ in range(80):
        optimizer.zero_grad()
        loss = functional.cross_entropy(head(embedding), targets)
        loss.backward()
        optimizer.step()
    head.eval()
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
            for relative_path, expected, tensor in test:
                features = ort_encoder.run(["features"], {"images": tensor.numpy()})[0]
                torch_features = encoder(tensor)
                np.testing.assert_allclose(features, torch_features.numpy(), atol=1e-4, rtol=1e-4)
                unit = functional.normalize(torch.from_numpy(features), dim=1)
                logits = ort_head.run(["logits"], {"embedding": unit.numpy()})[0]
                torch_logits = head(functional.normalize(torch_features, dim=1)).numpy()
                np.testing.assert_allclose(logits, torch_logits, atol=1e-4, rtol=1e-4)
                encoder_error = max(encoder_error, float(np.max(np.abs(features - torch_features.numpy()))))
                head_error = max(head_error, float(np.max(np.abs(logits - torch_logits))))
                predicted = classes[int(logits[0].argmax())]
                outcomes.append({"image": relative_path, "expected": expected, "predicted": predicted})
                print(f"{relative_path}: 预期 {LABELS[expected]}，预测 {LABELS[predicted]}", flush=True)

        report = {
            "purpose": "two-class pipeline smoke test",
            "encoder_weights": "MobileNet_V3_Small_Weights.IMAGENET1K_V1",
            "model_opset": OPSET,
            "classes": [{"index": i, "herb_id": class_id, "label": LABELS[class_id]} for i, class_id in enumerate(classes)],
            "training_groups": args.train_group,
            "test_groups": args.test_group,
            "training_count": len(train),
            "test_results": outcomes,
            "versions": {"torch": torch.__version__, "torchvision": torchvision.__version__,
                         "onnx": onnx.__version__, "onnxruntime": ort.__version__},
            "models": {path.name: sha256(path.read_bytes()).hexdigest() for path in (encoder_path, head_path)},
            "onnx_comparison": {"encoder_max_absolute_error": encoder_error, "head_max_absolute_error": head_error,
                                "absolute_tolerance": 1e-4, "relative_tolerance": 1e-4},
        }
        (staging / "training-result.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if not staging.is_relative_to(output.parent) or output.exists():
            raise ValueError("发布目录发生变化，已停止以保留原文件。")
        staging.rename(output)
    print(f"ONNX 校验通过，文件已保存到 {output}", flush=True)


def main():
    parser = argparse.ArgumentParser(description="训练 HerbAgent 两类小样并验证 ONNX。")
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--train-group", action="append", required=True, metavar="ID/GROUP")
    parser.add_argument("--test-group", action="append", required=True, metavar="ID/GROUP")
    args = parser.parse_args()
    train_and_export(args)


if __name__ == "__main__":
    main()
