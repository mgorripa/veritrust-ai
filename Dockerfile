FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends iverilog \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src/ src/
RUN pip install --no-cache-dir -e .
RUN useradd --create-home --uid 10001 veritrust && mkdir -p /app/.veritrust \
    && chown -R veritrust:veritrust /app
USER veritrust
ENTRYPOINT ["veritrust"]
CMD ["doctor"]
