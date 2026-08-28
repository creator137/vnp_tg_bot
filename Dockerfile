FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir .

RUN addgroup --system bot && adduser --system --ingroup bot bot \
    && mkdir -p /app/data && chown -R bot:bot /app
USER bot

CMD ["python", "-m", "vpn_bot"]

