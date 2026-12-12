from io import BytesIO
from struct import error as StructError

from PIL import Image, ImageOps
from starlette.datastructures import UploadFile

from .recognition_store import api_error

PARTS = ("leaf", "stem", "root", "fruit", "flower", "whole", "unknown")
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


def read_image_bytes(file: UploadFile, position: int) -> tuple[str, bytes]:
    image_label = f"第 {position} 张图片"
    if file.size is not None and file.size > MAX_IMAGE_BYTES:
        raise api_error(413, "FILE_TOO_LARGE", f"{image_label}超过 5 MiB。")

    content = file.file.read(MAX_IMAGE_BYTES + 1)
    if not content:
        raise api_error(400, "INVALID_ARGUMENT", f"{image_label}是空文件。")
    if len(content) > MAX_IMAGE_BYTES:
        raise api_error(413, "FILE_TOO_LARGE", f"{image_label}超过 5 MiB。")

    media_type = (file.content_type or "").partition(";")[0].strip().lower()
    return media_type, content


def validate_image(content: bytes, media_type: str, position: int, *, sanitize: bool = False) -> bytes:
    image_label = f"第 {position} 张图片"
    expected_format = IMAGE_FORMATS.get(media_type)
    if expected_format is None or detect_image_format(content) != expected_format:
        raise api_error(415, "UNSUPPORTED_IMAGE", f"{image_label}的内容必须与声明的 JPEG、PNG 或 WebP 格式一致。")

    try:
        with Image.open(BytesIO(content), formats=[expected_format]) as image:
            if image.width * image.height > MAX_IMAGE_PIXELS:
                raise api_error(413, "FILE_TOO_LARGE", f"{image_label}超过 2000 万像素。")
            image.verify()
        with Image.open(BytesIO(content), formats=[expected_format]) as image:
            image.load()
            if not sanitize:
                return content

            with ImageOps.exif_transpose(image) as upright:
                has_alpha = "A" in upright.getbands() or "transparency" in upright.info
                mode = "RGBA" if has_alpha and expected_format != "JPEG" else "RGB"
                with upright.convert(mode) as clean:
                    clean.info.clear()
                    result = BytesIO()
                    clean.save(result, format=expected_format)
                    return result.getvalue()
    except Image.DecompressionBombError as error:
        raise api_error(413, "FILE_TOO_LARGE", f"{image_label}超过 2000 万像素。") from error
    except (OSError, SyntaxError, ValueError, EOFError, StructError) as error:
        raise api_error(400, "IMAGE_CORRUPT", f"{image_label}损坏或无法解码。") from error
