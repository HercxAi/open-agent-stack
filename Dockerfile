FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md LICENSE ./
COPY src ./src
COPY config ./config
COPY skills ./skills

RUN pip install --no-cache-dir .

ENV OAS_HOST=0.0.0.0
ENV OAS_PORT=8787
ENV OAS_LLM_BASE_URL=http://ollama:11434/v1
ENV OAS_SEARXNG_URL=http://searxng:8080
ENV OAS_APPROVAL_MODE=queue

EXPOSE 8787

CMD ["oas", "serve", "--host", "0.0.0.0", "--port", "8787"]
