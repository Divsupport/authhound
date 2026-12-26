# the recipe for the lunch box
FROM python:3.12-slim
RUN pip install --no-cache-dir uv
WORKDIR /app
# first the tools (slow, but Docker remembers this part)
COPY pyproject.toml uv.lock* .python-version ./
RUN uv sync --no-dev
# then our own files (fast)
# the app runs as a normal user, not as the boss of the container
RUN useradd --create-home app && chown app /app
COPY --chown=app . .
USER app
ENV HF_HOME=/models PYTHONUNBUFFERED=1
EXPOSE 8000
CMD ["uv", "run", "--no-sync", "uvicorn", "web:app", "--host", "0.0.0.0", "--port", "8000", \
     "--workers", "2", "--timeout-keep-alive", "75", \
     "--proxy-headers", "--forwarded-allow-ips", "*"]
