FROM node:22-bookworm-slim AS control
WORKDIR /src
COPY control/package.json ./
RUN npm install --no-audit --no-fund
COPY control/ ./
RUN npm run build

FROM python:3.12-slim-bookworm
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY core/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
COPY core/ core/
COPY protocol/ protocol/
COPY --from=control /src/dist control/dist/
EXPOSE 8080
CMD ["python","-m","core"]
