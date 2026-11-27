"""Conditional evidence-first StateGraph. Every node calls an implemented application service."""

from pathlib import Path
import time

from langgraph.graph import StateGraph, START, END

from app.ai.llm_client import complete
from app.ai.rate_limiter import AIUnavailable
from app.ai.structured_outputs import Enrichment, ArchitectureReview
from app.calm.mapper import map_graph, PROTOCOLS
from app.calm.validator import validate
from app.calm.renderer import render as render_calm
from app.core.config import get_settings
from app.db.repositories import get_scan, transition
from app.dependency_graph.models import ArchitectureGraph, Relationship, stable_id
from app.governance.policy_engine import verify
from app.rag.indexer import index, retrieve
from app.scanner.discovery import Discovery
from app.scanner.file_inventory import inventory
from app.scanner.repo_fetcher import retrieve as fetch_repository
from app.services.artifact_service import save_json
from app.workflows.diagram_generator import workflow_diagrams
from app.workflows.state import ScanState


def guarded(stage: str, operation):
    def execute(state: ScanState) -> dict:
        if time.monotonic() >= state["deadline"]:
            raise TimeoutError("Scan deadline exceeded")
        transition(state["scan_id"], stage=stage, message=stage.replace("_", " ").capitalize())
        result = operation(state)
        scan = get_scan(state["scan_id"])
        completed = list(dict.fromkeys([*scan["completed_stages"], stage]))
        transition(state["scan_id"], completed_stages=completed)
        return result
    execute.__name__ = stage.lower()
    return execute


def fetch(state: ScanState) -> dict:
    root = get_settings().repository_storage_dir / state["scan_id"]
    commit = fetch_repository(state["scan"], root)
    transition(state["scan_id"], resolved_commit=commit)
    return {"repository_directory": str(root), "commit": commit}


def inventory_node(state: ScanState) -> dict:
    paths, warnings = inventory(Path(state["repository_directory"]))
    return {"paths": paths, "warnings": [*state.get("warnings", []), *warnings]}


def discover(state: ScanState) -> dict:
    graph = Discovery(Path(state["repository_directory"]), state["paths"], state["scan"]["repository"],
                      state["commit"], state["scan"]["source_kind"]).run()
    return {"graph": graph.model_dump(mode="json"), "warnings": [*state.get("warnings", []), *graph.warnings]}


def build_graph(state: ScanState) -> dict:
    graph = ArchitectureGraph.model_validate(state["graph"])
    graph.network()  # Validate that the independent multigraph can be reconstructed.
    save_json(state["scan_id"], "dependency-graph.json", graph.model_dump(mode="json"))
    save_json(state["scan_id"], "evidence.json", [item.model_dump(mode="json") for item in graph.evidence])
    return {}


def index_node(state: ScanState) -> dict:
    try:
        result = index(state["scan_id"], ArchitectureGraph.model_validate(state["graph"]), state["deadline"])
        warnings = list(state.get("warnings", []))
        if result.get("warning"):
            warnings.append("Semantic indexing has limited availability: " + result["warning"])
        return {"rag": result, "ai_status": result["status"], "warnings": warnings}
    except AIUnavailable as error:
        return {"rag": {"status": error.status, "indexed_chunks": 0}, "ai_status": error.status,
                "warnings": [*state.get("warnings", []), "Semantic indexing unavailable: " + error.status]}


