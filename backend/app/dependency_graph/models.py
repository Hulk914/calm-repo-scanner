"""Repository facts stay independent of CALM representation and vector retrieval."""

import hashlib
from itertools import islice
from typing import Literal

import networkx as nx
from pydantic import BaseModel, Field

EvidenceStatus = Literal["CONFIRMED", "INFERRED", "UNKNOWN"]


def stable_id(category: str, identity: str) -> str:
    return category + "-" + hashlib.sha256(identity.encode()).hexdigest()[:16]


class Evidence(BaseModel):
    id: str
    repository: str
    commit_sha: str
    file_path: str
    start_line: int
    end_line: int
    category: str
    snippet: str
    source_url: str | None = None


class Node(BaseModel):
    id: str
    name: str
    type: str
    technology: str
    module_path: str
    evidence_status: EvidenceStatus = "CONFIRMED"
    evidence_ids: list[str] = Field(default_factory=list)


class Relationship(BaseModel):
    id: str
    source: str
    destination: str
    relationship_type: str
    protocol: str = "unknown"
    evidence_status: EvidenceStatus = "CONFIRMED"
    evidence_ids: list[str] = Field(default_factory=list)


class ArchitectureGraph(BaseModel):
    nodes: list[Node] = Field(default_factory=list)
    relationships: list[Relationship] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)
    package_dependencies: list[dict] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    credential_evidence_ids: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=lambda: [
        "Static declarations do not prove runtime behavior; dynamic endpoints may remain unknown.",
        "Non-Python source and Gradle readers use bounded pattern matching rather than compiler-grade resolution.",
    ])

    def network(self, categories: set[str] | None = None) -> nx.MultiDiGraph:
        graph = nx.MultiDiGraph()
        for node in self.nodes:
            graph.add_node(node.id, **node.model_dump(exclude={"id"}))
        for edge in self.relationships:
            if categories is None or edge.relationship_type in categories:
                graph.add_edge(edge.source, edge.destination, key=edge.id, **edge.model_dump(exclude={"source", "destination"}))
        return graph

    def cycles(self, categories: set[str] | None = None) -> list[list[str]]:
        """One representative cycle per cyclic component group, bounded to thirty groups."""
        graph = self.network(categories if categories is not None else {"RUNTIME_COMMUNICATION", "INTERNAL_SOURCE"})
        result = []
        for component in nx.strongly_connected_components(graph):
            if len(component) > 1:
                cycle = nx.find_cycle(graph.subgraph(component))
                result.append([edge[0] for edge in cycle])
                if len(result) == 30:
                    break
        return result

    def dependencies(self, node_id: str, transitive: bool = False) -> list[str]:
        graph = self.network()
        return sorted(nx.descendants(graph, node_id) if transitive else graph.successors(node_id))
