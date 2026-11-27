"""Deterministic, dependency-free retrieval for a small demo corpus."""

import math
import re
from collections import Counter

from .fixtures import Document


def tokens(value: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", value.lower())


def retrieve(question: str, documents: tuple[Document, ...], limit: int = 3) -> list[Document]:
    """Rank title and text with smoothed TF-IDF; stable ties use document ID."""
    query = set(tokens(question)) - {"what", "when", "how", "does", "the", "is", "a", "do", "i", "to", "and"}
    if not query:
        return []
    indexed = [(doc, Counter(tokens(doc.title) * 3 + tokens(doc.text))) for doc in documents]
    document_frequency = Counter(term for _, counts in indexed for term in counts)
    ranked = []
    for doc, counts in indexed:
        score = sum((1 + math.log(counts[t])) * math.log(1 + (len(documents) + 1) / (document_frequency[t] + 1)) for t in query if counts[t])
        if score:
            ranked.append((score, doc))
    ranked.sort(key=lambda row: (-row[0], row[1].id))
    return [doc for _, doc in ranked[:limit]]
