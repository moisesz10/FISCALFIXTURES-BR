FROM python:3.12-slim

LABEL org.opencontainers.image.title="FiscalFixtures BR"
LABEL org.opencontainers.image.description="Brazilian Fiscal Documents Testing Toolkit"
LABEL org.opencontainers.image.licenses="MIT"

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY pyproject.toml README.md LICENSE ./
COPY src ./src

RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir .

ENTRYPOINT ["fiscalfixtures"]
CMD ["--help"]
