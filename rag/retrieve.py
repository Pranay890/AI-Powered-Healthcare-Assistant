"""Hybrid ranking of evidence across short queries and long reports."""

import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from math import log

from .indexer import Passage, encode, windows

STOP = {
    "the",
    "a",
    "an",
    "and",
    "are",
    "or",
    "for",
    "in",
    "my",
    "what",
    "why",
    "how",
    "does",
    "is",
    "it",
    "i",
    "to",
    "with",
    "of",
    "have",
    "please",
    "can",
    "you",
    "tell",
    "me",
    "this",
    "report",
    "test",
    "explain",
    "result",
    "results",
    "medical",
    "symptoms",
    "symptom",
    "has",
    "from",
    "there",
    "about",
    "on",
    "feel",
    "feeling",
    "lab",
    "blood",
    "show",
    "do",
    "mean",
    "means",
    "would",
    "should",
    "could",
    "be",
    "was",
    "value",
    "levels",
    "level",
}


def terms(text):
    return set(re.findall(r"[a-z][a-z0-9]+", text.lower())) - STOP


@dataclass(frozen=True)
class Hit:
    passage: Passage
    score: float


def legacy_search(store, text, k=4):
    parts = [p for p in windows(text, 64, 12) if terms(p)]
    if not parts:
        return []
    # Exact scan is cheap for a small library. Lexical reranking protects acronyms.
    scores, ids = store.index.search(encode(parts), len(store.docs))
    best = {}
    for part, row, indices in zip(parts, scores, ids):
        query = terms(part)
        for cosine, i in zip(row, indices):
            doc = store.docs[i]
            shared = query & terms(doc.text)
            if not shared and cosine < 0.54:
                continue
            if cosine < 0.28 and not any(len(t) >= 3 for t in shared):
                continue
            score = (
                float(cosine) + 0.24 * min(2, len(shared)) + (0.06 if doc.url else 0)
            )
            best[doc] = max(best.get(doc, 0), score)
    ranked = sorted(best, key=best.get, reverse=True)
    return [Hit(doc, best[doc]) for doc in ranked[:k] if best[doc] >= 0.44]


# A small corpus fits in memory. Compute document statistics once per reference version.

ALIASES = {
    "hgb": "hemoglobin",
    "haemoglobin": "hemoglobin",
    "plt": "platelets",
    "hct": "hematocrit",
    "ekg": "ecg",
    "cephalalgia": "headache",
    "pyrexia": "fever",
    "dyspnea": "shortness of breath",
    "dyspnoea": "shortness of breath",
    "tiredness": "fatigue",
}
NOISE = STOP | {
    "mg",
    "dl",
    "mmol",
    "iu",
    "miu",
    "referencevalue",
    "rangevalue",
    "high",
    "low",
    "current",
    "previous",
    "sample",
    "checked",
    "patient",
    "clinic",
    "normal",
    "date",
    "results",
}


def tokens(text):
    return [t for t in re.findall(r"[a-z][a-z0-9]+", text.lower()) if t not in NOISE]


@lru_cache(maxsize=4)
def statistics(docs):
    counts = [Counter(tokens(d.text)) for d in docs]
    df = Counter(word for counts_ in counts for word in counts_)
    avg = sum(c.total() for c in counts) / max(1, len(docs))
    idf = {t: log(1 + (len(docs) - n + 0.5) / (n + 0.5)) for t, n in df.items()}
    return counts, idf, avg or 1


def search(store, text, k=4, *, mode="hybrid", linked=False):
    if mode == "legacy":
        return legacy_search(store, text, k)
    if mode not in {"hybrid", "dense", "bm25"}:
        raise ValueError("Unknown retrieval mode")
    expanded = re.sub(
        r"\b[a-z]+\b",
        lambda m: ALIASES.get(m[0].lower(), m[0]),
        text,
        flags=re.IGNORECASE,
    )
    parts = [p for p in windows(expanded, 64, 12) if tokens(p)]
    if not parts or k <= 0:
        return []
    counts, idf, avg = statistics(store.docs)
    if mode != "bm25":
        similarities, indices = store.index.search(encode(parts), len(store.docs))
    best = {}
    for n, part in enumerate(parts):
        q = set(tokens(part))
        cosine = {} if mode == "bm25" else dict(zip(indices[n], similarities[n]))
        for i, doc in enumerate(store.docs):
            if linked and not doc.url:
                continue
            dense = float(cosine.get(i, 0))
            c = counts[i]
            shared = q & c.keys()
            # A generic hemoglobin query and an A1C query name different tests.
            # Don't use the shared word alone to confuse their two lab summaries.
            if mode == "hybrid" and doc.url:
                a1c = {"hba1c", "a1c", "glycated"}
                if (
                    a1c & c.keys()
                    and not (a1c & q)
                    and q & {"hemoglobin", "hb"}
                    and not (shared - {"hemoglobin"})
                ):
                    continue
                if "cbc" in c and q & a1c and not (shared - {"hemoglobin"}):
                    continue
            norm = 1.2 * (0.25 + 0.75 * c.total() / avg)
            bm = sum(idf[t] * c[t] * 2.2 / (c[t] + norm) for t in shared)
            if mode == "dense":
                score = dense if dense >= 0.54 else 0
            elif mode == "bm25":
                score = bm
            else:
                if not shared and dense < 0.54:
                    continue
                score = 0.64 * dense + 0.36 * bm / (bm + 1.5) + (0.09 if doc.url else 0)
                if score < 0.34 and not any(idf[t] > 1.8 for t in shared):
                    continue
            if score > 0:
                best[doc] = max(score, best.get(doc, 0))
    chosen = []
    while best and len(chosen) < k:

        def rerank(d):
            if mode != "hybrid":
                return best[d]
            a = terms(d.text)
            overlap = max(
                (
                    len(a & terms(h.passage.text))
                    / max(1, len(a | terms(h.passage.text)))
                    for h in chosen
                ),
                default=0,
            )
            return best[d] - 0.22 * overlap

        doc = max(best, key=rerank)
        best_score = best.pop(doc)
        if all(doc.text.casefold() != h.passage.text.casefold() for h in chosen):
            chosen.append(Hit(doc, best_score))
    return chosen
