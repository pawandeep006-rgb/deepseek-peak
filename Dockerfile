FROM python:3.13-alpine

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src

WORKDIR /app

COPY pyproject.toml README.md LICENSE ./
COPY src ./src

RUN addgroup -S -g 10001 app \
    && adduser -S -D -H -u 10001 -G app -h /home/app app

USER app

EXPOSE 8099

ENTRYPOINT ["python", "-m", "deepseek_peak"]
CMD ["serve", "--host", "0.0.0.0", "--port", "8099"]
