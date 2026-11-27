"""Index bounded sanitized evidence windows, preserving line provenance and content identity."""

import hashlib
from itertools import islice
import time

from langchain_core.documents import Document
from langsmith import traceable

from app.ai.llm_client import ensure_available
from app.ai.rate_limiter import AIUnavailable
from app.core.config import get_settings
from app.dependency_graph.models import ArchitectureGraph
from app.rag.vector_store import vector_store


def documents(scan_id: str, graph: ArchitectureGraph) -> list[Document]:
    settings = get_settings()
    result: list[Document] = []
    seen: set[str] = set()
    priority = {"configured_endpoint": 0, "database_host_configuration": 0, "container_service": 1,
                "api_route": 2, "framework_manifest": 3}
    for evidence in sorted(graph.evidence, key=lambda item: priority.get(item.category, 5)):
        step = settings.rag_chunk_size_chars - settings.rag_chunk_overlap_chars
        for start in range(0, len(evidence.snippet), step):
            text = evidence.snippet[start:start + settings.rag_chunk_size_chars]
            digest = hashlib.sha256(text.encode()).hexdigest()
            if digest in seen:
                continue
            seen.add(digest)
            result.append(Document(page_content=text, metadata={
                "scan_id": scan_id, "repository": evidence.repository, "commit_sha": evidence.commit_sha,
                "file_path": evidence.file_path, "start_line": evidence.start_line + evidence.snippet[:start].count('\n'),
                "end_line": evidence.end_line, "content_hash": digest, "category": evidence.category,
                "evidence_id": evidence.id,
            }))
            if len(result) >= settings.max_chunks_per_scan:
                return result
    return result


@traceable(name="architecture.index_context", run_type="chain")
def index(scan_id: str, graph: ArchitectureGraph, deadline: float) -> dict:
    ensure_available()
    store = vector_store(scan_id, deadline)
    selected = documents(scan_id, graph)
    settings = get_settings()
    indexed = 0
    for start in range(0, len(selected), settings.embedding_batch_size):
        batch = selected[start:start + settings.embedding_batch_size]
        ids = [scan_id + '-' + document.metadata["content_hash"] for document in batch]
        try:
            existing = set(store.get(ids=ids)["ids"])
            new = [(identity, document) for identity, document in zip(ids, batch) if identity not in existing]
            if new:
                store.add_documents([document for _, document in new], ids=[identity for identity, _ in new])
            indexed += len(batch)
        except AIUnavailable as error:
            return {"status": "PARTIAL" if indexed else error.status, "indexed_chunks": indexed,
                    "selected_chunks": len(selected), "warning": error.status}
        except Exception:
            return {"status": "PARTIAL" if indexed else "UNAVAILABLE", "indexed_chunks": indexed,
                    "selected_chunks": len(selected), "warning": "INDEXING_UNAVAILABLE"}
    return {"status": "SUCCESS", "indexed_chunks": indexed, "selected_chunks": len(selected)}


@traceable(name="architecture.semantic_retrieval", run_type="retriever")
def retrieve(scan_id: str, question: str, deadline: float) -> list[dict]:
    ensure_available()
    settings = get_settings()
    store = vector_store(scan_id, deadline)
    try:
        matches = store.similarity_search_with_score(question[:settings.question_max_chars], k=settings.rag_top_k,
                                                    filter={"scan_id": scan_id})
        result = []
        budget = settings.max_ai_context_chars // 2
        for document, distance in matches:
            if document.metadata.get("scan_id") != scan_id:
                raise AIUnavailable("RETRIEVAL_ISOLATION_REJECTED")
            excerpt = document.page_content[:budget]
            result.append({"text": excerpt, "distance": float(distance), **document.metadata})
            budget -= len(excerpt)
            if budget <= 0:
                break
        return result
    except AIUnavailable:
        raise
    except Exception:
        raise AIUnavailable("RETRIEVAL_UNAVAILABLE") from None
