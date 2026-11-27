"""Local Node CLIs only; all arguments are application-controlled and shell=False."""

import os
from pathlib import Path
import shutil
import subprocess
import json

from app.core.config import get_settings
from app.services.artifact_service import register_file, save_text, scan_directory


def browser_path() -> str | None:
    configured = get_settings().chromium_executable_path
    if configured:
        return configured
    candidates = [shutil.which("chromium"), shutil.which("chromium-browser"),
                  "C:/Program Files/Google/Chrome/Application/chrome.exe",
                  "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"]
    return next((str(path) for path in candidates if path and Path(path).is_file()), None)


def run_tool(kind: str, arguments: list[str], timeout: float | None = None) -> subprocess.CompletedProcess:
    settings = get_settings()
    binary = settings.calm_cli_bin if kind == "calm" else settings.mermaid_cli_bin
    if binary.parent.name == ".bin":
        binary = binary.parent.parent / ("@finos/calm-cli/dist/index.js" if kind == "calm" else "@mermaid-js/mermaid-cli/src/cli.js")
    if binary.suffix in {".js", ".mjs"}:
        executable = shutil.which("node")
        if executable is None:
            raise RuntimeError("Node runtime is unavailable")
        command = [executable, str(binary), *arguments]
    else:
        command = [str(binary), *arguments]
    if not binary.is_file():
        raise RuntimeError("Architecture CLI is unavailable")
    allowed = {"PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "LANG", "HOME", "USERPROFILE", "LOCALAPPDATA", "XDG_CACHE_HOME"}
    environment = {key: value for key, value in os.environ.items() if key.upper() in allowed}
    if settings.chromium_executable_path:
        environment["PUPPETEER_EXECUTABLE_PATH"] = settings.chromium_executable_path
    return subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=timeout or settings.diagram_timeout_seconds, env=environment, shell=False)


def workflow_diagrams(scan_id: str, compiled) -> list[str]:
    settings = get_settings()
    directory = scan_directory(scan_id)
    save_text(scan_id, "langgraph-workflow.mmd", compiled.get_graph().draw_mermaid(), "langgraph-compiled")
    configuration = directory / ".mermaid-browser.json"
    browser = {"args": ["--no-sandbox"]} if Path("/.dockerenv").exists() else {}
    executable = browser_path()
    if executable:
        browser["executablePath"] = executable
    configuration.write_text(json.dumps(browser), encoding="utf-8")
    warnings = []
    for extension in ("svg", "png"):
        filename = f"langgraph-workflow.{extension}"
        try:
            result = run_tool("mermaid", ["-i", str(directory / "langgraph-workflow.mmd"),
                "-o", str(directory / filename), "-p", str(configuration), "-b", "white"])
            if result.returncode or not (directory / filename).is_file():
                raise RuntimeError("Renderer did not produce an image")
            register_file(scan_id, filename, "langgraph-compiled-mermaid-cli")
        except Exception:
            warnings.append(f"Workflow {extension.upper()} rendering unavailable; Mermaid source is retained")
    return warnings
