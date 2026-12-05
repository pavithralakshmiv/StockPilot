import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core import config

config.settings.jwt_secret = "test-secret"

from app import models  # noqa: E402,F401
from app.database.connection import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture()
def client():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override
    yield TestClient(app)
    app.dependency_overrides.clear()


def token(uid: str) -> str:
    return jwt.encode({"sub": uid, "aud": "authenticated"}, "test-secret", algorithm="HS256")


def auth(uid: str, business_id: int | None = None) -> dict:
    h = {"Authorization": f"Bearer {token(uid)}"}
    if business_id:
        h["X-Business-Id"] = str(business_id)
    return h


@pytest.fixture()
def shop(client):
    """Business with an admin ('owner') and a product with 10 units."""
    bid = client.post("/api/businesses", json={"name": "Test Shop", "owner_name": "Owner"},
                      headers=auth("owner")).json()["id"]
    h = auth("owner", bid)
    p = client.post("/api/products", json={"name": "Mouse", "sku": "M1", "purchase_price": "300",
                    "selling_price": "500", "min_stock": 3, "opening_quantity": 10}, headers=h).json()
    return client, bid, h, p
