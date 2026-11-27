"""Best-effort static discovery. Declared configuration proves a declaration, not runtime traffic."""

import ast
import json
from pathlib import Path, PurePosixPath
import re
from urllib.parse import quote, urlsplit

import yaml

from app.dependency_graph.models import ArchitectureGraph, Evidence, Node, Relationship, stable_id
from app.scanner.file_inventory import read_text
from app.scanner.parsers.manifests import dependencies
from app.scanner.secret_redactor import redact

MANIFESTS = {"package.json", "pyproject.toml", "requirements.txt", "setup.cfg", "pom.xml", "build.gradle", "build.gradle.kts"}
FRAMEWORKS = {"@angular/core": ("frontend", "Angular"), "react": ("frontend", "React"), "vue": ("frontend", "Vue"),
              "fastapi": ("service", "FastAPI"), "flask": ("service", "Flask"), "django": ("service", "Django"),
              "express": ("service", "Express"), "@nestjs/core": ("service", "NestJS")}
DATABASES = {"postgres": "PostgreSQL", "mysql": "MySQL", "mariadb": "MariaDB", "mongo": "MongoDB", "redis": "Redis", "valkey": "Valkey", "chroma": "ChromaDB"}
URL = re.compile(r'''\b((?:https?|postgres(?:ql)?|mysql|mongodb|redis)://[^\s"'<>`),;]+)''', re.I)


