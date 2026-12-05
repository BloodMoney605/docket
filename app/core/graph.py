"""Grafo de entidades y correlación a partir de resultados OSINT.

No consulta fuentes externas: solo ordena y relaciona la evidencia que ya
devolvieron los módulos. Cada nodo conserva los módulos que lo observaron para
que el analista pueda distinguir una mención aislada de una corroboración.
"""

from __future__ import annotations

import hashlib
import ipaddress
import re
from collections.abc import Iterable
from typing import Any
from urllib.parse import urlsplit

from ..core.countries import country_from_profile

URL_RE = re.compile(r"https?://[^\s<>\"')]+", re.I)
EMAIL_RE = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,63}\b", re.I)
IPV4_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
DOMAIN_RE = re.compile(
    r"^(?=.{4,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$",
    re.I,
)
HASH_RE = re.compile(r"\b(?:[a-f0-9]{32}|[a-f0-9]{40}|[a-f0-9]{64})\b", re.I)
CVE_RE = re.compile(r"\bCVE-\d{4}-\d{4,7}\b", re.I)
ASN_RE = re.compile(r"\bAS\d{2,10}\b", re.I)
PHONE_RE = re.compile(r"^\+\d[\d\s().-]{6,18}\d$")

DOMAIN_KEYS = {
    "domain",
    "host",
    "hostname",
    "nameserver",
    "nameservers",
    "mx",
    "ptr",
    "cname",
    "subdomain",
    "homepage",
    "official",
    "base",
    "website",
    "url",
}
USERNAME_KEYS = {"username", "login", "owner", "user", "handle", "account"}
RESOLUTION_MODULES = {"dns", "ip_intel", "host_intel", "http", "tls", "subdomains", "typosquat"}
MAX_NODES = 500
MAX_EDGES = 1200


def _node_id(kind: str, value: str) -> str:
    digest = hashlib.sha1(f"{kind}|{value}".encode("utf-8", "replace")).hexdigest()
    return f"n_{digest[:16]}"


def _clean(value: str) -> str:
    return str(value or "").strip().strip(".,;:()[]{}<>\"'")


def _is_domain(value: str) -> bool:
    return bool(DOMAIN_RE.match(value.strip().lower().rstrip(".")))


def _hostname_from_url(value: str) -> str:
    try:
        host = urlsplit(value).hostname or ""
    except ValueError:
        return ""
    return host.strip().lower().rstrip(".")


def _iter_strings(value: Any, path: tuple[str, ...] = ()) -> Iterable[tuple[tuple[str, ...], str]]:
    if isinstance(value, dict):
        for key, item in value.items():
            yield from _iter_strings(item, (*path, str(key).lower()))
    elif isinstance(value, (list, tuple, set)):
        for item in value:
            yield from _iter_strings(item, path)
    elif isinstance(value, str):
        yield path, value


