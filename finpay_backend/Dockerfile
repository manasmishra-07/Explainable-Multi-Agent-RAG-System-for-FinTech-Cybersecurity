FROM python:3.12-slim
WORKDIR /app
COPY finpay_backend/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY finpay_backend /app/finpay_backend
CMD ["sh", "-c", "python finpay_backend/manage.py migrate --noinput && python finpay_backend/manage.py collectstatic --noinput && gunicorn finpay_backend.config.wsgi:application --bind 0.0.0.0:8001 --workers 2 --timeout 60"]
