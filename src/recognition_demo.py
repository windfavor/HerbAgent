from io import BytesIO
from pathlib import Path
from struct import error as StructError
from typing import Annotated, Literal

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from PIL import Image

app = FastAPI()


@app.get("/demo/recognition")
def recognition_demo(scenario: Literal["recognized", "unknown"] = "recognized"):
    candidates = []

    if scenario == "recognized":
        candidates.append({"herb_id": "demo-mint", "name": "薄荷"})

    return {
        "simulated": True,
        "status": scenario,
        "candidates": candidates,
    }

Part = Literal["leaf", "stem", "root", "fruit", "flower", "whole", "unknown"]


IMAGE_FORMATS = {"image/jpeg": "JPEG", "image/png": "PNG", "image/webp": "WEBP"}
MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_IMAGE_PIXELS = 20_000_000


def detect_image_format(content: bytes) -> str | None:
    if content.startswith(b"\xff\xd8\xff"):
        return "JPEG"
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "PNG"
    if content.startswith(b"RIFF") and content[8:12] == b"WEBP":
        return "WEBP"
    return None


def validate_upload(file: UploadFile, position: int) -> None:
    image_label = f"第 {position} 张图片"
    if file.size is not None and file.size > MAX_IMAGE_BYTES:
        raise HTTPException(
            status_code=413,
            detail={"code": "FILE_TOO_LARGE", "message": f"{image_label}超过 5 MiB。"},
        )

    content = file.file.read(MAX_IMAGE_BYTES + 1)
    if not content:
        raise HTTPException(
            status_code=400,
            detail={"code": "INVALID_ARGUMENT", "message": f"{image_label}是空文件。"},
        )
    if len(content) > MAX_IMAGE_BYTES:
        raise HTTPException(
            status_code=413,
            detail={"code": "FILE_TOO_LARGE", "message": f"{image_label}超过 5 MiB。"},
        )

    media_type = (file.content_type or "").partition(";")[0].strip().lower()
    expected_format = IMAGE_FORMATS.get(media_type)
    if expected_format is None or detect_image_format(content) != expected_format:
        raise HTTPException(
            status_code=415,
            detail={
                "code": "UNSUPPORTED_IMAGE",
                "message": f"{image_label}的内容必须与声明的 JPEG、PNG 或 WebP 格式一致。",
            },
        )

    pixel_limit = {
        "code": "FILE_TOO_LARGE",
        "message": f"{image_label}超过 2000 万像素。",
    }
    try:
        with Image.open(BytesIO(content), formats=[expected_format]) as image:
            if image.width * image.height > MAX_IMAGE_PIXELS:
                raise HTTPException(status_code=413, detail=pixel_limit)
            image.verify()
        with Image.open(BytesIO(content), formats=[expected_format]) as image:
            image.load()
    except Image.DecompressionBombError as error:
        raise HTTPException(status_code=413, detail=pixel_limit) from error
    except (OSError, SyntaxError, ValueError, EOFError, StructError) as error:
        raise HTTPException(
            status_code=400,
            detail={"code": "IMAGE_CORRUPT", "message": f"{image_label}损坏或无法解码。"},
        ) from error


@app.get("/demo/preview")
def preview_page():
    return FileResponse(Path(__file__).with_name("recognition_preview.html"))


@app.post("/demo/uploads")
def receive_uploads(
    files: Annotated[list[UploadFile], File()],
    parts: Annotated[list[Part], Form()],
):
    if not 1 <= len(files) <= 3:
        raise HTTPException(status_code=400, detail="请上传 1–3 张图片。")

    if len(files) != len(parts):
        raise HTTPException(status_code=400, detail="每张图片都需要一个部位。")

    for position, file in enumerate(files, start=1):
        validate_upload(file, position)

    return {
        "items": [
            {"filename": file.filename, "part": part}
            for file, part in zip(files, parts)
        ]
    }