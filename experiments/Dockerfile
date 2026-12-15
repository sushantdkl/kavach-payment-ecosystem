# Built from the repository folder after kavach-pay/ai, whose statistics it uses.
FROM kavach-pay/ai:0.2.0
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /bin/uv
USER root
RUN uv pip install --python /app/.venv/bin/python --no-cache "aiohttp==3.13.2"
COPY src/experiments /app/.venv/lib/python3.12/site-packages/experiments
USER 10001
ENTRYPOINT ["python", "-m", "experiments"]
