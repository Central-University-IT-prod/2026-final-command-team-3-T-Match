FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY src /app/ml/src
COPY data /app/ml/data

ENV PYTHONPATH=/app

CMD ["python", "-m", "ml.src.app"]

