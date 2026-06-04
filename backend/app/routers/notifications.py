"""In-app notifications (FR-40, generation completion alerts)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user
from app.models import Notification, User

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("")
def list_notifications(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict:
    rows = list(
        db.scalars(
            select(Notification)
            .where(Notification.user_id == user.id)
            .order_by(Notification.created_at.desc())
            .limit(20)
        )
    )
    unread = sum(1 for n in rows if not n.read)
    return {
        "unread": unread,
        "items": [
            {
                "id": n.id,
                "message": n.message,
                "link_route": n.link_route,
                "read": n.read,
                "created_at": n.created_at.isoformat(),
            }
            for n in rows
        ],
    }


@router.post("/{notification_id}/read", status_code=204)
def mark_read(
    notification_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    n = db.get(Notification, notification_id)
    if not n or n.user_id != user.id:
        raise HTTPException(404, detail={"code": "not_found", "message": "Notification not found."})
    n.read = True
    db.commit()
