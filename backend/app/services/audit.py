from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session

from ..models import AuditLog


def log_event(
    db: Session,
    *,
    action: str,
    outcome: str,
    user_id: str | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    entry = AuditLog(
        user_id=user_id,
        action=action,
        outcome=outcome,
        details_json=json.dumps(details or {}, ensure_ascii=False),
    )
    db.add(entry)
    db.flush()
