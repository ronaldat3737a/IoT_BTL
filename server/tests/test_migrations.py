from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext

from app.database import get_engine
from app.models import Base


def test_models_match_migrations():
    with get_engine().connect() as connection:
        differences = compare_metadata(MigrationContext.configure(connection), Base.metadata)

    assert differences == []