def _analytics(nodes: list[dict[str, Any]], edges: list[dict[str, Any]]) -> dict[str, Any]:
    """Métricas locales de grafo: grado, PageRank, componentes y betweenness."""
    ids = [node["id"] for node in nodes]
    values = {node["id"]: node for node in nodes}
    adjacency: dict[str, set[str]] = {node_id: set() for node_id in ids}
    for edge in edges:
        a, b = edge.get("source"), edge.get("target")
        if a in adjacency and b in adjacency and a != b:
            adjacency[a].add(b)
            adjacency[b].add(a)
    degree = {node_id: len(neighbors) for node_id, neighbors in adjacency.items()}
    pagerank = {node_id: 1.0 / max(1, len(ids)) for node_id in ids}
    for _ in range(20):
        updated = {node_id: 0.15 / max(1, len(ids)) for node_id in ids}
        for node_id in ids:
            neighbors = adjacency[node_id]
            if not neighbors:
                continue
            share = pagerank[node_id] / len(neighbors)
            for neighbor in neighbors:
                updated[neighbor] += 0.85 * share
        pagerank = updated
    seen: set[str] = set()
    components: list[int] = []
    for start in ids:
        if start in seen:
            continue
        stack = [start]
        seen.add(start)
        size = 0
        while stack:
            current = stack.pop()
            size += 1
            for neighbor in adjacency[current]:
                if neighbor not in seen:
                    seen.add(neighbor)
                    stack.append(neighbor)
        components.append(size)
    betweenness = {node_id: 0.0 for node_id in ids}
    if len(ids) <= 160:
        for source in ids:
            stack: list[str] = []
            predecessors: dict[str, list[str]] = {node_id: [] for node_id in ids}
            sigma = {node_id: 0.0 for node_id in ids}
            sigma[source] = 1.0
            distance = {node_id: -1 for node_id in ids}
            distance[source] = 0
            queue = [source]
            while queue:
                vertex = queue.pop(0)
                stack.append(vertex)
                for neighbor in adjacency[vertex]:
                    if distance[neighbor] < 0:
                        distance[neighbor] = distance[vertex] + 1
                        queue.append(neighbor)
                    if distance[neighbor] == distance[vertex] + 1:
                        sigma[neighbor] += sigma[vertex]
                        predecessors[neighbor].append(vertex)
            delta = {node_id: 0.0 for node_id in ids}
            while stack:
                vertex = stack.pop()
                for predecessor in predecessors[vertex]:
                    if sigma[vertex]:
                        delta[predecessor] += (sigma[predecessor] / sigma[vertex]) * (1 + delta[vertex])
                if vertex != source:
                    betweenness[vertex] += delta[vertex]
        if len(ids) > 2:
            scale = 1.0 / ((len(ids) - 1) * (len(ids) - 2))
            betweenness = {node_id: value * scale for node_id, value in betweenness.items()}
    top_degree = sorted(degree, key=lambda node_id: (-degree[node_id], values[node_id]["value"]))[:10]
    top_pagerank = sorted(pagerank, key=lambda node_id: (-pagerank[node_id], values[node_id]["value"]))[:10]
    top_betweenness = sorted(betweenness, key=lambda node_id: (-betweenness[node_id], values[node_id]["value"]))[:10]
    return {
        "density": round((2 * len(edges)) / max(1, len(ids) * (len(ids) - 1)), 4),
        "average_degree": round(sum(degree.values()) / max(1, len(ids)), 2),
        "components": sorted(components, reverse=True),
        "top_degree": [{"id": node_id, "type": values[node_id]["type"], "value": values[node_id]["value"], "score": degree[node_id]} for node_id in top_degree],
        "top_pagerank": [{"id": node_id, "type": values[node_id]["type"], "value": values[node_id]["value"], "score": round(pagerank[node_id], 5)} for node_id in top_pagerank],
        "top_betweenness": [{"id": node_id, "type": values[node_id]["type"], "value": values[node_id]["value"], "score": round(betweenness[node_id], 5)} for node_id in top_betweenness],
    }


def _graph_data(module_name: str, data: dict[str, Any]) -> dict[str, Any]:
    """Descarta enlaces de navegación que no son evidencia del objetivo.

    El grafo debe representar entidades observadas, no los enlaces de Google,
    Bing, DuckDuckGo, perfiles `not_found` ni botones de búsqueda de la UI.
    """
    if not isinstance(data, dict):
        return {}
    if module_name == "dorks":
        return {}
    if module_name == "mentions":
        return {"results": data.get("results") or [], "username": data.get("query")}
    if module_name == "username":
        return {
            "results": [
                item
                for item in (data.get("results") or [])
                if isinstance(item, dict) and item.get("state") == "found"
            ],
            "username": data.get("username"),
        }
    if module_name == "phone":
        return {key: value for key, value in data.items() if key != "search_urls"}
    return data


NOISE_PATH_KEYS = {
    "avatar",
    "profile_pic",
    "profile_pic_url",
    "profile_pic_url_hd",
    "favicon",
    "thumbnail",
    "image",
    "og_image",
}