class Discovery:
    def __init__(self, root: Path, paths: list[str], repository: str, commit: str, source_kind: str):
        self.root, self.paths, self.repository, self.commit, self.source_kind = root, paths, repository, commit, source_kind
        self.graph = ArchitectureGraph()
        self.nodes: dict[str, Node] = {}
        self.edges: dict[str, Relationship] = {}
        self.evidence: dict[str, Evidence] = {}
        self.aliases: dict[str, str] = {}
        self.package_nodes: dict[str, str] = {}

    def cite(self, path: str, text: str, category: str, match: str = "") -> str:
        lines = text.splitlines()
        index = next((i for i, line in enumerate(lines) if match and match in line), 0)
        start, end = max(0, index - 1), min(len(lines), index + 3)
        key = stable_id("evidence", f"{path}:{start}:{end}:{category}")
        snippet, _ = redact("\n".join(lines[start:end]), unquoted=path.endswith((".yml", ".yaml", ".properties")))
        url = None
        if self.source_kind == "GITHUB":
            url = f"https://github.com/{self.repository}/blob/{self.commit}/{quote(path, safe='/')}#L{start+1}-L{end}"
        self.evidence[key] = Evidence(id=key, repository=self.repository, commit_sha=self.commit, file_path=path,
                                      start_line=start + 1, end_line=max(start + 1, end), category=category,
                                      snippet=snippet[:1500], source_url=url)
        return key

    def node(self, name: str, kind: str, technology: str, module: str, evidence: str) -> str:
        key = stable_id("node", f"{module}:{kind}:{name}")
        if key not in self.nodes:
            self.nodes[key] = Node(id=key, name=name, type=kind, technology=technology,
                                   module_path=module, evidence_ids=[evidence])
        elif evidence not in self.nodes[key].evidence_ids:
            self.nodes[key].evidence_ids.append(evidence)
        return key

    def owner(self, path: str) -> Node | None:
        candidates = [node for node in self.nodes.values() if node.type in {"service", "frontend", "library"}
                      and (node.module_path == "." or path == node.module_path or path.startswith(node.module_path + "/"))]
        return max(candidates, key=lambda node: len(node.module_path)) if candidates else None

    def edge(self, source: str, destination: str, kind: str, protocol: str, evidence: str):
        if source == destination:
            return
        key = stable_id("edge", f"{source}:{destination}:{kind}:{protocol}")
        if key not in self.edges:
            self.edges[key] = Relationship(id=key, source=source, destination=destination,
                                          relationship_type=kind, protocol=protocol, evidence_ids=[])
        if evidence not in self.edges[key].evidence_ids:
            self.edges[key].evidence_ids.append(evidence)

    def run(self) -> ArchitectureGraph:
        for path in self.paths:
            name = PurePosixPath(path).name
            if name not in MANIFESTS and name != "package-lock.json":
                continue
            try:
                text = read_text(self.root, path)
                packages = dependencies(path, text)
                for package in packages:
                    package["module_path"] = str(PurePosixPath(path).parent)
                self.graph.package_dependencies.extend(packages)
                module = str(PurePosixPath(path).parent)
                if name == "package-lock.json":
                    continue
                framework = next((FRAMEWORKS[item["name"].lower()] for item in packages if item["name"].lower() in FRAMEWORKS), None)
                if framework is None and any("spring-boot" in item["name"] for item in packages):
                    framework = ("service", "Spring Boot")
                if framework:
                    evidence = self.cite(path, text, "framework_manifest", framework[1].lower())
                    label = PurePosixPath(module).name if module != "." else self.repository.split("/")[-1]
                    existing = self.owner(module + "/")
                    if not existing or existing.module_path != module:
                        key = self.node(label, *framework, module, evidence)
                        if name == "package.json":
                            declared_name = json.loads(text).get("name")
                            if declared_name:
                                self.package_nodes[declared_name] = key
                elif name == "package.json":
                    package_name = json.loads(text).get("name")
                    prefix = "" if module == "." else module + "/"
                    if package_name and any(item.startswith(prefix + "src/") and item.endswith(".ts") for item in self.paths):
                        key = self.node(package_name, "library", "TypeScript library", module,
                                        self.cite(path, text, "workspace_library", package_name))
                        self.package_nodes[package_name] = key
            except Exception:
                self.graph.warnings.append(f"Unsupported or malformed manifest: {path}")

        for path in self.paths:
            if PurePosixPath(path).name not in {"angular.json", "project.json", "nx.json"}:
                continue
            try:
                text = read_text(self.root, path)
                document = json.loads(text)
                projects = document.get("projects", {}) if PurePosixPath(path).name == "angular.json" else {document.get("name", PurePosixPath(path).parent.name): document}
                for name, project in projects.items():
                    if not isinstance(project, dict):
                        continue
                    module = str(project.get("root", PurePosixPath(path).parent)) or "."
                    if self.owner(module + "/") and self.owner(module + "/").module_path == module:
                        continue
                    if PurePosixPath(path).name == "nx.json":
                        self.cite(path, text, "workspace_configuration")
                        continue
                    if PurePosixPath(path).name == "project.json" and "angular" not in json.dumps(project).lower():
                        self.cite(path, text, "workspace_configuration")
                        continue
                    kind = "library" if project.get("projectType") == "library" else "frontend"
                    self.node(name, kind, "Angular", module, self.cite(path, text, "angular_project", name))
            except Exception:
                self.graph.warnings.append(f"Workspace parsing has partial coverage: {path}")

        for package in self.graph.package_dependencies:
            owner = self.owner(package.get("manifest", ""))
            destination = self.package_nodes.get(package["name"])
            if owner and destination and owner.id != destination:
                text = read_text(self.root, package["manifest"])
                self.edge(owner.id, destination, "INTERNAL_SOURCE", "unknown",
                          self.cite(package["manifest"], text, "workspace_dependency", package["name"]))

        # Container aliases connect exact configured endpoints to known architecture components.
        for path in self.paths:
            if PurePosixPath(path).name not in {"docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml"}:
                continue
            try:
                text = read_text(self.root, path)
                document = yaml.safe_load(text) or {}
                services = document.get("services", {})
                for name, config in services.items():
                    if not isinstance(config, dict):
                        continue
                    evidence = self.cite(path, text, "container_service", name + ":")
                    image = str(config.get("image", "")).lower()
                    technology = next((value for key, value in DATABASES.items() if key in image.split(":")[0]), None)
                    if "postgrest" in image:
                        key = self.node(name, "data_gateway", "PostgREST data API", str(PurePosixPath(path).parent), evidence)
                    elif technology:
                        key = self.node(name, "database", technology, str(PurePosixPath(path).parent), evidence)
                    else:
                        if "build" in config:
                            build = config["build"]
                            context = build.get("context", ".") if isinstance(build, dict) else str(build)
                            module_path = (self.root / PurePosixPath(path).parent / context).resolve()
                            if not module_path.is_relative_to(self.root.resolve()):
                                continue
                            module = module_path.relative_to(self.root).as_posix()
                            owner = self.owner(module + "/")
                            if (not owner or owner.module_path != module) and isinstance(build, dict):
                                dockerfile = (module_path / str(build.get("dockerfile", "Dockerfile"))).resolve()
                                if dockerfile.is_relative_to(self.root.resolve()):
                                    docker_module = dockerfile.parent.relative_to(self.root).as_posix()
                                    candidate = self.owner(docker_module + "/")
                                    if candidate and candidate.module_path == docker_module:
                                        owner, module = candidate, docker_module
                            if owner and owner.module_path == module:
                                key = owner.id
                            else:
                                boundary = module if module != "." else f"{path}#services/{name}"
                                key = self.node(name, "service", image or "Container", boundary, evidence)
                        else:
                            # An image-only service does not own the source tree beside Compose.
                            key = self.node(name, "service", image or "Container", f"{path}#services/{name}", evidence)
                        if evidence not in self.nodes[key].evidence_ids:
                            self.nodes[key].evidence_ids.append(evidence)
                    self.aliases[name.lower()] = key
                    for alias in (config.get("hostname"), config.get("container_name")):
                        if isinstance(alias, str) and "$" not in alias:
                            self.aliases[alias.lower()] = key
                for name, config in services.items():
                    if not isinstance(config, dict) or name.lower() not in self.aliases:
                        continue
                    depends = config.get("depends_on", [])
                    for target in depends:
                        if target.lower() in self.aliases:
                            self.edge(self.aliases[name.lower()], self.aliases[target.lower()], "DEPLOYMENT", "unknown",
                                      self.cite(path, text, "deployment_dependency", target))
                    self.urls(path, yaml.safe_dump(config), self.nodes[self.aliases[name.lower()]], evidence_text=text)
            except Exception:
                self.graph.warnings.append(f"Compose parsing has partial coverage: {path}")

        for path in self.paths:
            try:
                text = read_text(self.root, path)
                unquoted = path.endswith((".yml", ".yaml", ".properties"))
                sanitized, has_secret = redact(text, unquoted=unquoted)
                if has_secret:
                    lines = text.splitlines()
                    for line in lines:
                        if redact(line, unquoted=unquoted)[1]:
                            self.graph.credential_evidence_ids.append(self.cite(path, text, "credential_detection", line))
                name = PurePosixPath(path).name
                owner = self.owner(path)
                if path.endswith(".py"):
                    try:
                        tree = ast.parse(text)
                        for element in ast.walk(tree):
                            if isinstance(element, ast.ImportFrom) and element.module and owner:
                                module = (PurePosixPath(owner.module_path) / element.module.replace(".", "/")).as_posix()
                                target = self.owner(module + "/")
                                if target and target.id != owner.id:
                                    self.edge(owner.id, target.id, "INTERNAL_SOURCE", "unknown",
                                              self.cite(path, text, "python_import", text.splitlines()[element.lineno - 1]))
                            if isinstance(element, (ast.FunctionDef, ast.AsyncFunctionDef)):
                                for decorator in element.decorator_list:
                                    if isinstance(decorator, ast.Call) and isinstance(decorator.func, ast.Attribute) and decorator.func.attr in {"get", "post", "put", "delete", "patch"}:
                                        if owner:
                                            evidence = self.cite(path, text, "api_route", text.splitlines()[decorator.lineno - 1])
                                            if evidence not in owner.evidence_ids:
                                                owner.evidence_ids.append(evidence)
                    except SyntaxError:
                        self.graph.warnings.append(f"Python AST could not parse {path}")
                if owner and (path.endswith((".py", ".ts", ".js", ".java", ".properties", ".yml", ".yaml", ".json", ".conf")) or name == "Dockerfile"):
                    if name not in {"package.json", "package-lock.json", "angular.json", "tsconfig.json"} and "compose" not in name:
                        self.urls(path, text, owner, evidence_text=text)
                    if path.endswith((".ts", ".js")):
                        for imported in re.finditer(r'''\bfrom\s*["']([^"']+)["']''', sanitized):
                            target = self.package_nodes.get(imported[1])
                            if imported[1].startswith("."):
                                resolved = (self.root / PurePosixPath(path).parent / imported[1]).resolve()
                                if resolved.is_relative_to(self.root.resolve()):
                                    target_owner = self.owner(resolved.relative_to(self.root).as_posix())
                                    target = target_owner.id if target_owner else None
                            if target:
                                self.edge(owner.id, target, "INTERNAL_SOURCE", "unknown",
                                          self.cite(path, text, "typescript_import", imported[1]))
                        for http_call in re.finditer(r"\bhttp\.(?:get|post|put|patch|delete)\s*[(<]", sanitized):
                            evidence = self.cite(path, text, "http_client_usage", http_call[0])
                            if evidence not in owner.evidence_ids:
                                owner.evidence_ids.append(evidence)
                if name == "Dockerfile" and owner:
                    evidence = self.cite(path, text, "container_definition", "FROM")
                    if evidence not in owner.evidence_ids:
                        owner.evidence_ids.append(evidence)
                if "openapi" in name.lower() or path.startswith(".github/workflows/"):
                    self.cite(path, text, "api_specification" if "openapi" in name.lower() else "ci_configuration")
            except Exception:
                self.graph.warnings.append(f"Source analysis omitted a file: {path}")

        self.graph.nodes = sorted(self.nodes.values(), key=lambda item: item.id)
        self.graph.relationships = sorted(self.edges.values(), key=lambda item: item.id)
        self.graph.evidence = sorted(self.evidence.values(), key=lambda item: item.id)
        self.graph.credential_evidence_ids = sorted(set(self.graph.credential_evidence_ids))
        self.graph.warnings = sorted(set(self.graph.warnings))
        return self.graph

    def urls(self, path: str, text: str, owner: Node, evidence_text: str):
        # Documentation links and source comments are not communication evidence.
        if path.startswith(".github/") or "openapi" in PurePosixPath(path).name.lower() or PurePosixPath(path).name == "Dockerfile":
            return
        key_pattern = re.compile(r"(?:url|uri|endpoint|dsn|host|server|connection|target|proxy_pass)", re.I)
        if path.endswith(".py"):
            fragments = []
            try:
                for element in ast.walk(ast.parse(text)):
                    if isinstance(element, (ast.Assign, ast.AnnAssign)):
                        targets = element.targets if isinstance(element, ast.Assign) else [element.target]
                        if any(key_pattern.search(ast.unparse(target)) for target in targets):
                            fragments.append(ast.get_source_segment(text, element) or "")
                    elif isinstance(element, ast.Call):
                        name = ast.unparse(element.func).rsplit(".", 1)[-1]
                        if name in {"get", "post", "put", "patch", "delete", "request", "connect", "create_engine", "create_async_engine", "HttpUrl", "AnyHttpUrl"}:
                            fragments.append(ast.get_source_segment(text, element) or "")
                text = "\n".join(fragments)
            except SyntaxError:
                return
        else:
            text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
            text = "\n".join(line for line in text.splitlines()
                             if not line.lstrip().startswith(("#", "//", "*"))
                             and (key_pattern.search(line.split("http", 1)[0])
                                  or re.search(r"\.(?:get|post|put|patch|delete|request|getForObject)\s*[(<]", line)))
        # A concrete database-host configuration can resolve a Compose data-access edge.
        for key, host in re.findall(r'''\b([A-Za-z_]*(?:DATABASE_HOST|POSTGRES_SERVER|MYSQL_HOST|MONGO_HOST)[A-Za-z_]*)\s*[:=]\s*["']?([A-Za-z0-9_-]+)''', text, re.I):
            destination = self.aliases.get(host.lower())
            if destination and self.nodes[destination].type == "database":
                evidence = self.cite(path, evidence_text, "database_host_configuration", key)
                self.edge(owner.id, destination, "DATA_ACCESS", self.nodes[destination].technology.upper(), evidence)
        text, _ = redact(text)
        for match in URL.finditer(text):
            raw = match[1].rstrip(".}")
            try:
                endpoint = urlsplit(raw)
                host = endpoint.hostname
            except ValueError:
                continue
            if not host:
                continue
            if any(character in host for character in "${}%"):
                self.graph.warnings.append(f"Unresolved endpoint configuration in {path}")
                continue
            protocol = endpoint.scheme.upper()
            evidence = self.cite(path, evidence_text, "configured_endpoint", host)
            if host.lower() in self.aliases:
                destination = self.aliases[host.lower()]
            elif host in {"localhost", "127.0.0.1", "0.0.0.0"}:
                # A local port without a concrete service mapping cannot establish identity.
                continue
            else:
                kind = "database" if endpoint.scheme not in {"http", "https"} else "system"
                technology = DATABASES.get(endpoint.scheme, "External HTTP API" if kind == "system" else endpoint.scheme)
                destination = self.node(host, kind, technology, "external", evidence)
            category = "DATA_ACCESS" if self.nodes[destination].type in {"database", "data_gateway"} else "RUNTIME_COMMUNICATION"
            self.edge(owner.id, destination, category, protocol, evidence)
