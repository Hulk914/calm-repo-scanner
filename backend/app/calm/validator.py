"""Capture official CLI results; neither AI nor Python policy checks can declare schema validity."""

import json

from app.core.config import get_settings
from app.services.artifact_service import scan_directory
from app.workflows.diagram_generator import run_tool


def validate(scan_id: str, pattern: bool = False) -> dict:
    settings = get_settings()
    directory = scan_directory(scan_id)
    output = directory / (".pattern-cli-output.json" if pattern else ".schema-cli-output.json")
    arguments = ["validate", "-a", str(directory / "architecture.json"), "-s", str(settings.calm_schema_dir),
                 "-f", "json", "-o", str(output)]
    if pattern:
        arguments.extend(["-p", str(settings.calm_patterns_dir / "three-tier.pattern.json")])
    try:
        process = run_tool("calm", arguments)
        try:
            diagnostics = json.loads(output.read_text(encoding="utf-8")) if output.is_file() else json.loads(process.stdout)
        except (ValueError, OSError):
            diagnostics = {"message": "CLI output was not structured JSON", "exit_code": process.returncode}
        return {"status": "VALID" if process.returncode == 0 else "INVALID", "schema_version": settings.calm_schema_version,
                "cli_version": "1.74.2", "exit_code": process.returncode, "diagnostics": diagnostics,
                "validation_type": "PATTERN" if pattern else "SCHEMA"}
    except Exception as error:
        return {"status": "NOT_EVALUATED", "schema_version": settings.calm_schema_version,
                "cli_version": "1.74.2", "error": type(error).__name__, "validation_type": "PATTERN" if pattern else "SCHEMA"}
