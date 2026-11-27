"""A single persistent Chroma server, collection identity includes scan and embedding model."""

import hashlib
import time

import chromadb
from chromadb.config import Settings as ChromaSettings
import httpx
from langchain_chroma import Chroma

from app.ai.rate_limiter import AIUnavailable
from app.core.config import get_settings
from app.rag.embeddings import BoundedGeminiEmbeddings


def vector_store(scan_id: str, deadline: float) -> Chroma:
    settings = get_settings()
    try:
        response = httpx.get(f"http://{settings.chroma_host}:{settings.chroma_port}/api/v2/heartbeat",
                             timeout=min(3, max(0.1, deadline-time.monotonic())), trust_env=False)
        response.raise_for_status()
        client = chromadb.HttpClient(host=settings.chroma_host, port=settings.chroma_port,
                                     settings=ChromaSettings(anonymized_telemetry=False))
        # Chroma 1.5.9 initializes its HTTPX session with timeout=None and exposes no public
        # transport-timeout option. Keep this version-specific adapter isolated and pinned.
        client._server._session.timeout = httpx.Timeout(5)
        identity = hashlib.sha256((settings.gemini_embedding_model + ':768').encode()).hexdigest()[:10]
        collection = f"{settings.chroma_collection}_{scan_id.replace('-', '')}_{identity}"
        return Chroma(client=client, collection_name=collection,
                      embedding_function=BoundedGeminiEmbeddings(scan_id, deadline))
    except AIUnavailable:
        raise
    except Exception:
        raise AIUnavailable("VECTOR_STORE_UNAVAILABLE") from None
