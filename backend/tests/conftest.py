"""Pytest fixtures: isolated in-memory DB + TestClient with dependency override."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def sync_broker(db_session, monkeypatch):
    """Run jobs inline on the test DB.

    Two bits of wiring are needed because jobs run outside the request:
    1. ``jobs.dispatch`` opens its own ``SessionLocal`` (module-bound to the real
       file DB), so we rebind it to a sessionmaker on the test's StaticPool engine
       — the same single connection the TestClient uses, so committed rows are
       visible to the job and vice-versa.
    2. The routers call ``get_broker()``; we swap in a ``SynchronousBroker`` so
       ``enqueue`` dispatches inline (no threads, deterministic, observable).
    Returns the broker so tests can also enqueue directly.
    """
    from sqlalchemy.orm import sessionmaker

    from app import jobs
    from app.broker import SynchronousBroker

    TestSession = sessionmaker(
        bind=db_session.get_bind(), autoflush=False, autocommit=False
    )
    monkeypatch.setattr(jobs, "SessionLocal", TestSession)
    broker = SynchronousBroker()
    monkeypatch.setattr("app.routers.materials.get_broker", lambda: broker)
    monkeypatch.setattr("app.routers.chapters.get_broker", lambda: broker)
    monkeypatch.setattr("app.broker.get_broker", lambda: broker)
    return broker


def register(client, role="teacher", email=None, password="Passw0rd"):
    email = email or f"{role}@test.edu"
    resp = client.post(
        "/api/v1/auth/register",
        json={"name": f"Test {role}", "email": email, "password": password, "role": role},
    )
    return resp


def auth_header(client, role="teacher", email=None, password="Passw0rd"):
    email = email or f"{role}@test.edu"
    resp = register(client, role=role, email=email, password=password)
    if resp.status_code == 409:
        resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
