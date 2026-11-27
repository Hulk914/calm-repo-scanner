"""Map supported deployable components; keep package/source details in the internal graph."""

import re

from app.core.config import get_settings
from app.dependency_graph.models import ArchitectureGraph

PROTOCOLS = {"HTTP", "HTTPS", "FTP", "SFTP", "JDBC", "WebSocket", "SocketIO", "LDAP", "AMQP", "TLS", "mTLS", "TCP"}


def label(value: str) -> str:
    return re.sub(r"[^\w .:/-]", "", value)[:160]


def map_graph(graph: ArchitectureGraph) -> tuple[dict, dict]:
    document = {"$schema": f"https://calm.finos.org/release/{get_settings().calm_schema_version}/meta/calm.json",
                "nodes": [], "relationships": []}
    evidence_map = {"nodes": {}, "relationships": {}}
    included = set()
    for node in graph.nodes:
        if node.type == "library":
            continue
        kind = {"frontend": "webclient", "service": "service", "data_gateway": "service", "database": "database"}.get(node.type, "system")
        document["nodes"].append({"unique-id": node.id, "node-type": kind, "name": label(node.name),
            "description": label(f"{node.technology}; module {node.module_path}; static evidence {node.evidence_status}")})
        included.add(node.id)
        evidence_map["nodes"][node.id] = {"evidence_ids": node.evidence_ids, "evidence_status": node.evidence_status}
    for edge in graph.relationships:
        if edge.source not in included or edge.destination not in included or edge.relationship_type not in {"RUNTIME_COMMUNICATION", "DATA_ACCESS"}:
            continue
        relationship = {"unique-id": edge.id, "description": label(f"{edge.relationship_type}; {edge.evidence_status}; declared {edge.protocol}"),
            "relationship-type": {"connects": {"source": {"node": edge.source}, "destination": {"node": edge.destination}}}}
        protocol = edge.protocol
        if protocol.upper() in {"POSTGRES", "POSTGRESQL", "MYSQL", "MONGODB", "REDIS", "VALKEY"}:
            protocol = "TCP"
        if protocol in PROTOCOLS:
            relationship["protocol"] = protocol
        document["relationships"].append(relationship)
        evidence_map["relationships"][edge.id] = {"evidence_ids": edge.evidence_ids, "evidence_status": edge.evidence_status}
    return document, evidence_map
