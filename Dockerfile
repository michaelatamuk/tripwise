FROM python:3.11-slim

WORKDIR /app
RUN pip install --no-cache-dir uv
COPY pyproject.toml uv.lock* ./
COPY . .
RUN uv sync --frozen || uv sync

ENV HOST=0.0.0.0
ENV PORT=3025
EXPOSE 3025
VOLUME ["/app/data"]
HEALTHCHECK --interval=30s --timeout=5s --start-period=25s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:3025/health', timeout=4)"
CMD ["uv", "run", "main.py"]
