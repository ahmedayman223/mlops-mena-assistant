import hashlib
import os
from pathlib import Path
from urllib.request import urlretrieve

import sentencepiece as sp
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

E5 = "Xenova/multilingual-e5-small/resolve/761b726dd34fb83930e26aab4e9ac3899aa1fa78/"
FLAN = "Xenova/flan-t5-small/resolve/311454e83bc784267fd7eef5940ee854144abbec/"
artifacts = {
    "model.onnx": (
        E5 + "onnx/model_quantized.onnx",
        "f80102d3f2a1229f387d3c81909990d8945513e347b0eab049f7de3c6f98c193",
    ),
    "sp.model": (
        E5 + "sentencepiece.bpe.model",
        "cfc8146abe2a0488e9e2a0c56de7952f7c11ab059eca145a0a727afce0db2865",
    ),
    "t5-tokenizer.json": (
        FLAN + "tokenizer.json",
        "d7af4599a1914d04aaf44839418757f40ccca4c78033edeba369484978378335",
    ),
    "t5-encoder_model_quantized.onnx": (
        FLAN + "onnx/encoder_model_quantized.onnx",
        "968ce399b8dcdfd4c36833db51e9f78f327f7272ee9e2777fc2b3c8693208e90",
    ),
    "t5-decoder_model_quantized.onnx": (
        FLAN + "onnx/decoder_model_quantized.onnx",
        "7f090cbd1281a9c896a070b424ceb18df45da6e78d16895a14c72387708db216",
    ),
}


def fetch():
    Path("model").mkdir(exist_ok=True)
    for name, (url, digest) in artifacts.items():
        target = Path("model", name)
        path = (
            target if target.exists() else target.with_suffix(".part-" + target.suffix)
        )
        if not target.exists():
            urlretrieve("https://huggingface.co/" + url, path)
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                raise ValueError(f"Checksum failed for {path}")
        path.replace(target)


def session(name):
    options = ort.SessionOptions()
    options.intra_op_num_threads = int(os.getenv("CPU_THREADS", "1"))
    options.enable_cpu_mem_arena = False
    options.add_session_config_entry("session.disable_prepacking", "1")
    return ort.InferenceSession(
        "model/" + name, options, providers=["CPUExecutionProvider"]
    )


class Encoder:
    def __init__(self):
        self.model = session("model.onnx")
        self.tokenizer = sp.SentencePieceProcessor(model_file="model/sp.model")

    def encode(self, text, prefix):
        # XLM-R offsets the base SentencePiece vocabulary by one, with BOS/EOS at 0/2.
        pieces = self.tokenizer.encode(prefix + ": " + text)[:510]
        tokens = [3 if piece == 0 else piece + 1 for piece in pieces]
        ids = np.array([[0, *tokens, 2]], dtype=np.int64)
        inputs = dict(
            input_ids=ids,
            attention_mask=np.ones_like(ids),
            token_type_ids=np.zeros_like(ids),
        )
        vector = self.model.run(None, inputs)[0].mean(axis=1)
        return vector / np.linalg.norm(vector)


class Selector:
    """Generate one evidence label, then render the selected bilingual record."""

    def __init__(self):
        self.decoder = session("t5-decoder_model_quantized.onnx")
        self.encoder = session("t5-encoder_model_quantized.onnx")
        self.tokenizer = Tokenizer.from_file("model/t5-tokenizer.json")
        self.tokenizer.enable_truncation(max_length=384)
        self.labels = [self.tokenizer.encode(c).ids[0] for c in "ABC"]

    def choose(self, question, docs, lang):
        options = [
            f"{label} [{doc['id']}] {doc['en']}" for label, doc in zip("ABC", docs)
        ]
        prompt = (
            "Choose the best answer. Question: "
            + question
            + " Options: "
            + " ".join(options)
        )
        ids = np.array([self.tokenizer.encode(prompt).ids], dtype=np.int64)
        mask = np.ones_like(ids)
        hidden = self.encoder.run(None, dict(input_ids=ids, attention_mask=mask))[0]
        inputs = dict(
            encoder_attention_mask=mask,
            encoder_hidden_states=hidden,
            input_ids=np.zeros((1, 1), dtype=np.int64),
        )
        logits = self.decoder.run(["logits"], inputs)[0][0, -1]
        return docs[int(np.argmax(logits[self.labels[: len(docs)]]))]


if __name__ == "__main__":
    fetch()
