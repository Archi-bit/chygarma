FROM python:3.12.13-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt \
    && groupadd --system chygarma \
    && useradd --system --gid chygarma chygarma \
    && mkdir -p /app/media /app/staticfiles \
    && chown chygarma:chygarma /app/media /app/staticfiles

COPY . .
USER chygarma
EXPOSE 8000
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", "--access-logfile", "-", "--access-logformat", "%(m)s %(U)s %(s)s %(L)s"]
