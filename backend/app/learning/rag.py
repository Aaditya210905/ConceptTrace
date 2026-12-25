"""Concept-filtered Qdrant retrieval. No model downloads for the default demo."""

import os
import re
from hashlib import blake2b
from importlib.util import find_spec
from threading import Lock
from uuid import NAMESPACE_URL, uuid5

from qdrant_client import QdrantClient, models

from ..core.deployment import is_production
from .config import ROOT
from .curriculum import NOTES

FIELDS = ("rule", "example", "analogy", "trap", "hint", "question")


def notes():
    for page, (concept, note) in enumerate(NOTES.items(), 1):
        for field in FIELDS:
            yield {
                "concept_id": concept,
                "subject": "Mathematics",
                "difficulty": "Beginner",
                "content_type": field,
                "source": "ConceptTrace math notes",
                "page": page,
                "language": "English",
                "text": getattr(note, field),
                "misconception_id": (
                    {
                        "unit_fractions": "FRACTION_001",
                        "inverse_operations": "ALGEBRA_001",
                    }.get(concept)
                    if field == "trap"
                    else None
                ),
            }


def lexical(text):
    vector = [0.0] * 512
    for word in re.findall(r"\w+", text.lower()):
        key = blake2b(word.encode(), digest_size=2).digest()
        vector[int.from_bytes(key) % len(vector)] += 1
    return vector


class Index:
    def __init__(self, documents):
        url = os.getenv("QDRANT_URL")
        self.client = (
            QdrantClient(url=url, api_key=os.getenv("QDRANT_API_KEY") or None, timeout=5)
            if url
            else QdrantClient(":memory:")
        )
        self.model = None
        mode = os.getenv("LEARNING_EMBEDDINGS", "").strip().lower() or "auto"
        cache = ROOT / "data" / "huggingface"
        cached = mode == "auto" and not is_production() and any(
            cache.glob(
                "hub/models--sentence-transformers--all-MiniLM-L6-v2/snapshots/*/model.safetensors"
            )
        )
        semantic = mode == "minilm" or (
            mode == "auto" and cached and find_spec("sentence_transformers") is not None
        )
        if semantic:
            os.environ.setdefault("HF_HOME", str(ROOT / "data" / "huggingface"))
            from sentence_transformers import SentenceTransformer

            self.model = SentenceTransformer(
                "sentence-transformers/all-MiniLM-L6-v2",
                device="cpu",
                local_files_only=True,
            )
        self.name = os.getenv("QDRANT_COLLECTION", "concepttrace_learning") + (
            "_minilm" if semantic else "_lexical"
        )
        if not self.client.collection_exists(self.name):
            self.client.create_collection(
                self.name,
                vectors_config=models.VectorParams(
                    size=384 if semantic else 512, distance=models.Distance.COSINE
                ),
            )
        vectors = self.encode([d["text"] for d in documents])
        points = [
            models.PointStruct(
                id=str(
                    uuid5(
                        NAMESPACE_URL,
                        f"{d['concept_id']}/{d['source']}/{d['page']}/{d['content_type']}",
                    )
                ),
                payload=d,
                vector=v,
            )
            for d, v in zip(documents, vectors, strict=True)
        ]
        self.client.upsert(self.name, points=points, wait=True)

    def encode(self, texts):
        return (
            self.model.encode(texts).tolist()
            if self.model
            else [lexical(text) for text in texts]
        )

    def search(self, concept, query):
        response = self.client.query_points(
            self.name,
            query=self.encode([query])[0],
            query_filter=models.Filter(
                must=[
                    models.FieldCondition(
                        key="concept_id", match=models.MatchValue(value=concept)
                    )
                ]
            ),
            limit=10,
        )
        return [p.payload for p in response.points]


_lock = Lock()
_index = None


def initialize(extra=()):
    global _index
    with _lock:
        if _index is None:
            _index = Index([*notes(), *extra])
        return _index


def retrieve(concept, message, mode):
    field = {
        "simple": "rule",
        "steps": "example",
        "visual": "example",
        "check": "trap",
    }.get(mode, mode)
    authored = [d for d in notes() if d["concept_id"] == concept]
    try:
        ranked = initialize().search(concept, message)
    except Exception:
        ranked = []
    # Keep the rule and an intervention even when no keywords match.
    preferred = [
        d for d in authored if d["content_type"] in {field, "rule", "example", "trap"}
    ]
    unique = {}
    for doc in preferred + ranked + authored:
        if doc["concept_id"] == concept:
            unique.setdefault(doc["text"], doc)
    return list(unique.values())[: len(preferred) + 1]
