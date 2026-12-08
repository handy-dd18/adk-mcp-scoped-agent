# One image for mcp, service, issuer and relay. ROLE selects which one runs.
FROM python:3.13-slim
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir .
USER 1000
CMD ["python", "-m", "scoped_agent.main"]
