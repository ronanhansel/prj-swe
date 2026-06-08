"""Notifications: deep-link format (FR-40) + list/mark-read round-trip.

Guards the dead-link regression where the generation-complete notification
pointed at `/teacher/courses/{id}/chapters/{id}` (plural) and 404'd. The real
Next.js route is `/teacher/course/{id}/chapter/{cid}` (singular).
"""
from __future__ import annotations

from sqlalchemy import select

from app.jobs import chapter_route
from app.models import Notification, User

from tests.conftest import auth_header


def test_chapter_route_uses_singular_segments():
    route = chapter_route(7, 42)
    assert route == "/teacher/course/7/chapter/42"
    # the plural form was the bug — make sure we never regress to it
    assert "/courses/" not in route
    assert "/chapters/" not in route


def test_notifications_list_and_mark_read(client, db_session):
    headers = auth_header(client, role="teacher", email="notify@test.edu")
    user = db_session.scalar(
        select(User).where(User.email == "notify@test.edu")
    )
    db_session.add(
        Notification(
            user_id=user.id,
            message="Lecture for “Intro” is ready.",
            link_route=chapter_route(1, 1),
            read=False,
        )
    )
    db_session.commit()

    resp = client.get("/api/v1/notifications", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["unread"] == 1
    assert len(body["items"]) == 1
    item = body["items"][0]
    assert item["link_route"] == "/teacher/course/1/chapter/1"
    assert item["read"] is False

    # mark it read → unread count drops to zero
    nid = item["id"]
    resp = client.post(f"/api/v1/notifications/{nid}/read", headers=headers)
    assert resp.status_code == 204

    resp = client.get("/api/v1/notifications", headers=headers)
    assert resp.json()["unread"] == 0


def test_notifications_are_user_scoped(client, db_session):
    """A teacher must not see or mark another user's notifications."""
    owner = auth_header(client, role="teacher", email="owner@test.edu")
    other = auth_header(client, role="teacher", email="other@test.edu")

    owner_user = db_session.scalar(
        select(User).where(User.email == "owner@test.edu")
    )
    n = Notification(user_id=owner_user.id, message="private", link_route=None, read=False)
    db_session.add(n)
    db_session.commit()
    db_session.refresh(n)

    # the other teacher sees an empty feed
    resp = client.get("/api/v1/notifications", headers=other)
    assert resp.status_code == 200
    assert resp.json()["items"] == []

    # and cannot mark the owner's notification read
    resp = client.post(f"/api/v1/notifications/{n.id}/read", headers=other)
    assert resp.status_code == 404
