"""Isolated shallow Git retrieval with deadlines, resource monitoring, and no code execution."""

import hashlib
import os
from pathlib import Path
import shutil
import signal
import subprocess
import time

from app.core.config import ROOT, get_settings
from app.core.security import normalize_repository, validate_ref

SAMPLES = {"compliant-app": ROOT / "samples/compliant-app", "violating-app": ROOT / "samples/violating-app"}


def retrieve(scan: dict, root: Path) -> str:
    settings = get_settings()
    if root.exists():
        raise ValueError("Repository workspace already exists; submit a new scan for a clean retry")
    if scan["source_kind"] == "SAMPLE":
        source = SAMPLES.get(scan["repository"])
        if not settings.local_samples_enabled or source is None or not source.is_dir():
            raise ValueError("Unknown or disabled demonstration sample")
        if any(path.is_symlink() for path in source.rglob("*")):
            raise ValueError("Sample contains unsupported symbolic links")
        shutil.copytree(source, root, ignore=shutil.ignore_patterns("node_modules", ".git", ".venv"))
        digest = hashlib.sha256()
        for path in sorted(root.rglob("*")):
            if path.is_file():
                digest.update(path.relative_to(root).as_posix().encode())
                digest.update(path.read_bytes())
        return digest.hexdigest()
    _, url = normalize_repository(scan["repository"])
    ref = validate_ref(scan.get("requested_ref")) or "HEAD"
    root.mkdir(parents=True)
    hooks = root.parent / f"{scan['id']}-empty-hooks"
    hooks.mkdir(exist_ok=True)
    environment = {key: value for key, value in os.environ.items()
                   if key.upper() in {"PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "LANG"}}
    environment.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                       GIT_TERMINAL_PROMPT="0", GIT_LFS_SKIP_SMUDGE="1")
    options = ["git", "-c", "protocol.allow=never", "-c", "protocol.https.allow=always",
               "-c", "credential.helper=", "-c", f"core.hooksPath={hooks}", "-c", "core.symlinks=false"]
    deadline = time.monotonic() + settings.git_fetch_timeout_seconds

    def command(arguments: list[str], capture: bool = False) -> str:
        process = subprocess.Popen(options + arguments, cwd=root, env=environment,
                                   stdout=subprocess.PIPE if capture else subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, start_new_session=os.name != "nt")
        try:
            while process.poll() is None:
                if time.monotonic() >= deadline:
                    raise TimeoutError("Repository retrieval exceeded its time limit")
                size = sum(path.stat().st_size for path in root.rglob("*") if path.is_file() and not path.is_symlink())
                if size > settings.max_repo_size_mb * 1024 * 1024:
                    raise ValueError("Repository retrieval exceeded its size limit")
                time.sleep(0.2)
            if process.returncode:
                raise ValueError("Git retrieval failed; check that the repository and reference are public and accessible")
            return process.stdout.read().decode().strip() if capture and process.stdout else ""
        except BaseException:
            if process.poll() is None:
                if os.name != "nt":
                    os.killpg(process.pid, signal.SIGKILL)
                else:
                    process.kill()
            process.wait()
            raise

    command(["init", "--quiet"])
    command(["remote", "add", "origin", url])
    command(["fetch", "--quiet", "--depth=1", "--no-tags", "--no-recurse-submodules", "origin", ref])
    command(["checkout", "--quiet", "--detach", "FETCH_HEAD"])
    return command(["rev-parse", "HEAD"], capture=True)
