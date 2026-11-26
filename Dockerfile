FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
FROM base AS api
COPY control control
USER 10001
CMD ["uvicorn", "control.api:app", "--host", "0.0.0.0", "--port", "8000"]

FROM base AS simulation
RUN apt-get update && apt-get install -y --no-install-recommends fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*
COPY alembic.ini .
COPY migrations migrations
COPY simulation simulation

FROM simulation AS tests
COPY requirements-test.txt .
RUN pip install --no-cache-dir -r requirements-test.txt
COPY tests tests
COPY control control
USER 10001
CMD ["python", "-m", "pytest", "-p", "no:cacheprovider", "-q", "--ignore=tests/test_robot.py", "--ignore=tests/test_batch.py", "--ignore=tests/test_robot_cli.py"]

FROM python:3.12-slim AS browser
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PLAYWRIGHT_BROWSERS_PATH=/opt/browsers HOME=/tmp
WORKDIR /app
COPY requirements-robot.txt .
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir -r requirements-robot.txt
RUN python -m playwright install --with-deps --only-shell chromium \
    && rm -rf /var/lib/apt/lists/*

FROM browser AS robot
COPY robot robot
USER 10001
ENTRYPOINT ["python", "-m", "robot"]

FROM browser AS worker
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY control control
COPY robot robot
USER 10001
CMD ["python", "-m", "control.worker"]

FROM browser AS robot-tests
COPY requirements.txt requirements-test.txt .
RUN pip install --no-cache-dir -r requirements.txt -r requirements-test.txt
COPY --from=simulation /app/ /app/
COPY tests tests
COPY control control
COPY robot robot
USER 10001
CMD ["python", "-m", "pytest", "-p", "no:cacheprovider", "-q", "tests/test_robot.py", "tests/test_batch.py", "tests/test_robot_cli.py"]

FROM simulation AS runtime
USER 10001
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn simulation.app:app --host 0.0.0.0 --port 8000"]
