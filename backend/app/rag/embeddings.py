"""Tokenizing + a dependency-free hashed sub-word embedder.

This is NOT a neural model: it matches shared sub-words (get_user ~ getUser ~ user). Swap `embed`
for sentence-transformers / an embeddings API (and the store for Chroma/FAISS) for true semantic search."""
import math
import re
import zlib
from collections import Counter

DIM = 1024
STOP = set("the a an is are was be to of in on for and or how what does do why where which this that it with from "
           "explain me my about can you show find tell".split())


def tokenize(text: str) -> list[str]:
    out = []
    for w in re.findall(r"[A-Za-z_][A-Za-z0-9_]*|\d+", text):
        out.append(w.lower())
        parts = re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+", w)
        if len(parts) > 1:
            out += [p.lower() for p in parts]
    return out


def embed(tokens: list[str]) -> dict[int, float]:
    vec: dict[int, float] = {}
    for t, tf in Counter(t for t in tokens if t not in STOP).items():
        h = zlib.crc32(t.encode())
        vec[h % DIM] = vec.get(h % DIM, 0.0) + (1 if (h >> 10) & 1 else -1) * (1 + math.log(tf))
    norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
    return {k: v / norm for k, v in vec.items()}


def cosine(a: dict[int, float], b: dict[int, float]) -> float:
    if len(a) > len(b):
        a, b = b, a
    return sum(v * b.get(k, 0.0) for k, v in a.items())