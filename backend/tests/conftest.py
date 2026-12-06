import os
import time
import uuid

os.environ["DATABASE_URL"] = "sqlite+pysqlite://"  # in-memory
os.environ["SUPABASE_JWT_SECRET"] = "test-secret-test-secret-test-secret-123"
os.environ["CORS_ORIGINS"] = "http://localhost:5173"

import jwt
import pytest
from fastapi.testclient import TestClient

from app.database import engine
from app.main import app
from app.models import Base

SECRET = os.environ["SUPABASE_JWT_SECRET"]


def make_token(user_id=None, email="owner@example.com", exp_in=3600, verified=True):
    uid = str(user_id or uuid.uuid4())
    payload = {"sub": uid, "email": email, "aud": "authenticated", "exp": int(time.time()) + exp_in,
               "user_metadata": {"email_verified": verified}}
    return jwt.encode(payload, SECRET, algorithm="HS256"), uid


@pytest.fixture(autouse=True)
def fresh_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield


@pytest.fixture()
def client():
    return TestClient(app)


class Actor:
    def __init__(self, client, email, business_name=None):
        self.c = client
        self.token, self.uid = make_token(email=email)
        self.email = email
        self.h = {"Authorization": f"Bearer {self.token}"}
        if business_name:
            r = client.post("/api/business", json={"name": business_name, "owner_name": "Owner"}, headers=self.h)
            assert r.status_code == 201, r.text
            self.bid = r.json()["business_id"]
            self.h["X-Business-ID"] = self.bid

    def get(self, p, **kw): return self.c.get(p, headers=self.h, **kw)
    def post(self, p, json=None, **kw): return self.c.post(p, json=json, headers=self.h, **kw)
    def put(self, p, json=None): return self.c.put(p, json=json, headers=self.h)
    def delete(self, p): return self.c.delete(p, headers=self.h)


@pytest.fixture()
def owner(client):
    return Actor(client, "owner@example.com", "Acme Traders")


@pytest.fixture()
def other(client):
    return Actor(client, "other@example.com", "Other Co")
