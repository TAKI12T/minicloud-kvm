import sqlite3
import logging
from pathlib import Path
from datetime import datetime, timezone
from contextlib import closing
from uuid import uuid4

from fastapi import Request
from fastapi.responses import JSONResponse

DB_PATH = Path.home() / ".local/state/minicloud/audit.db"

logger = logging.getLogger("minicloud.audit")


def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                request_id TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                actor TEXT NOT NULL,
                method TEXT NOT NULL,
                endpoint TEXT NOT NULL,
                phase TEXT NOT NULL,
                status_code INTEGER
            )
        """)
        conn.commit()

    DB_PATH.chmod(0o600)


def write_log(request, request_id, phase, status=None):
    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.execute("""
            INSERT INTO audit_logs (
                request_id, timestamp, actor, method,
                endpoint, phase, status_code
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            request_id,
            datetime.now(timezone.utc).isoformat(),
            getattr(request.state, "actor", "anonymous"),
            request.method,
            request.url.path,
            phase,
            status
        ))
        conn.commit()


async def audit_request(request: Request, call_next):
    if not request.url.path.startswith("/api/"):
        return await call_next(request)

    request_id = str(uuid4())

    try:
        write_log(request, request_id, "received")
    except sqlite3.Error:
        logger.exception("Journal d'audit indisponible")
        return JSONResponse(
            status_code=503,
            content={"detail": "Journal d'audit indisponible"}
        )

    try:
        response = await call_next(request)
    except Exception:
        write_log(request, request_id, "completed", 500)
        raise

    try:
        write_log(
            request, request_id,
            "completed", response.status_code
        )
    except sqlite3.Error:
        logger.exception(
            "Impossible de journaliser le resultat"
        )

    return response
