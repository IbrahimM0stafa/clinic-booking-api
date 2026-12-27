"""Alembic runs this file for every command. It connects Alembic to our app."""

from logging.config import fileConfig

from alembic import context

# Importing a models file registers its table on Base. A table that is missing here
# is invisible to "alembic revision --autogenerate".
import app.auth.models
import app.bookings.models
import app.clinics.models
import app.doctors.models
import app.reminders.models
import app.slots.models  # noqa: F401
from app.core.database import Base, engine

if context.config.config_file_name is not None:
    fileConfig(context.config.config_file_name, disable_existing_loggers=False)

with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
