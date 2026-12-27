FROM python:3.12-slim-bookworm
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg flac && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY core/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt "numpy>=2,<3"
COPY core/ core/
COPY protocol/ protocol/
COPY worker/ worker/
CMD ["python","-m","worker.ingest"]
