import os

from alembic import context
from ctf_common.db import Base
from sqlalchemy import create_engine

from app import models  # noqa: F401  (registers the tables)

engine = create_engine(os.environ["DATABASE_URL"])
with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
