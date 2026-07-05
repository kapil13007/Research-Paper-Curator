# Build context: repository root (see docker-compose.yml)
FROM apache/airflow:2.9.2-python3.11
COPY airflow/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --timeout=300 --retries=5 -r /tmp/requirements.txt
COPY --chown=airflow:root ingestion /opt/airflow/ingestion_pkg/ingestion
COPY --chown=airflow:root scripts /opt/airflow/scripts
ENV PYTHONPATH="/opt/airflow/ingestion_pkg"
