FROM node:22-bookworm-slim AS web
WORKDIR /src
COPY control/package.json ./
RUN npm install --no-audit --no-fund
COPY control/ ./
RUN npm run build

FROM python:3.12-slim-bookworm AS runtime
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY core/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
COPY core/ core/
COPY protocol/ protocol/
# Identical initial ownership regardless of which container creates the volume first.
RUN install -d -o 19012 -g 19014 -m 0700 /data && \
    install -d -o 19012 -g 19014 -m 0750 /import-requests && \
    install -d -o 19013 -g 19014 -m 0750 /import-results /music && \
    touch /data/.lab /music/.lab /import-requests/.lab /import-results/.lab

FROM runtime AS labcore
COPY --from=web /src/dist control/dist/
USER 19012:19014
CMD ["python","-m","core"]

FROM runtime AS labworker
RUN pip install --no-cache-dir "numpy>=2,<3"
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg flac && rm -rf /var/lib/apt/lists/*
COPY worker/ worker/
COPY scripts/dr_reference.py scripts/dr_reference.py
COPY deployment/lab/seed.py seed.py
USER 19013:19014
CMD ["python","seed.py"]
