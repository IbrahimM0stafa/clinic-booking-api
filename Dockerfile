# One image for the API, the worker and the migrations. Only the command differs.
FROM python:3.13-slim

WORKDIR /code

# Show logs at once, and don't write .pyc files.
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1

# The packages change less often than the code. Installing them first lets Docker reuse
# this step when only the code has changed.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY alembic.ini start.sh ./
COPY migrations migrations
COPY app app

# Don't run as root. If someone breaks into the app, they can do less.
RUN useradd --no-create-home clinic
USER clinic

EXPOSE 8000
# 0.0.0.0 accepts connections from outside the container.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
