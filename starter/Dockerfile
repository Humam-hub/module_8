# Small image, non-root user, one process. Build: docker build -t aiapi .  Run: docker run -p 8000:8000 --env-file .env aiapi
FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY aiapi ./aiapi
COPY data/docs ./data/docs
RUN useradd --create-home appuser && mkdir -p data/uploads && chown -R appuser /app
USER appuser
EXPOSE 8000
HEALTHCHECK CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"
CMD ["uvicorn", "aiapi.main:app", "--host", "0.0.0.0", "--port", "8000"]
