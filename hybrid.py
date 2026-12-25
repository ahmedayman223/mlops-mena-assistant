"""Optional model-backed retrieval. Run from the repository root."""

import hashlib
import json
from pathlib import Path
import faiss
from models import E5, Encoder, Selector

raw = Path("data/clean.jsonl").read_bytes()
manifest = json.loads(Path("data/manifest.json").read_text())
docs = [json.loads(line) for line in raw.splitlines()]
index = faiss.read_index("data/chunks.faiss")
if (
    manifest["sha256"] != hashlib.sha256(raw).hexdigest()
    or manifest["checkpoint"] != E5
    or index.ntotal != len(docs)
    or manifest["ids"] != [d["id"] for d in docs]
):
    raise RuntimeError("Index mismatch. Run python index.py")
encoder = Encoder()
selector = Selector()


def similarities(question):
    scores, indices = index.search(encoder.encode(question, "query"), len(docs))
    return zip(indices[0], scores[0])
