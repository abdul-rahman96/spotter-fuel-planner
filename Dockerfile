FROM python:3.13.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    SPOTTER_ROUTING_MODE=fixture \
    SPOTTER_DATABASE=/var/lib/spotter/planner.sqlite3

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt \
    && install -d -o 10001 -g 10001 /var/lib/spotter

COPY manage.py planner.toml ./
COPY fuel_planner/ ./fuel_planner/
COPY fixtures/ ./fixtures/
COPY tests/ ./tests/

USER 10001:10001
EXPOSE 8000
STOPSIGNAL SIGINT

CMD ["sh", "-c", "python manage.py migrate --noinput && exec python manage.py runserver 0.0.0.0:8000 --noreload"]
