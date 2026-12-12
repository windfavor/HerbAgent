import asyncio
import json
import logging
import os
import sqlite3
from contextlib import asynccontextmanager, suppress
from hashlib import sha256
from pathlib import Path
from time import time
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from pydantic import ValidationError
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from .recognition_images import MAX_IMAGE_BYTES, PARTS, read_image_bytes, validate_image
from .recognition_cloud import RecognitionRequest, build_recognition, validated_local
from .recognition_store import (
    RECOGNITION_ROUTE, RETENTION_SECONDS, UPLOAD_ROUTE, UploadStore, api_error, iso_time,
)
from .recognition_vision import PROVIDER_TIMEOUT, GraphSnapshot, VisionSettings, call_vision

logger = logging.getLogger(__name__)
MAX_UPLOAD_BODY = 3 * MAX_IMAGE_BYTES + 64 * 1024


def envelope(trace_id, code="OK", message="", data=None):
    return {"code": code, "message": message, "data": data, "trace_id": trace_id}


def reply(status, payload):
    return JSONResponse(payload, status_code=status, headers={"Cache-Control": "no-store"})


class ContractRoute(APIRoute):
    def get_route_handler(self):
        run = super().get_route_handler()

        async def handle(request):
            trace_id = uuid4().hex
            request.state.trace_id = trace_id
            try:
                return await run(request)
            except HTTPException as error:
                return reply(error.status_code, envelope(trace_id, **error.detail))
            except (OSError, sqlite3.Error):
                logger.error("recognition storage failure trace_id=%s", trace_id)
                return reply(500, envelope(trace_id, "INTERNAL_ERROR", "暂时无法保存，请稍后再试。"))

        return handle


@asynccontextmanager
async def lifespan(app):
    default_path = Path(__file__).resolve().parent.parent / ".herbagent" / "runtime.sqlite3"
    path = Path(os.environ.get("HERBAGENT_DB_PATH", default_path))
    store = await run_in_threadpool(UploadStore, path)
    app.state.upload_store = store

    async def sweep():
        while True:
            await asyncio.sleep(60)
            try:
                await run_in_threadpool(store.purge_expired)
            except sqlite3.Error:
                logger.error("recognition expiry cleanup failed")

    cleanup = asyncio.create_task(sweep())
    try:
        yield
    finally:
        cleanup.cancel()
        with suppress(asyncio.CancelledError):
            await cleanup


router = APIRouter(prefix="/api/v1", route_class=ContractRoute)


async def limited_body(request, limit):
    remaining = limit
    async for chunk in request.stream():
        remaining -= len(chunk)
        if remaining < 0:
            raise api_error(413, "FILE_TOO_LARGE", "提交的内容超过大小限制。")
        yield chunk


@router.post("/sessions", status_code=201)
async def create_session(request: Request):
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
        raise api_error(400, "INVALID_ARGUMENT", "请使用 JSON 对象创建会话。")
    try:
        body = b"".join([chunk async for chunk in limited_body(request, 4096)])
        valid = json.loads(body) == {}
    except (ValueError, RecursionError):
        valid = False
    if not valid:
        raise api_error(400, "INVALID_ARGUMENT", "请使用空 JSON 对象创建会话。")
    data = await run_in_threadpool(request.app.state.upload_store.create_session)
    return reply(201, envelope(request.state.trace_id, data=data))


def form_fields(form):
    if set(form.keys()) != {"session_id", "files", "parts", "consent_cloud"}:
        raise api_error(400, "INVALID_ARGUMENT", "上传字段缺失或包含未知字段。")

    sessions = form.getlist("session_id")
    consents = form.getlist("consent_cloud")
    files = form.getlist("files")
    parts = form.getlist("parts")
    if len(sessions) != 1 or not isinstance(sessions[0], str) or not sessions[0].strip():
        raise api_error(400, "INVALID_ARGUMENT", "请提供一个会话编号。")
    if len(consents) != 1 or consents[0] not in ("true", "false"):
        raise api_error(400, "INVALID_ARGUMENT", "请选择是否同意云端复核。")
    if not 1 <= len(files) <= 3 or len(parts) != len(files):
        raise api_error(400, "INVALID_ARGUMENT", "请为 1–3 张图片分别填写一个部位。")
    if any(not isinstance(file, UploadFile) for file in files) or any(part not in PARTS for part in parts):
        raise api_error(400, "INVALID_ARGUMENT", "图片或拍摄部位无效。")

    return sessions[0], consents[0] == "true", files, parts


async def private_submission(request):
    store = request.app.state.upload_store
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token or len(token.split()) != 1 or token.strip() != token:
        raise api_error(401, "SESSION_INVALID", "请先创建会话。")
    session = await run_in_threadpool(store.authenticate, token)

    keys = request.headers.getlist("idempotency-key")
    if len(keys) != 1 or not keys[0].strip():
        raise api_error(400, "INVALID_ARGUMENT", "请提供一个提交编号。")
    return store, session, keys[0]


