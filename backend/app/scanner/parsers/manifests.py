"""Parse supported dependency metadata without evaluating repository expressions."""

import configparser
import json
from pathlib import PurePosixPath
import re
import tomllib

from defusedxml import ElementTree


def dependencies(path: str, text: str) -> list[dict]:
    name = PurePosixPath(path).name
    packages: list[dict] = []

    def add(package: str, version: str, ecosystem: str, scope: str = "runtime"):
        packages.append({"name": package, "version": version, "ecosystem": ecosystem,
                         "scope": scope, "manifest": path})

    if name == "package.json":
        document = json.loads(text)
        for section in ("dependencies", "devDependencies", "peerDependencies"):
            for package, version in document.get(section, {}).items():
                add(package, str(version), "npm", section)
    elif name == "package-lock.json":
        document = json.loads(text)
        for location, package in list(document.get("packages", {}).items())[:1000]:
            if location:
                add(location.rsplit("node_modules/", 1)[-1], str(package.get("version", "unknown")), "npm", "lockfile")
    elif name == "pyproject.toml":
        document = tomllib.loads(text)
        declarations = list(document.get("project", {}).get("dependencies", []))
        for package, version in document.get("tool", {}).get("poetry", {}).get("dependencies", {}).items():
            if package != "python":
                add(package, str(version), "python")
        for declaration in declarations:
            match = re.match(r"([\w.-]+)(.*)", declaration)
            if match:
                add(match[1], match[2] or "unspecified", "python")
    elif name == "requirements.txt":
        for line in text.splitlines():
            match = re.match(r"^([\w.-]+)([<>=!~].*)?$", line.strip())
            if match:
                add(match[1], match[2] or "unspecified", "python")
    elif name == "setup.cfg":
        config = configparser.ConfigParser(interpolation=None)
        config.read_string(text)
        for line in config.get("options", "install_requires", fallback="").splitlines():
            match = re.match(r"([\w.-]+)(.*)", line.strip())
            if match:
                add(match[1], match[2] or "unspecified", "python")
    elif name == "pom.xml":
        root = ElementTree.fromstring(text)
        for dependency in root.findall(".//{*}dependencies/{*}dependency"):
            group = dependency.findtext("{*}groupId", "")
            artifact = dependency.findtext("{*}artifactId", "")
            add(f"{group}:{artifact}", dependency.findtext("{*}version", "unspecified"), "maven",
                dependency.findtext("{*}scope", "runtime"))
    elif name in {"build.gradle", "build.gradle.kts"}:
        for scope, package, version in re.findall(r'''\b(implementation|api|compileOnly|runtimeOnly|testImplementation)\s*\(?\s*["']([^"':]+:[^"':]+):([^"']+)["']''', text):
            add(package, version, "gradle", scope)
    return packages
