# Ask MENA

A student project that answers questions about MLOps MENA in Arabic and English. The Flask service searches 60 bilingual records from a 19-page guide and displays the supporting excerpt, section and page alongside each answer. The guide reflects December 2026. Check current fees and schedules with the community.

## Run locally

Use Python 3.12. Run all commands from this directory. On Windows, activate the environment with `.venv\Scripts\activate`.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m flask --app app run
```

Open http://127.0.0.1:5000 and try **Community channels**. Click a citation to read its excerpt.

```bash
curl -H 'Content-Type: application/json' -d '{"question":"مين المؤسس؟"}' http://127.0.0.1:5000/api/chat
```

## Architecture

```mermaid
flowchart TD
  UI[Browser] --> API[Flask API]
  API --> Split[Language detection and question splitting]
  Split --> Search[Weighted lexical search]
  Records[Bilingual JSONL records] --> Search
  Records --> Index[Optional E5 and FAISS index]
  Index --> Search
  Search --> Rank[Rank evidence or decline]
  Rank --> Select[Optional FLAN-T5 selection]
  Select --> Cite[Return cited records]
  Rank --> Cite
  Cite --> UI
```

- **app.py** accepts up to 400 characters and caps incoming bodies at 8 KiB. GET /health reports the mode and record count.
- **retrieval.py** handles up to four question fragments per request. It normalizes Arabic spelling, scores matches by term rarity and tag overlap, and deduplicates answers. Missing evidence returns a referral. Keyword overlap can still cause false positives.
- **hybrid.py** combines embedding similarity with the same lexical checks. FLAN-T5 selects a record from up to three candidates. Answers come from the record, so the model cannot invent a new citation.
- **data/clean.jsonl** contains a fixed snapshot. The source PDF, weights and generated index are excluded. The optional extraction script clean.py is specific to the original guide. It needs the original data/mlops-mena-knowledge-base-messy.pdf, PyMuPDF, Poppler and Tesseract with Arabic and English. Back up the snapshot before regenerating it.

## Optional hybrid mode

The first setup downloads pinned ONNX models from Hugging Face and verifies their checksums. Once prepared, inference runs on the CPU without an API key.

```bash
python -m pip install -r neural.txt
python models.py
python index.py
export SEARCH_MODE=hybrid
python -m flask --app app run
```

In PowerShell use `$env:SEARCH_MODE="hybrid"`. Rebuild the index after changing the records. An incompatible or missing index stops hybrid startup.

## Verification

Run the following in each mode. The default mode uses no model downloads.

```bash
python -m unittest -v
python evaluate.py
```

The [lexical](Flask-lexical.md) and [hybrid](Flask-hybrid.md) reports check 28 fixed cases each, including page references, language, refusal and answer fragments. These are regression cases used during development. They do not estimate accuracy on unseen questions.

## Deployment

The Dockerfile builds the lightweight configuration. Run `docker build -t ask-mena .` and `docker run --rm -p 7860:7860 ask-mena`. For a Python host, install requirements.txt and run `gunicorn --bind 0.0.0.0:$PORT --workers 1 --threads 4 app:app`. Set the health check to /health. Deploy behind HTTPS with request rate limits.

This project is independent of the community. Confirm permission to redistribute source material before publishing a new snapshot.
