"""Inputs are data only; user flags cannot override global feature disablement."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.core.security import normalize_repository, validate_ref


class ScanRequest(BaseModel):
    repository: str = Field(min_length=3, max_length=300)
    ref: str | None = Field(default=None, max_length=200)
    architecture_profile: Literal["GENERAL", "THREE_TIER"] = "GENERAL"
    enable_ai: bool = True

    @field_validator("repository")
    @classmethod
    def repository_identity(cls, value):
        return normalize_repository(value)[0]

    @field_validator("ref")
    @classmethod
    def reference(cls, value):
        return validate_ref(value)


class SampleScanRequest(BaseModel):
    architecture_profile: Literal["GENERAL", "THREE_TIER"] = "THREE_TIER"
    enable_ai: bool = False


class ScanAccepted(BaseModel):
    scan_id: str
    repository: str
    status: str
    status_url: str


class QuestionRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
