import sqlite3

from contextlib import closing

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.api_auth import require_admin
from backend.audit import DB_PATH


router = APIRouter(
    prefix="/api/audit",
    tags=["Audit"],
    dependencies=[Depends(require_admin)]
)


@router.get("")
def get_audit_logs(
    actor: str | None = Query(default=None, max_length=32),
    status_code: int | None = Query(default=None, ge=100, le=599),
    limit: int = Query(default=50, ge=1, le=200),
    before_id: int | None = Query(default=None, ge=1)
):
    conditions = ["phase = 'completed'"]
    params = []

    if actor is not None:
        conditions.append("actor = ?")
        params.append(actor)

    if status_code is not None:
        conditions.append("status_code = ?")
        params.append(status_code)

    if before_id is not None:
        conditions.append("id < ?")
        params.append(before_id)

    where = " AND ".join(conditions)

    query = f"""
        SELECT id, request_id, timestamp, actor,
               method, endpoint, status_code
        FROM audit_logs
        WHERE {where}
        ORDER BY id DESC
        LIMIT ?
    """

    try:
        uri = DB_PATH.resolve().as_uri() + "?mode=ro"

        with closing(sqlite3.connect(uri, uri=True)) as conn:
            conn.row_factory = sqlite3.Row

            rows = conn.execute(
                query,
                params + [limit + 1]
            ).fetchall()

    except sqlite3.Error:
        raise HTTPException(
            status_code=503,
            detail="Journaux d'audit indisponibles"
        )

    items = [dict(row) for row in rows[:limit]]

    next_before_id = (
        items[-1]["id"]
        if len(rows) > limit
        else None
    )

    return {
        "items": items,
        "count": len(items),
        "limit": limit,
        "next_before_id": next_before_id
    }