def enrich(state: ScanState) -> dict:
    graph = ArchitectureGraph.model_validate(state["graph"])
    try:
        context = retrieve(state["scan_id"], "Ambiguous service, frontend and database communication relationships", state["deadline"])
        proposal = complete(state["scan_id"], "Propose only missing relationships that the evidence independently supports. Do not change existing facts.",
                            {"nodes": [node.model_dump() for node in graph.nodes[:30]], "context": context}, Enrichment, state["deadline"])
        nodes, evidence = {node.id: node for node in graph.nodes}, {item.id: item for item in graph.evidence}
        accepted, rejected = [], 0
        for item in proposal.relationships:
            source, destination = nodes.get(item.source), nodes.get(item.destination)
            cited = [evidence[key] for key in item.evidence_ids if key in evidence]
            category_ok = item.relationship_type in {"RUNTIME_COMMUNICATION", "DATA_ACCESS", "INTERNAL_SOURCE"}
            source_ok = source and any(key in source.evidence_ids or evidence[key].file_path.startswith(source.module_path + "/") for key in item.evidence_ids if key in evidence)
            target_ok = destination and any(destination.name.lower() in entry.snippet.lower() for entry in cited)
            support_ok = any(entry.category in {"configured_endpoint", "database_host_configuration", "workspace_dependency", "http_client_usage"} for entry in cited)
            if not (item.source != item.destination and category_ok and source_ok and target_ok and support_ok and len(cited) == len(item.evidence_ids)):
                rejected += 1
                continue
            if any(edge.source == item.source and edge.destination == item.destination and edge.relationship_type == item.relationship_type for edge in graph.relationships):
                continue
            edge = Relationship(id=stable_id("edge", f"{item.source}:{item.destination}:{item.relationship_type}:{item.protocol}"),
                    source=item.source, destination=item.destination, relationship_type=item.relationship_type,
                    protocol=item.protocol, evidence_status="INFERRED", evidence_ids=item.evidence_ids)
            graph.relationships.append(edge)
            accepted.append(edge.model_dump())
        save_json(state["scan_id"], "ai-enrichment.json", {"accepted": accepted, "rejected": rejected, "limitations": proposal.limitations}, "gemini-advisory")
        return {"graph": graph.model_dump(mode="json"), "ai_status": "SUCCESS"}
    except AIUnavailable as error:
        return {"ai_status": error.status, "warnings": [*state.get("warnings", []), "AI enrichment unavailable: " + error.status]}


def fallback(state: ScanState) -> dict:
    scan = get_scan(state["scan_id"])
    skipped = ["AI_ENRICHMENT"]
    if "rag" not in state:
        skipped.insert(0, "INDEXING_CONTEXT")
    transition(state["scan_id"], skipped_stages=list(dict.fromkeys([*scan["skipped_stages"], *skipped])))
    status = state.get("ai_status", get_settings().ai_status if state["scan"]["enable_ai"] else "DISABLED")
    return {"ai_status": status}


def persist(state: ScanState) -> dict:
    graph = ArchitectureGraph.model_validate(state["graph"])
    save_json(state["scan_id"], "dependency-graph.json", graph.model_dump(mode="json"))
    summary = {"file_count": len(state["paths"]), "node_count": len(graph.nodes), "relationship_count": len(graph.relationships),
               "package_count": len(graph.package_dependencies), "technologies": sorted({node.technology for node in graph.nodes}),
               "rag": state.get("rag", {"status": "SKIPPED", "indexed_chunks": 0}), "limitations": graph.limitations}
    if state.get("governance"):
        save_json(state["scan_id"], "verification-report.json", state["governance"])
    transition(state["scan_id"], summary=summary, warnings=sorted(set(state.get("warnings", []))),
               ai_status=state.get("ai_status", "DISABLED"), validation=state.get("validation", {}), governance=state.get("governance", {}))
    return {}


def generate_calm(state: ScanState) -> dict:
    document, evidence = map_graph(ArchitectureGraph.model_validate(state["graph"]))
    save_json(state["scan_id"], "architecture.json", document, "calm-mapper-1.3")
    save_json(state["scan_id"], "calm-evidence-map.json", evidence)
    return {"calm": document}


def validate_calm(state: ScanState) -> dict:
    schema = validate(state["scan_id"])
    result = {"schema": schema, "pattern": {"status": "NOT_EVALUATED"}}
    if schema["status"] == "VALID":
        result["pattern"] = validate(state["scan_id"], pattern=True) if state["scan"]["architecture_profile"] == "THREE_TIER" else {"status": "NOT_APPLICABLE"}
    save_json(state["scan_id"], "calm-validation.json", result, "official-calm-cli-1.74.2")
    return {"validation": result}


def repair_calm(state: ScanState) -> dict:
    # One safe representational correction, never a change to discovered nodes or topology.
    save_json(state["scan_id"], "architecture.original.json", state["calm"], "calm-mapper-1.3")
    save_json(state["scan_id"], "calm-validation-first.json", state["validation"], "official-calm-cli-1.74.2")
    for relationship in state["calm"].get("relationships", []):
        if "protocol" in relationship and relationship["protocol"] not in PROTOCOLS:
            relationship.pop("protocol")
    save_json(state["scan_id"], "architecture.json", state["calm"], "calm-mapper-1.3")
    result = validate_calm(state)
    if result["validation"]["schema"]["status"] != "VALID":
        result["warnings"] = [*state.get("warnings", []), "CALM remains invalid; original JSON, graph and validation diagnostics are retained"]
    return result


