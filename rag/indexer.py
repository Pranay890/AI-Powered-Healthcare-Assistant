"""Build a versioned local reference index. Run with python -m rag.indexer."""
from dataclasses import asdict, dataclass
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

import faiss
import numpy as np
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "Data"
CACHE = ROOT / ".rag-cache" / "references.npz"
MODEL = "sentence-transformers/all-MiniLM-L6-v2"
REV = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
VERSION = f"v1:{MODEL}:{REV}"


@dataclass(frozen=True)
class Passage:
    source: str
    text: str
    url: str = ""


def sources():
    return [DATA / "lab_notes.json", DATA / "medical_guidelines.pdf",
            *sorted((DATA / "references").glob("*.pdf"))]


def fingerprint():
    digest = hashlib.sha256(VERSION.encode())
    for path in sources():
        digest.update(path.name.encode())
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def windows(text, size=90, overlap=15):
    words = text.split()
    for start in range(0, len(words), size - overlap):
        yield " ".join(words[start:start + size])
        if start + size >= len(words):
            break


def passages():
    notes, handbook, *extra = sources()
    for note in json.loads(notes.read_text(encoding="utf8")):
        yield Passage("MedlinePlus summary | " + note["title"], note["text"], note["url"])
    # This demo handbook has numbered headings and DEL-encoded bullets.
    # Exclude drug, treatment, emergency and home remedy sections.
    section = None
    for number, page in enumerate(PdfReader(handbook).pages, 1):
        for line in (page.extract_text() or "").splitlines():
            line = line.strip()
            heading = re.match(r"^(\d+)\. ", line)
            if heading:
                section = heading[1]
            elif section in {"1", "3"} and line.startswith(("\x7f", "•")):
                yield Passage(f"Demo handbook | p. {number}, section {section}",
                              line[1:].strip())
    for path in extra:
        count = 0
        for number, page in enumerate(PdfReader(path).pages, 1):
            for i, chunk in enumerate(windows(page.extract_text() or ""), 1):
                count += 1
                yield Passage(f"{path.name} | p. {number}, excerpt {i}", chunk)
        if not count:
            raise ValueError(f"No selectable text in {path.name}")


@lru_cache(maxsize=1)
def encoder():
    from sentence_transformers import SentenceTransformer
    try:
        return SentenceTransformer(MODEL, revision=REV, device="cpu", local_files_only=True)
    except OSError:
        return SentenceTransformer(MODEL, revision=REV, device="cpu")


def encode(texts):
    return np.asarray(encoder().encode(texts, normalize_embeddings=True,
                                      show_progress_bar=False), dtype="float32")


class Store:
    def __init__(self, docs, vectors):
        if vectors.shape != (len(docs), 384) or not docs or not np.isfinite(vectors).all():
            raise ValueError("Invalid embedding cache")
        self.docs = tuple(docs)
        self.index = faiss.IndexFlatIP(384)
        self.index.add(vectors)


def build_index():
    version = fingerprint()
    docs = list(passages())
    vectors = encode([d.text for d in docs])
    store = Store(docs, vectors)
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=CACHE.parent, delete=False) as f:
        np.savez_compressed(f, version=version, vectors=vectors,
                            docs=json.dumps([asdict(d) for d in docs]))
    Path(f.name).replace(CACHE)
    return store


def load_store(version):
    import zipfile
    try:
        with np.load(CACHE, allow_pickle=False) as data:
            if str(data["version"]) == version:
                docs = [Passage(**d) for d in json.loads(str(data["docs"]))]
                return Store(docs, data["vectors"])
    except (OSError, ValueError, KeyError, TypeError, EOFError, zipfile.BadZipFile):
        pass
    return build_index()


if __name__ == "__main__":
    print(f"Indexed {len(build_index().docs)} passages in {CACHE}")
