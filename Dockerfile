FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py retrieval.py ./
COPY data/clean.jsonl data/
COPY static/ static/
USER 10001
ENV PORT=7860
EXPOSE 7860
CMD ["sh","-c","exec gunicorn --bind 0.0.0.0:$PORT --workers 1 --threads 4 --timeout 60 app:app"]
