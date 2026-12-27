#!/bin/sh
# Starts the API on Render: update the tables, then run the server.
set -e # stop if the migration fails, instead of starting with old tables
alembic upgrade head
# "exec" replaces this script with uvicorn, so uvicorn receives the stop signal.
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