@router.post("/images", status_code=201)
async def upload_images(request: Request):
    store, session, key = await private_submission(request)
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "multipart/form-data":
        raise api_error(400, "INVALID_ARGUMENT", "请用表单提交图片。")

    parser = MultiPartParser(
        request.headers, limited_body(request, MAX_UPLOAD_BODY),
        max_files=3, max_fields=5, max_part_size=8 * 1024,
    )
    try:
        form = await parser.parse()
    except MultiPartException as error:
        raise api_error(400, "INVALID_ARGUMENT", "上传表单无效，请一次提交 1–3 张图片。") from error

    try:
        session_id, consent, files, parts = form_fields(form)
        if session_id != session["session_id"]:
            raise api_error(403, "FORBIDDEN_RESOURCE", "图片只能上传到当前会话。")
        if not consent:
            raise api_error(403, "CLOUD_CONSENT_REQUIRED", "请先确认是否同意云端复核。")
        result = await run_in_threadpool(
            save_batch, store, session, key, files, parts, request.state.trace_id,
        )
    finally:
        await form.close()
    return reply(*result)


def save_batch(store, session, key, files, parts, trace_id):
    loaded = [read_image_bytes(file, position) for position, file in enumerate(files, start=1)]
    fingerprint = [[part, media_type, sha256(content).hexdigest()]
                   for part, (media_type, content) in zip(parts, loaded)]
    request_hash = sha256(json.dumps(fingerprint).encode()).hexdigest()
    attempt, previous = store.reserve(session, UPLOAD_ROUTE, key, request_hash)
    if previous is not None:
        return previous

    expires_at = min(session["expires_at"], int(time()) + RETENTION_SECONDS)
    images = []
    try:
        for position, (part, (media_type, content)) in enumerate(zip(parts, loaded), start=1):
            clean = validate_image(content, media_type, position, sanitize=True)
            images.append((uuid4().hex, part, media_type, clean, expires_at))
    except HTTPException as error:
        status = error.status_code
        response = envelope(trace_id, **error.detail)
        images.clear()
    else:
        status = 201
        response = envelope(trace_id, data={
            "images": [
                {"image_id": image_id, "part": part, "expires_at": iso_time(expiry)}
                for image_id, part, _, _, expiry in images
            ],
        })

    store.finish_upload(session, key, attempt, status, response, images)
    return status, response


@router.post("/recognitions")
async def recognize_images(request: Request):
    store, session, key = await private_submission(request)
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
        raise api_error(400, "INVALID_ARGUMENT", "请用 JSON 提交复核请求。")
    try:
        body = b"".join([chunk async for chunk in limited_body(request, 16 * 1024)])
        job = RecognitionRequest.model_validate_json(body)
    except ValidationError as error:
        raise api_error(400, "INVALID_ARGUMENT", "复核参数不符合接口契约。") from error

    if len(set(job.image_ids)) != len(job.image_ids):
        raise api_error(400, "INVALID_ARGUMENT", "复核图片编号不能重复。")
    if job.session_id != session["session_id"]:
        raise api_error(403, "FORBIDDEN_RESOURCE", "只能复核当前会话的图片。")
    if not job.consent_cloud:
        raise api_error(403, "CLOUD_CONSENT_REQUIRED", "请在发送前确认图片外发授权。")

    images = await run_in_threadpool(store.images_for, session, job.image_ids)
    expires_at = min(image["expires_at"] for image in images)
    request_hash = sha256(json.dumps(job.model_dump(), sort_keys=True).encode()).hexdigest()
    attempt, previous = await run_in_threadpool(store.reserve, session, RECOGNITION_ROUTE, key, request_hash)
    if previous is not None:
        return reply(*previous)

    trace_id = request.state.trace_id
    try:
        settings = VisionSettings.from_environment()
        graph = await run_in_threadpool(GraphSnapshot.load)
        local, local_status = await run_in_threadpool(validated_local, job.local_result, len(images), graph)
        if expires_at <= int(time()):
            raise api_error(404, "NOT_FOUND", "图片不可用，请重新选图。")
        output = await asyncio.wait_for(
            asyncio.to_thread(call_vision, settings, images, job.notes, local),
            timeout=PROVIDER_TIMEOUT,
        )
        data = build_recognition(output, images, settings, graph, local, local_status, uuid4().hex)
    except TimeoutError:
        status = 504
        response = envelope(trace_id, "REQUEST_TIMEOUT", "图文复核超时，可继续查看已有的本地结果。")
    except HTTPException as error:
        status = error.status_code
        response = envelope(trace_id, **error.detail)
    else:
        status = 200
        response = envelope(trace_id, data=data)

    await run_in_threadpool(store.finish_recognition, session, key, attempt, status, response, expires_at)
    return reply(status, response)
