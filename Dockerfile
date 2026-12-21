FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg antiword \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --system --uid 10001 --create-home homeapp \
    && install -d -o homeapp /data /backup
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY --chown=homeapp backend backend
COPY --chown=homeapp frontend frontend
COPY --chown=homeapp run.py .
ENV HOME_DATA=/data HOME_BACKUP=/backup PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER homeapp
EXPOSE 3000
CMD ["python", "run.py"]
