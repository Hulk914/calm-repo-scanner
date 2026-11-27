"""Allowlisted graph questions first; semantic synthesis only when usable indexed evidence exists."""

import time
from uuid import uuid4

from langsmith import traceable

from app.ai.llm_client import complete
from app.ai.rate_limiter import AIUnavailable
from app.ai.structured_outputs import ArchitectureAnswer
from app.core.config import get_settings
from app.dependency_graph.models import ArchitectureGraph
from app.observability.tracing import trace_scope
from app.rag.indexer import retrieve
from app.services.artifact_service import read_json


@traceable(name="architecture.graph_lookup", run_type="tool")
def graph_answer(question: str, graph: ArchitectureGraph, scan: dict) -> dict | None:
    text = question.lower()
    nodes = {node.id: node for node in graph.nodes}
    evidence_ids = []
    facts = []
    answer = ""
    source = "DETERMINISTIC"
    if any(word in text for word in ("improve", "recommend", "redesign")) and not any(word in text for word in ("fail", "violat")):
        return None
    if any(word in text for word in ("database", "postgres", "mysql", "mongodb", "data access")):
        targets = [node for node in graph.nodes if node.type in {"database", "data_gateway"} and
                   ("database" in text or node.name.lower() in text or node.technology.lower() in text or
                    ("postgres" in text and "postgres" in node.technology.lower()))]
        edges = [edge for edge in graph.relationships if edge.destination in {node.id for node in targets} and edge.relationship_type == "DATA_ACCESS"]
        facts = [{"source": nodes[edge.source].name, "database": nodes[edge.destination].name,
                  "technology": nodes[edge.destination].technology, "evidence_status": edge.evidence_status} for edge in edges]
        evidence_ids = [key for edge in edges for key in edge.evidence_ids]
        answer = "; ".join(f"{item['source']} uses {item['database']} ({item['technology']}, {item['evidence_status'].lower()})" for item in facts)
        if not answer:
            answer, source = "The stored graph does not establish a matching data-access relationship.", "INSUFFICIENT_EVIDENCE"
    elif any(word in text for word in ("technolog", "stack", "framework", "package")):
        technologies = sorted({node.technology for node in graph.nodes})
        answer = "Detected technologies: " + ", ".join(technologies) if technologies else "No supported technologies were established."
        facts = [{"component": node.name, "technology": node.technology} for node in graph.nodes]
        evidence_ids = [key for node in graph.nodes for key in node.evidence_ids]
    elif "circular" in text or "cycle" in text:
        cycles = graph.cycles()
        answer = "; ".join(" → ".join(nodes[key].name for key in cycle) for cycle in cycles) if cycles else "No cycles were found in the discovered runtime and internal-source dependency graph."
        facts = [{"cycle": [nodes[key].name for key in cycle]} for cycle in cycles]
        cycle_ids = {key for cycle in cycles for key in cycle}
        evidence_ids = [key for edge in graph.relationships if edge.source in cycle_ids and edge.destination in cycle_ids for key in edge.evidence_ids]
    elif "external" in text:
        edges = [edge for edge in graph.relationships if nodes[edge.destination].module_path == "external"]
        facts = [{"source": nodes[edge.source].name, "external_component": nodes[edge.destination].name,
                  "protocol": edge.protocol} for edge in edges]
        answer = "; ".join(f"{item['source']} connects to {item['external_component']} using {item['protocol']}" for item in facts) or "No external communication was established by supported static evidence."
        evidence_ids = [key for edge in edges for key in edge.evidence_ids]
    elif any(word in text for word in ("fail", "verification", "governance", "compliance", "violat")):
        report = scan.get("governance", {})
        failed = [item for item in report.get("findings", []) if item["status"] == "FAIL"]
        facts = [{"rule_id": item["rule_id"], "description": item["description"], "recommendation": item["recommendation"]} for item in failed]
        answer = "; ".join(f"{item['rule_id']}: {item['description']}" for item in failed) or "There are no recorded failed rules. Review unknown rules and verification coverage before drawing conclusions."
        evidence_ids = [key for item in failed for key in item["evidence_ids"]]
    elif "pattern" in text or "three tier" in text or "three-tier" in text:
        first = any(nodes[edge.source].type == "frontend" and nodes[edge.destination].type == "service" and edge.relationship_type == "RUNTIME_COMMUNICATION" for edge in graph.relationships)
        second = any(nodes[edge.source].type == "service" and nodes[edge.destination].type == "database" and edge.relationship_type == "DATA_ACCESS" for edge in graph.relationships)
        answer = "The evidence supports a frontend → application service → database arrangement." if first and second else "The available evidence does not establish a complete three-tier arrangement. Other architecture styles have not been formally classified."
        evidence_ids = [key for edge in graph.relationships if edge.relationship_type in {"RUNTIME_COMMUNICATION", "DATA_ACCESS"} for key in edge.evidence_ids]
        if not (first and second):
            source = "INSUFFICIENT_EVIDENCE"
    else:
        return None
    return {"answer": answer, "source": source, "graph_facts": facts, "evidence_ids": sorted(set(evidence_ids))[:30]}


def answer_question(scan: dict, question: str) -> dict:
    settings = get_settings()
    question_id = str(uuid4())
    deadline = time.monotonic() + settings.qa_deadline_seconds
    with trace_scope("archlens.ask", scan["id"], question_id=question_id) as trace:
        try:
            graph = ArchitectureGraph.model_validate(read_json(scan["id"], "dependency-graph.json"))
        except (ValueError, LookupError, OSError):
            result = {"answer": "Architecture evidence is not available for this scan yet.", "source": "INSUFFICIENT_EVIDENCE", "evidence_ids": []}
            graph = ArchitectureGraph()
        else:
            result = graph_answer(question, graph, scan)
            if result is None:
                try:
                    if not scan.get("summary", {}).get("rag", {}).get("indexed_chunks"):
                        raise AIUnavailable(settings.ai_status if settings.ai_status != "CONFIGURED" else "CONTEXT_NOT_INDEXED")
                    context = retrieve(scan["id"], question, deadline)
                    if not context:
                        result = {"answer": "No relevant indexed evidence was retrieved for this question.", "source": "INSUFFICIENT_EVIDENCE", "evidence_ids": []}
                    else:
                        response = complete(scan["id"] + "-" + question_id,
                                "Answer the supplied question using only the graph facts and retrieved evidence. Cite the supplied evidence IDs.",
                                {"question": question, "nodes": [node.model_dump() for node in graph.nodes[:15]],
                                 "relationships": [edge.model_dump() for edge in graph.relationships[:20]], "context": context}, ArchitectureAnswer, deadline)
                        if not response.evidence_ids or not set(response.evidence_ids) <= {entry["evidence_id"] for entry in context}:
                            raise AIUnavailable("INVALID_RESPONSE")
                        result = {**response.model_dump(), "source": "RAG_ENHANCED"}
                except AIUnavailable as error:
                    result = {"answer": "Open-ended AI reasoning is unavailable. You can still ask about technologies, database connections, external dependencies, cycles, patterns, and recorded rule failures.",
                              "source": "AI_UNAVAILABLE", "reason": error.status, "evidence_ids": []}
        wanted = set(result.get("evidence_ids", []))
        result["evidence"] = [item.model_dump() for item in graph.evidence if item.id in wanted]
        result.setdefault("limitations", graph.limitations)
        result["question_id"] = question_id
    result["trace"] = trace
    return result
