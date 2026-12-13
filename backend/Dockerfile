FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.lock backend/requirements.lock
RUN pip install --no-cache-dir -r backend/requirements.lock
COPY backend backend
COPY scripts scripts
COPY config config
COPY data data
COPY research research
RUN useradd --create-home finpay && mkdir -p /app/runtime && chown -R finpay:finpay /app
USER finpay
ENV PYTHONUNBUFFERED=1
CMD ["python", "-m", "scripts.start_server"]
