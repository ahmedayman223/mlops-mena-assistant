import hashlib
import json
from pathlib import Path

import faiss
import numpy as np

from models import Encoder, E5

data = Path("data")
source = (data / "clean.jsonl").read_bytes()
docs = [json.loads(line) for line in source.splitlines()]
encoder = Encoder()
vectors = np.vstack(
    [encoder.encode(" ".join([d["tags"], d["en"], d["ar"]]), "passage") for d in docs]
)
index = faiss.IndexFlatIP(vectors.shape[1])
index.add(vectors)
faiss.write_index(index, "data/chunks.faiss")
manifest = dict(
    checkpoint=E5,
    sha256=hashlib.sha256(source).hexdigest(),
    ids=[d["id"] for d in docs],
)
(data / "manifest.json").write_text(json.dumps(manifest, indent=2))