def governance_node(state: ScanState) -> dict:
    result = verify(state["scan_id"], ArchitectureGraph.model_validate(state["graph"]),
                    state["scan"]["architecture_profile"], state["validation"])
    save_json(state["scan_id"], "verification-report.json", result)
    warnings = list(state.get("warnings", []))
    if state["validation"]["schema"]["status"] == "NOT_EVALUATED":
        warnings.append("Official CALM validation could not run; graph policy results remain available")
    return {"governance": result, "warnings": warnings}


def review_node(state: ScanState) -> dict:
    graph = ArchitectureGraph.model_validate(state["graph"])
    report = dict(state["governance"])
    try:
        review = complete(state["scan_id"], "Give an advisory architecture review. Distinguish static uncertainty from observed policy findings. Do not override scores or formal validation.",
                          {"nodes": [node.model_dump() for node in graph.nodes[:20]],
                           "relationships": [edge.model_dump() for edge in graph.relationships[:20]],
                           "findings": report["findings"], "evidence": [item.model_dump() for item in graph.evidence[:8]]},
                          ArchitectureReview, state["deadline"])
        if not review.evidence_ids or not set(review.evidence_ids) <= {item.id for item in graph.evidence}:
            raise AIUnavailable("INVALID_RESPONSE")
        save_json(state["scan_id"], "ai-review.json", review.model_dump(), "gemini-advisory")
        report["ai_review_status"] = "SUCCESS"
        return {"review": review.model_dump(), "governance": report,
                "ai_status": "SUCCESS" if state.get("ai_status") == "SUCCESS" else "PARTIAL"}
    except AIUnavailable as error:
        report["ai_review_status"] = error.status
        return {"governance": report, "ai_status": "PARTIAL" if state.get("ai_status") == "SUCCESS" else error.status,
                "warnings": [*state.get("warnings", []), "AI review unavailable: " + error.status]}


def build_workflow():
    builder = StateGraph(ScanState)
    for name, stage, operation in [
        ("fetch", "CLONING_REPOSITORY", fetch), ("inventory", "INVENTORY", inventory_node),
        ("discover", "DETERMINISTIC_SCANNING", discover), ("build_graph", "BUILDING_DEPENDENCY_GRAPH", build_graph),
        ("index", "INDEXING_CONTEXT", index_node), ("enrich", "AI_ENRICHMENT", enrich),
        ("fallback", "DETERMINISTIC_FALLBACK", fallback), ("persist", "PERSISTING_RESULTS", persist),
        ("calm", "GENERATING_CALM", generate_calm), ("validate", "VALIDATING_CALM", validate_calm),
        ("repair", "REVALIDATING_CALM", repair_calm), ("governance", "VERIFYING_ARCHITECTURE", governance_node),
        ("review", "AI_REVIEW", review_node),
    ]:
        builder.add_node(name, guarded(stage, operation))
    def diagrams(state):
        warnings = workflow_diagrams(state["scan_id"], compiled)
        if state.get("validation", {}).get("schema", {}).get("status") == "VALID":
            warnings.extend(render_calm(state["scan_id"]))
        return {"warnings": [*state.get("warnings", []), *warnings]}
    builder.add_node("diagrams", guarded("GENERATING_DIAGRAMS", diagrams))
    builder.add_edge(START, "fetch")
    for source, destination in [("fetch", "inventory"), ("inventory", "discover"), ("discover", "build_graph")]:
        builder.add_edge(source, destination)
    builder.add_conditional_edges("build_graph", lambda state: "index" if state["scan"]["enable_ai"] and get_settings().ai_status == "CONFIGURED" else "fallback", ["index", "fallback"])
    builder.add_conditional_edges("index", lambda state: "enrich" if state.get("rag", {}).get("indexed_chunks", 0) and get_settings().llm_enrichment_enabled else "fallback", ["enrich", "fallback"])
    builder.add_edge("enrich", "calm")
    builder.add_edge("fallback", "calm")
    builder.add_edge("calm", "validate")
    builder.add_conditional_edges("validate", lambda state: "repair" if state["validation"]["schema"]["status"] == "INVALID" else "governance", ["repair", "governance"])
    builder.add_edge("repair", "governance")
    builder.add_conditional_edges("governance", lambda state: "review" if state["scan"]["enable_ai"] and get_settings().ai_status == "CONFIGURED" and get_settings().llm_architecture_review_enabled else "diagrams", ["review", "diagrams"])
    builder.add_edge("review", "diagrams")
    builder.add_edge("diagrams", "persist")
    builder.add_edge("persist", END)
    compiled = builder.compile()
    return compiled
