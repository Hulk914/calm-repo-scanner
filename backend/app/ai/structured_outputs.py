"""Typed output boundaries; evidence references are validated independently afterwards."""

from pydantic import BaseModel, ConfigDict, Field


class GroundedOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProposedRelationship(GroundedOutput):
    source: str
    destination: str
    relationship_type: str
    protocol: str
    evidence_ids: list[str] = Field(max_length=10)
    explanation: str = Field(max_length=1000)


class Enrichment(GroundedOutput):
    relationships: list[ProposedRelationship] = Field(default_factory=list, max_length=20)
    limitations: list[str] = Field(default_factory=list, max_length=10)


class ArchitectureReview(GroundedOutput):
    strengths: list[str] = Field(max_length=10)
    weaknesses: list[str] = Field(max_length=10)
    recommendations: list[str] = Field(max_length=10)
    security: list[str] = Field(max_length=10)
    maintainability: list[str] = Field(max_length=10)
    scalability: list[str] = Field(max_length=10)
    evidence_ids: list[str] = Field(max_length=30)
    limitations: list[str] = Field(max_length=10)


class ArchitectureAnswer(GroundedOutput):
    answer: str = Field(max_length=6000)
    evidence_ids: list[str] = Field(max_length=30)
    limitations: list[str] = Field(max_length=10)
