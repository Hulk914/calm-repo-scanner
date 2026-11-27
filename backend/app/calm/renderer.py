"""Official Docify diagram source, rendered locally by the pinned Mermaid CLI."""

from pathlib import Path
import shutil
import json
import re

from app.core.config import ROOT
from app.services.artifact_service import register_file, scan_directory, save_text
from app.workflows.diagram_generator import browser_path, run_tool


def render(scan_id: str) -> list[str]:
    directory = scan_directory(scan_id)
    warnings = []
    output = directory / "calm-docs"
    try:
        # Docify's built-in Windows exporter stalls in the pinned version. Its official widget
        # still generates the correct diagram. Use the already working local Mermaid renderer,
        # preserving that source and naming both generators in artifact provenance and the UI.
        result = run_tool("calm", ["docify", "-a", str(directory / "architecture.json"), "-o", str(output),
                          "-t", str(ROOT / "architecture/templates/architecture.hbs")])
        markdown = "\n".join(path.read_text(encoding="utf-8") for path in sorted(output.rglob("*.md")))
        diagrams = re.findall(r"```mermaid\s*\n(.*?)```", markdown, flags=re.S)
        if result.returncode or not diagrams:
            raise RuntimeError("Official diagram source was not generated")
        save_text(scan_id, "calm-architecture.mmd", diagrams[0], "official-calm-docify-widget-1.74.2")
    except Exception:
        return ["CALM Docify diagram generation unavailable; architecture JSON is retained"]
    configuration = directory / ".calm-browser.json"
    browser = {"args": ["--no-sandbox"]} if Path("/.dockerenv").exists() else {}
    executable = browser_path()
    if executable:
        browser["executablePath"] = executable
    configuration.write_text(json.dumps(browser), encoding="utf-8")
    for extension in ("svg", "png"):
        try:
            filename = f"calm-architecture.{extension}"
            result = run_tool("mermaid", ["-i", str(directory / "calm-architecture.mmd"), "-o", str(directory / filename),
                              "-p", str(configuration), "-b", "white"])
            if result.returncode or not (directory / filename).is_file():
                raise RuntimeError("Local Mermaid renderer did not produce an image")
            register_file(scan_id, filename, "calm-docify-widget+local-mermaid-cli")
        except Exception:
            warnings.append(f"CALM Docify {extension.upper()} rendering unavailable; official Mermaid source is retained")
    return warnings
