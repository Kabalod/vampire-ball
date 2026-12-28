FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gunicorn==23.0.0
COPY app.py wsgi.py ./
COPY static ./static
RUN useradd --uid 10001 --no-create-home ball && mkdir /data && chown ball /data
USER ball
ENV BALL_DATA=/data FLASK_APP=app PYTHONUNBUFFERED=1
VOLUME /data
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s \
  CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/healthz', timeout=4)"]
CMD ["gunicorn", "wsgi:app", "--bind=0.0.0.0:8000", "--workers=1", "--threads=16", "--timeout=120", "--worker-tmp=/dev/shm"]
