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
CMD ["uv", "run", "main.py"]
