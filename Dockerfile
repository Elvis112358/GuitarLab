# Server GuitarLaba za hosting (Railway ga sam nađe u korijenu repozitorija). Samo server/: bez enginea, audija i modela.
#   docker build -t guitarlab-server .   (ulaz ograničava .dockerignore)
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    GUITARLAB_HOST=0.0.0.0

WORKDIR /app
COPY requirements-server.txt .
RUN pip install -r requirements-server.txt
COPY server/ server/

RUN useradd --create-home --uid 10001 guitarlab
USER guitarlab

# Port daje hosting (PORT); migracije se primijene pri pokretanju (python -m server).
CMD ["python", "-m", "server"]