class _GraphBuilder:
    def __init__(self, investigation: dict[str, Any]) -> None:
        self.investigation = investigation
        self.nodes: dict[str, dict[str, Any]] = {}
        self.edges: dict[tuple[str, str, str], dict[str, Any]] = {}
        self.module_entities: dict[str, dict[str, set[str]]] = {}
        self.sources: dict[str, dict[str, Any]] = {}
        self.url_countries: dict[str, dict[str, str]] = {}

    def _collect_profile_countries(self, module_name: str, data: dict[str, Any]) -> None:
        """Adjunta país explícito a la URL del perfil, sin inferirlo por IP."""
        profiles: list[dict[str, Any]] = []
        if module_name == "username":
            for result in data.get("results") or []:
                if (
                    isinstance(result, dict)
                    and result.get("state") == "found"
                    and isinstance(result.get("profile"), dict)
                ):
                    profiles.append(result)
        elif module_name == "github" and isinstance(data.get("profile"), dict):
            profile = data["profile"]
            profiles.append(
                {
                    "url": profile.get("url") or "",
                    "profile": profile,
                }
            )
        for item in profiles:
            profile = item.get("profile") or {}
            url = str(item.get("url") or profile.get("url") or "").strip()
            country = country_from_profile(profile)
            if url and country:
                self.url_countries[url] = country

    def _add_node(
        self,
        kind: str,
        value: str,
        *,
        module: str = "",
        label: str = "",
    ) -> str:
        value = _clean(value)
        if not value:
            return ""
        if kind == "domain":
            value = value.lower().rstrip(".")
        if kind in {"ip", "url", "email"}:
            value = value.strip()
        node_id = _node_id(kind, value)
        node = self.nodes.get(node_id)
        if node is None:
            if len(self.nodes) >= MAX_NODES:
                return ""
            node = {
                "id": node_id,
                "type": kind,
                "value": value,
                "label": label or value,
                "modules": set(),
                "count": 0,
            }
            self.nodes[node_id] = node
        if module:
            node["modules"].add(module)
        if kind == "url":
            country = self.url_countries.get(value)
            if country:
                node["country"] = country.get("country", "")
                node["country_code"] = country.get("country_code", "")
                node["country_es"] = country.get("country_es", "")
        node["count"] += 1
        return node_id

    def _add_edge(
        self,
        source: str,
        target: str,
        relation: str,
        *,
        module: str = "",
    ) -> None:
        if not source or not target or source == target:
            return
        if source not in self.nodes or target not in self.nodes:
            return
        if len(self.edges) >= MAX_EDGES:
            return
        key = (source, target, relation)
        edge = self.edges.get(key)
        if edge is None:
            self.edges[key] = {
                "source": source,
                "target": target,
                "relation": relation,
                "modules": [module] if module else [],
            }
        elif module and module not in edge["modules"]:
            edge["modules"].append(module)

    def _remember(self, module: str, kind: str, value: str) -> None:
        if not module:
            return
        self.module_entities.setdefault(module, {}).setdefault(kind, set()).add(value)

    def _extract_entity(self, kind: str, value: str, module: str, label: str = "") -> str:
        node_id = self._add_node(kind, value, module=module, label=label)
        self._remember(module, kind, value)
        return node_id

    def _consume_string(self, path: tuple[str, ...], raw: str, module: str) -> None:
        text = str(raw or "").strip()
        if not text or len(text) > 4096:
            return
        lower_path = path[-1] if path else ""
        if lower_path in NOISE_PATH_KEYS:
            return

        for url in URL_RE.findall(text):
            url = _clean(url)
            url_id = self._extract_entity("url", url, module)
            host = _hostname_from_url(url)
            if _is_domain(host):
                domain_id = self._extract_entity("domain", host, module)
                self._add_edge(url_id, domain_id, "hosted_on", module=module)

        for email in EMAIL_RE.findall(text):
            email = _clean(email).lower()
            email_id = self._extract_entity("email", email, module)
            if "@" in email:
                domain = email.rsplit("@", 1)[1]
                if _is_domain(domain):
                    domain_id = self._extract_entity("domain", domain, module)
                    self._add_edge(email_id, domain_id, "belongs_to", module=module)

        for ip in IPV4_RE.findall(text):
            try:
                normalized = ipaddress.ip_address(ip).compressed
            except ValueError:
                continue
            self._extract_entity("ip", normalized, module)

        for value in HASH_RE.findall(text):
            self._extract_entity("hash", value.lower(), module)
        for value in CVE_RE.findall(text):
            self._extract_entity("cve", value.upper(), module)
        for value in ASN_RE.findall(text):
            self._extract_entity("asn", value.upper(), module)

        candidate = _clean(text)
        if candidate and " " not in candidate and "@" not in candidate and not URL_RE.match(candidate):
            if _is_domain(candidate):
                self._extract_entity("domain", candidate, module)
            elif ":" not in candidate and len(candidate) <= 64 and lower_path in USERNAME_KEYS:
                self._extract_entity("username", candidate, module)
        if lower_path in {"phone", "phone_number", "telephone", "mobile"} or module == "phone":
            phone_candidate = _clean(text).replace(" ", "")
            if PHONE_RE.match(_clean(text)) or (
                phone_candidate.startswith("+") and phone_candidate[1:].isdigit()
            ):
                self._extract_entity("phone", _clean(text), module)

    def build(self) -> dict[str, Any]:
        target = str(self.investigation.get("target") or "")
        target_type = str(self.investigation.get("target_type") or "text")
        target_id = self._add_node(target_type, target, label=target)
        modules = [item for item in (self.investigation.get("modules") or []) if isinstance(item, dict)]

        for module in modules:
            name = str(module.get("module") or "module")
            data = module.get("data") if isinstance(module.get("data"), dict) else {}
            self._collect_profile_countries(name, data)
            before = set(self.nodes)
            for path, text in _iter_strings(_graph_data(name, data)):
                self._consume_string(path, text, name)
            allowed_profile_sources = None
            if name == "username":
                allowed_profile_sources = {
                    str(item.get("url") or "")
                    for item in data.get("results") or []
                    if isinstance(item, dict) and item.get("state") == "found"
                }
            for source in module.get("sources") or []:
                if not isinstance(source, dict):
                    continue
                source_name = _clean(str(source.get("name") or ""))
                source_url = _clean(str(source.get("url") or ""))
                if allowed_profile_sources is not None and source_url not in allowed_profile_sources:
                    continue
                if source_url:
                    self.sources[source_url] = {
                        "name": source_name or source_url,
                        "url": source_url,
                        "module": name,
                    }
                elif source_name:
                    self.sources[source_name] = {
                        "name": source_name,
                        "url": "",
                        "module": name,
                    }
            for node_id in set(self.nodes) - before:
                self._add_edge(target_id, node_id, "observes", module=name)

        # Relaciones de resolución dentro del mismo módulo.
        for module, entities in self.module_entities.items():
            if module not in RESOLUTION_MODULES:
                continue
            domains = [value for value in entities.get("domain", set()) if value != target]
            ips = entities.get("ip", set())
            for domain in domains:
                domain_id = _node_id("domain", domain.lower().rstrip("."))
                for ip in ips:
                    ip_id = _node_id("ip", ip)
                    self._add_edge(domain_id, ip_id, "resolves_to", module=module)

        # Perfiles de usuario y URLs. Sólo se relaciona una URL con un alias
        # cuando la URL realmente contiene ese alias; de lo contrario el grafo
        # inventaría relaciones "profile_at" entre un usuario y cualquier enlace
        # del mismo módulo.
        for module, entities in self.module_entities.items():
            urls = [value for value in entities.get("url", set())]
            usernames = [value for value in entities.get("username", set())]
            for username in usernames:
                lowered = username.casefold()
                username_id = _node_id("username", username)
                for url in urls:
                    if module != "username" and lowered not in url.casefold():
                        continue
                    self._add_edge(username_id, _node_id("url", url), "profile_at", module=module)

        # Correlaciones: una entidad observada por más de un módulo.
        correlations: list[dict[str, Any]] = []
        for node in self.nodes.values():
            module_list = sorted(node.get("modules") or [])
            if node["type"] == "source" or node["id"] == target_id or len(module_list) < 2:
                continue
            correlations.append(
                {
                    "kind": "corroborated_entity",
                    "type": node["type"],
                    "value": node["value"],
                    "modules": module_list,
                    "count": len(module_list),
                }
            )
        correlations.sort(key=lambda item: (-int(item["count"]), str(item["type"]), str(item["value"])))

        # IP compartida por varios dominios.
        shared: dict[str, set[str]] = {}
        for edge in self.edges.values():
            if edge["relation"] != "resolves_to":
                continue
            source = self.nodes.get(edge["source"], {})
            target_node = self.nodes.get(edge["target"], {})
            if source.get("type") == "domain" and target_node.get("type") == "ip":
                shared.setdefault(str(target_node["value"]), set()).add(str(source["value"]))
        for ip, domains in shared.items():
            if len(domains) >= 2:
                correlations.append(
                    {
                        "kind": "shared_ip",
                        "type": "ip",
                        "value": ip,
                        "modules": ["dns"],
                        "count": len(domains),
                        "related": sorted(domains),
                    }
                )

        nodes = sorted(
            self.nodes.values(),
            key=lambda item: (0 if item["id"] == target_id else 1, str(item["type"]), str(item["value"])),
        )
        for node in nodes:
            node["modules"] = sorted(node.get("modules") or [])
        edges = sorted(
            self.edges.values(),
            key=lambda item: (item["relation"], item["source"], item["target"]),
        )
        by_type: dict[str, int] = {}
        for node in nodes:
            by_type[node["type"]] = by_type.get(node["type"], 0) + 1
        return {
            "nodes": nodes,
            "edges": edges,
            "correlations": correlations,
            "sources": sorted(self.sources.values(), key=lambda item: (item["module"], item["name"])),
            "analytics": _analytics(nodes, edges),
            "stats": {
                "nodes": len(nodes),
                "edges": len(edges),
                "correlations": len(correlations),
                "by_type": by_type,
            },
        }


def build_graph(investigation: dict[str, Any]) -> dict[str, Any]:
    """Construye un grafo determinista a partir de una investigación."""
    if not isinstance(investigation, dict):
        return {"nodes": [], "edges": [], "correlations": [], "stats": {"nodes": 0, "edges": 0, "correlations": 0, "by_type": {}}}
    return _GraphBuilder(investigation).build()
