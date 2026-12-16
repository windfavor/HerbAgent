import json
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from secrets import token_urlsafe
from time import time
from uuid import uuid4

from fastapi import HTTPException

RETENTION_SECONDS = 24 * 60 * 60
UPLOAD_LEASE_SECONDS = 120
UPLOAD_ROUTE = "/api/v1/images"
RECOGNITION_ROUTE = "/api/v1/recognitions"


def api_error(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status, detail={"code": code, "message": message})


def iso_time(timestamp: int) -> str:
    return datetime.fromtimestamp(timestamp, timezone.utc).isoformat()


class UploadStore:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY,
                    token_hash TEXT NOT NULL UNIQUE,
                    expires_at INTEGER NOT NULL,
                    active_herb_id TEXT,
                    context_revision INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS images (
                    image_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL REFERENCES sessions ON DELETE CASCADE,
                    storage_key TEXT NOT NULL UNIQUE,
                    part TEXT NOT NULL,
                    media_type TEXT NOT NULL,
                    content_sha256 TEXT NOT NULL,
                    content BLOB NOT NULL,
                    expires_at INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS recognitions (
                    recognition_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL REFERENCES sessions ON DELETE CASCADE,
                    response_json TEXT NOT NULL,
                    expires_at INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS idempotency (
                    session_id TEXT NOT NULL REFERENCES sessions ON DELETE CASCADE,
                    route TEXT NOT NULL,
                    key TEXT NOT NULL,
                    request_hash TEXT NOT NULL,
                    attempt TEXT NOT NULL,
                    lease_until INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL,
                    status INTEGER,
                    response_json TEXT,
                    PRIMARY KEY (session_id, route, key)
                );
            """)
        self.purge_expired()

    @contextmanager
    def connect(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys = ON")
            db.execute("PRAGMA secure_delete = ON")
            yield db

    def purge_expired(self):
        now = int(time())
        with self.connect() as db:
            db.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,))
            db.execute("DELETE FROM images WHERE expires_at <= ?", (now,))
            db.execute("DELETE FROM recognitions WHERE expires_at <= ?", (now,))
            db.execute("DELETE FROM idempotency WHERE expires_at <= ?", (now,))

    def create_session(self):
        token = token_urlsafe(32)
        session_id = uuid4().hex
        expires_at = int(time()) + RETENTION_SECONDS
        with self.connect() as db:
            db.execute(
                "INSERT INTO sessions (session_id, token_hash, expires_at) VALUES (?, ?, ?)",
                (session_id, sha256(token.encode()).hexdigest(), expires_at),
            )
        return {
            "session_id": session_id,
            "access_token": token,
            "expires_at": iso_time(expires_at),
            "active_herb_id": None,
            "context_revision": 0,
        }

    def authenticate(self, token: str):
        with self.connect() as db:
            session = db.execute(
                "SELECT session_id, expires_at FROM sessions WHERE token_hash = ? AND expires_at > ?",
                (sha256(token.encode()).hexdigest(), int(time())),
            ).fetchone()
        if session is None:
            raise api_error(401, "SESSION_INVALID", "会话无效或已过期，请重新开始。")
        return session

    def reserve(self, session, route: str, key: str, request_hash: str):
        now = int(time())
        lookup = (session["session_id"], route, key)
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if session["expires_at"] <= now:
                raise api_error(401, "SESSION_INVALID", "会话已过期，请重新开始。")

            previous = db.execute(
                "SELECT * FROM idempotency WHERE session_id = ? AND route = ? AND key = ?",
                lookup,
            ).fetchone()
            if previous is not None:
                if previous["request_hash"] != request_hash:
                    raise api_error(409, "IDEMPOTENCY_CONFLICT", "同一提交编号只能用于同一批图片和标注。")
                if previous["status"] is not None:
                    return None, (previous["status"], json.loads(previous["response_json"]))
                if previous["lease_until"] > now:
                    raise api_error(409, "REQUEST_IN_PROGRESS", "刚才的图片仍在处理中，请稍后再试。")

            attempt = uuid4().hex
            db.execute(
                """
                INSERT INTO idempotency (
                    session_id, route, key, request_hash, attempt, lease_until, expires_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (session_id, route, key) DO UPDATE
                    SET attempt = excluded.attempt, lease_until = excluded.lease_until
                """,
                (*lookup, request_hash, attempt, now + UPLOAD_LEASE_SECONDS, session["expires_at"]),
            )
        return attempt, None

    @contextmanager
    def finish(self, session, route, key, attempt, status, response):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            now = int(time())
            if session["expires_at"] <= now:
                raise api_error(401, "SESSION_INVALID", "会话已过期，请重新开始。")

            result = db.execute(
                """
                UPDATE idempotency
                SET status = ?, response_json = ?
                WHERE session_id = ? AND route = ? AND key = ? AND attempt = ? AND status IS NULL
                """,
                (status, json.dumps(response, ensure_ascii=False), session["session_id"], route, key, attempt),
            )
            if result.rowcount != 1:
                raise api_error(409, "REQUEST_IN_PROGRESS", "另一请求正在处理这次提交，请稍后再试。")

            yield db

    def finish_upload(self, session, key, attempt, status, response, images):
        with self.finish(session, UPLOAD_ROUTE, key, attempt, status, response) as db:
            db.executemany(
                """
                INSERT INTO images (
                    image_id, session_id, storage_key, part, media_type, content_sha256, content, expires_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    (image_id, session["session_id"], uuid4().hex, part, media_type,
                     sha256(content).hexdigest(), content, expires_at)
                    for image_id, part, media_type, content, expires_at in images
                ),
            )

    def images_for(self, session, image_ids):
        placeholders = ", ".join("?" for _ in image_ids)
        with self.connect() as db:
            rows = db.execute(
                f"""
                SELECT image_id, part, media_type, content, expires_at FROM images
                WHERE session_id = ? AND expires_at > ? AND image_id IN ({placeholders})
                """,
                (session["session_id"], int(time()), *image_ids),
            ).fetchall()
        by_id = {row["image_id"]: row for row in rows}
        if len(by_id) != len(image_ids):
            raise api_error(404, "NOT_FOUND", "图片不可用，请重新选图。")
        return [by_id[image_id] for image_id in image_ids]

    def has_recognized_candidate(self, session_id, recognition_id, herb_id):
        with self.connect() as db:
            row = db.execute(
                "SELECT response_json FROM recognitions "
                "WHERE session_id = ? AND recognition_id = ? AND expires_at > ?",
                (session_id, recognition_id, int(time())),
            ).fetchone()
        if row is None:
            return False
        recognition = json.loads(row["response_json"])
        return recognition["status"] == "recognized" and any(
            candidate["herb_id"] == herb_id for candidate in recognition["candidates"]
        )

    def finish_recognition(self, session, key, attempt, status, response, expires_at):
        with self.finish(session, RECOGNITION_ROUTE, key, attempt, status, response) as db:
            if status == 200:
                if expires_at <= int(time()):
                    raise api_error(404, "NOT_FOUND", "图片不可用，请重新选图。")
                db.execute(
                    "INSERT INTO recognitions VALUES (?, ?, ?, ?)",
                    (response["data"]["recognition_id"], session["session_id"],
                     json.dumps(response["data"], ensure_ascii=False), expires_at),
                )
