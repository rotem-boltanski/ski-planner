FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "anthropic>=0.60"
COPY src ./src
COPY data ./data
# /data is the disk that stays when the server is replaced (see fly.toml)
ENV PYTHONPATH=src PYTHONUNBUFFERED=1 SKI_DB=/data/ski.db SKI_ON_INTERNET=1
EXPOSE 8080
CMD ["uvicorn", "ski_planner.api:app", "--host", "0.0.0.0", "--port", "8080", "--proxy-headers", "--forwarded-allow-ips", "*"]
