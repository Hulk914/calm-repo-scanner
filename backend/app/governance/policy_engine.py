"""A scoped PASS means a supported check passed, not proof that an application is secure."""

import ipaddress
from pathlib import Path

import yaml
from sqlalchemy import delete

from app.core.config import get_settings
from app.db.models import Finding
from app.db.session import session
from app.dependency_graph.models import ArchitectureGraph


def verify(scan_id: str, graph: ArchitectureGraph, profile: str, validation: dict) -> dict:
    configuration = yaml.safe_load((get_settings().calm_policies_dir / "default-rules.yaml").read_text(encoding="utf-8"))
    policy = configuration["profiles"][profile]
    nodes = {node.id: node for node in graph.nodes}
    findings = []

    def finding(rule_id: str, status: str, description: str, recommendation: str, evidence_ids=()):
        details = configuration["rules"][rule_id]
        findings.append({"id": scan_id + "-" + rule_id, "rule_id": rule_id, "name": details["name"],
            "severity": details["severity"], "status": status, "description": description,
            "recommendation": recommendation, "evidence_ids": sorted(set(evidence_ids)), "policy_version": configuration["version"]})

    direct = [edge for edge in graph.relationships if edge.relationship_type == "DATA_ACCESS" and nodes[edge.source].type == "frontend"]
    finding("ARCH-001", "NOT_APPLICABLE" if not policy["forbid_frontend_database_access"] else "FAIL" if direct else "PASS",
            "Direct frontend data-layer access is prohibited by this profile" if direct else "No prohibited direct frontend database edge was discovered",
            "Route prohibited data-layer access through an application service", [key for edge in direct for key in edge.evidence_ids])
    cycles = graph.cycles(set(configuration["cycle_relationship_categories"]))
    cycle_nodes = {node for cycle in cycles for node in cycle}
    finding("ARCH-002", "FAIL" if cycles else "PASS", f"Detected {len(cycles)} cyclic component groups in the configured dependency categories",
            "Break cyclic service or workspace dependencies with a clear ownership boundary",
            [key for edge in graph.relationships if edge.source in cycle_nodes and edge.destination in cycle_nodes for key in edge.evidence_ids])
    insecure = []
    for edge in graph.relationships:
        destination = nodes[edge.destination]
        if edge.protocol != "HTTP" or destination.module_path != "external":
            continue
        try:
            local = ipaddress.ip_address(destination.name).is_private
        except ValueError:
            local = destination.name in {"localhost", "host.docker.internal"} or destination.name.endswith(".localhost")
        if not local:
            insecure.append(edge)
    finding("ARCH-003", "FAIL" if insecure else "PASS", f"Detected {len(insecure)} explicitly configured external HTTP relationships",
            "Use HTTPS for external services; local development endpoints are excluded", [key for edge in insecure for key in edge.evidence_ids])
    finding("ARCH-004", "FAIL" if graph.credential_evidence_ids else "PASS",
            "Likely credential patterns were detected and redacted" if graph.credential_evidence_ids else "No supported credential patterns were detected in the scanned text",
            "Use environment-supplied credentials and rotate any real exposed credentials; this pattern check is not a complete secret audit",
            graph.credential_evidence_ids)
    types = {node.type for node in graph.nodes}
    frontend_service = any(nodes[edge.source].type == "frontend" and nodes[edge.destination].type == "service" and edge.relationship_type == "RUNTIME_COMMUNICATION" for edge in graph.relationships)
    service_database = any(nodes[edge.source].type == "service" and nodes[edge.destination].type == "database" and edge.relationship_type == "DATA_ACCESS" for edge in graph.relationships)
    layered = {"frontend", "service", "database"} <= types and frontend_service and service_database
    finding("ARCH-005", "NOT_APPLICABLE" if not policy["require_three_tier"] else "PASS" if layered else "UNKNOWN",
            "Three-tier nodes and required connections are supported by evidence" if layered else "Available static evidence does not establish every required three-tier layer and connection",
            "Declare the frontend-to-service and service-to-database endpoints explicitly")
    unresolved = [node for node in graph.nodes if node.evidence_status != "CONFIRMED" or
                  (node.type == "frontend" and not any(edge.source == node.id and edge.relationship_type == "RUNTIME_COMMUNICATION" for edge in graph.relationships))]
    finding("ARCH-006", "UNKNOWN" if unresolved or not graph.nodes else "PASS",
            f"{len(unresolved)} components have unresolved architectural evidence" if graph.nodes else "No supported application components were discovered",
            "Review unsupported technologies and ambiguous endpoints before drawing architecture conclusions",
            [key for node in unresolved for key in node.evidence_ids])
    weights = configuration["severity_weights"]
    weight = lambda status: sum(weights[item["severity"]] for item in findings if item["status"] in status)
    passed, evaluated, applicable = weight({"PASS"}), weight({"PASS", "FAIL"}), weight({"PASS", "FAIL", "UNKNOWN"})
    result = {"profile": profile, "policy_version": configuration["version"], "findings": findings,
              "compliance_score": round(100 * passed / evaluated, 1) if evaluated else None,
              "verification_coverage": round(100 * evaluated / applicable, 1) if applicable else None,
              "score_explanation": {"passed_weight": passed, "evaluated_weight": evaluated, "applicable_weight": applicable,
                                    "weights": weights, "unknown_is_not_passed": True},
              "calm_schema_status": validation.get("schema", {}).get("status", "NOT_EVALUATED"),
              "pattern_status": validation.get("pattern", {}).get("status", "NOT_EVALUATED"),
              "policy_status": "FAIL" if any(item["status"] == "FAIL" for item in findings) else "UNKNOWN" if any(item["status"] == "UNKNOWN" for item in findings) else "PASS",
              "limitations": graph.limitations, "ai_review_status": "SKIPPED"}
    with session() as db, db.begin():
        db.execute(delete(Finding).where(Finding.scan_id == scan_id))
        db.add_all(Finding(id=item["id"], scan_id=scan_id, rule_id=item["rule_id"], payload=item) for item in findings)
    return result
