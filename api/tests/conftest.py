"""Tests run against a throwaway database: TEST_DATABASE_URL (default flatmate_test on localhost)."""
import os

import psycopg
import pytest

TEST_URL = os.environ.get("TEST_DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/flatmate_test")
os.environ["DATABASE_URL"] = TEST_URL
os.environ["AUTH_MODE"] = "dev"
os.environ["PAYMENTS_MODE"] = "mock"
os.environ["JWT_SECRET"] = "test-secret"
os.environ["UPLOAD_DIR"] = "/tmp/flatmate-test-uploads"


def _recreate():
    base, name = TEST_URL.rsplit("/", 1)
    with psycopg.connect(f"{base}/postgres", autocommit=True) as c:
        c.execute(f'drop database if exists "{name}" with (force)')
        c.execute(f'create database "{name}"')


@pytest.fixture(scope="session")
def client():
    _recreate()
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as c:
        yield c


def login(client, phone: str) -> dict:
    assert client.post("/auth/otp/request", json={"phone": phone}).status_code == 200
    r = client.post("/auth/otp/verify", json={"phone": phone, "code": "123456"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}
