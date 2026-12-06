"""Initial StockPilot schema (additive, non-destructive).

Uses create_all(checkfirst=True): tables that already exist are left untouched, so running this against a
database that already holds data never drops, truncates or recreates anything. If an existing table has a
different shape than app/models.py, compare it manually and add an explicit follow-up migration
(`alembic revision --autogenerate -m "sync"` then review it carefully before applying).
"""
from alembic import op

from app.models import Base

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    Base.metadata.create_all(bind=op.get_bind(), checkfirst=True)


def downgrade():
    # Intentionally a no-op: this project never drops business data automatically.
    pass
