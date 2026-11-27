"""Workflow state contains bounded evidence and file names, not full repository contents."""

from typing import TypedDict


class ScanState(TypedDict, total=False):
    scan_id: str
    scan: dict
    repository_directory: str
    commit: str
    paths: list[str]
    graph: dict
    warnings: list[str]
    ai_status: str
    rag: dict
    deadline: float
    calm: dict
    validation: dict
    governance: dict
    review: dict
