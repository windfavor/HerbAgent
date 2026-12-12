import json
from time import time
from uuid import uuid4

from fastapi import HTTPException

from .herbs import KnowledgeError

CHAT_ROUTE = "/api/v1/chat"
LEASE_SECONDS = 45
HISTORY_LIMIT = 4


def stale():
    return KnowledgeError(409, "CONTEXT_CHANGED", "查询对象已变化，请更新后再提问")


class ChatStore:
    def __init__(self, sessions):
        self.sessions = sessions
        with sessions.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS chat_messages (
                    message_id INTEGER PRIMARY KEY,
                    session_id TEXT NOT NULL REFERENCES sessions ON DELETE CASCADE,
                    context_revision INTEGER NOT NULL,
                    question TEXT NOT NULL,
                    topic TEXT,
                    target_herb_id TEXT,
                    formula_ids TEXT NOT NULL DEFAULT '[]',
                    answer TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS chat_history ON chat_messages
                    (session_id, context_revision, message_id);
                CREATE TABLE IF NOT EXISTS chat_leases (
                    session_id TEXT PRIMARY KEY REFERENCES sessions ON DELETE CASCADE,
                    attempt TEXT NOT NULL,
                    lease_until INTEGER NOT NULL
                );
            """)
            db.execute("BEGIN IMMEDIATE")
            columns = {row[1] for row in db.execute("PRAGMA table_info(chat_messages)")}
            if "target_herb_id" not in columns:
                db.execute("ALTER TABLE chat_messages ADD COLUMN target_herb_id TEXT")
            if "formula_ids" not in columns:
                db.execute("ALTER TABLE chat_messages ADD COLUMN formula_ids TEXT NOT NULL DEFAULT '[]'")
            db.commit()

    def authorize(self, authorization: str, session_id: str):
        scheme, _, token = authorization.partition(" ")
        if scheme.casefold() != "bearer" or not token or len(token.split()) != 1 or token.strip() != token:
            raise KnowledgeError(401, "SESSION_INVALID", "请先创建会话")
        try:
            session = self.sessions.authenticate(token)
        except HTTPException as error:
            raise KnowledgeError(error.status_code, error.detail["code"], error.detail["message"]) from error
        if session["session_id"] != session_id:
            raise KnowledgeError(403, "FORBIDDEN_RESOURCE", "只能访问当前会话")
        return session_id

    @staticmethod
    def snapshot(db, session_id):
        row = db.execute(
            "SELECT active_herb_id, context_revision, expires_at FROM sessions WHERE session_id = ?",
            (session_id,),
        ).fetchone()
        if row is None or row["expires_at"] <= int(time()):
            raise KnowledgeError(401, "SESSION_INVALID", "会话已过期，请重新开始")
        return row

    def change(self, session_id, revision, herb_id):
        with self.sessions.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            current = self.snapshot(db, session_id)
            if current["context_revision"] != revision:
                raise stale()
            db.execute(
                "UPDATE sessions SET active_herb_id=?, context_revision=? WHERE session_id=?",
                (herb_id, revision + 1, session_id),
            )
        return {"active_herb_id": herb_id, "context_revision": revision + 1}

    def begin(self, session_id, revision, key, fingerprint):
        now = int(time())
        lookup = (session_id, CHAT_ROUTE, key)
        with self.sessions.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            current = self.snapshot(db, session_id)
            if current["context_revision"] != revision:
                raise stale()
            previous = db.execute(
                """
                SELECT request_hash, status, response_json FROM idempotency
                WHERE session_id=? AND route=? AND key=?
                """, lookup,
            ).fetchone()
            if previous is not None:
                if previous["request_hash"] != fingerprint:
                    raise KnowledgeError(409, "IDEMPOTENCY_CONFLICT", "同一请求编号只能用于原问题和上下文")
                if previous["status"] is not None:
                    return {"replay": (previous["status"], json.loads(previous["response_json"]))}

            lease = db.execute("SELECT lease_until FROM chat_leases WHERE session_id=?", (session_id,)).fetchone()
            if lease is not None and lease["lease_until"] > now:
                raise KnowledgeError(409, "REQUEST_IN_PROGRESS", "本会话仍在处理上一条问题")
            attempt = uuid4().hex
            lease_until = now + LEASE_SECONDS
            db.execute(
                """
                INSERT INTO chat_leases VALUES (?, ?, ?)
                ON CONFLICT (session_id) DO UPDATE SET attempt=excluded.attempt, lease_until=excluded.lease_until
                """, (session_id, attempt, lease_until),
            )
            db.execute(
                """
                INSERT INTO idempotency
                    (session_id, route, key, request_hash, attempt, lease_until, expires_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (session_id, route, key) DO UPDATE
                    SET attempt=excluded.attempt, lease_until=excluded.lease_until
                """, (*lookup, fingerprint, attempt, lease_until, current["expires_at"]),
            )
            history = [dict(row) for row in db.execute(
                """
                SELECT topic, target_herb_id, formula_ids FROM chat_messages
                WHERE session_id=? AND context_revision=?
                ORDER BY message_id DESC LIMIT ?
                """, (session_id, revision, HISTORY_LIMIT),
            )][::-1]
            for message in history:
                message["formula_ids"] = json.loads(message["formula_ids"])
            return {"attempt": attempt, "active_herb_id": current["active_herb_id"], "history": history}

    def release(self, session_id, attempt):
        with self.sessions.connect() as db:
            db.execute("DELETE FROM chat_leases WHERE session_id=? AND attempt=?", (session_id, attempt))

    def finish(self, session_id, revision, key, attempt, status, payload, question, topic, target_herb_id, formula_ids):
        with self.sessions.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            current = self.snapshot(db, session_id)
            if current["context_revision"] != revision:
                raise stale()
            lease = db.execute(
                "SELECT 1 FROM chat_leases WHERE session_id=? AND attempt=? AND lease_until>?",
                (session_id, attempt, int(time())),
            ).fetchone()
            if lease is None:
                raise KnowledgeError(409, "REQUEST_IN_PROGRESS", "本次请求已经失效，请重新提交")
            updated = db.execute(
                """
                UPDATE idempotency SET status=?, response_json=?
                WHERE session_id=? AND route=? AND key=? AND attempt=? AND status IS NULL
                """, (status, json.dumps(payload, ensure_ascii=False), session_id, CHAT_ROUTE, key, attempt),
            )
            if updated.rowcount != 1:
                raise KnowledgeError(409, "REQUEST_IN_PROGRESS", "本次请求已经失效，请重新提交")
            if status == 200 and payload["data"]["status"] == "answered":
                db.execute(
                    """
                    INSERT INTO chat_messages
                        (session_id, context_revision, question, topic, target_herb_id, formula_ids, answer)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (session_id, revision, question, topic, target_herb_id, json.dumps(formula_ids), payload["data"]["answer"]),
                )
            db.execute("DELETE FROM chat_leases WHERE session_id=? AND attempt=?", (session_id, attempt))
