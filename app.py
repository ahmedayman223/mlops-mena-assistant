"""HTTP entry point for the bilingual community guide."""

import re
import threading
from flask import Flask, jsonify, request
from retrieval import answer, docs, neural

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 8192
slots = threading.BoundedSemaphore(1 if neural else 8)


@app.get("/health")
def health():
    return jsonify(
        status="ok", records=len(docs), mode="hybrid" if neural else "lexical"
    )


@app.errorhandler(413)
def too_large(error):
    return jsonify(error="Request too large."), 413


@app.get("/")
def home():
    return app.send_static_file("index.html")


@app.post("/api/chat")
def chat():
    payload = request.get_json(silent=True)
    question = payload.get("question") if isinstance(payload, dict) else None
    if (
        not isinstance(question, str)
        or not 1 <= len(question.strip()) <= 400
        or not re.search(r"[a-zA-Z0-9ء-ي]", question)
    ):
        return jsonify(error="Enter a question of 1–400 characters."), 400
    if not slots.acquire(timeout=4):
        return jsonify(error="The CPU is busy. Please try again shortly."), 503
    try:
        return jsonify(answer(question.strip()))
    finally:
        slots.release()
