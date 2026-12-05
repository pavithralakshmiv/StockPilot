"""Dev helper: create tables. Use Alembic (`alembic revision --autogenerate`) for real migrations."""
from app import models  # noqa: F401
from app.database.connection import Base, engine

if __name__ == "__main__":
    Base.metadata.create_all(engine)
