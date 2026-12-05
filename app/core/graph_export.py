"""Exportadores del grafo a GraphML y al formato de importación de Neo4j."""

from __future__ import annotations

from typing import Any
from xml.sax.saxutils import escape, quoteattr


def _node_properties(node: dict[str, Any]) -> dict[str, str]:
    values = {
        "type": str(node.get("type") or ""),
        "value": str(node.get("value") or ""),
        "modules": ", ".join(str(item) for item in node.get("modules") or []),
    }
    for key in ("country", "country_code", "state"):
        if node.get(key):
            values[key] = str(node[key])
    return values


def graphml(graph: dict[str, Any]) -> str:
    nodes = [node for node in graph.get("nodes") or [] if isinstance(node, dict)]
    edges = [edge for edge in graph.get("edges") or [] if isinstance(edge, dict)]
    keys = ("type", "value", "modules", "country", "country_code", "state", "relation")
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<graphml xmlns="http://graphml.graphdrawing.org/xmlns">',
        *[
            f'  <key id="{key}" for="all" attr.name="{key}" attr.type="string"/>'
            for key in keys
        ],
        '  <graph id="Docket" edgedefault="undirected">',
    ]
    for node in nodes:
        node_id = quoteattr(str(node.get("id") or ""))
        lines.append(f"    <node id={node_id}>")
        for key, value in _node_properties(node).items():
            lines.append(f'      <data key="{key}">{escape(value)}</data>')
        lines.append("    </node>")
    for index, edge in enumerate(edges):
        source = quoteattr(str(edge.get("source") or ""))
        target = quoteattr(str(edge.get("target") or ""))
        lines.append(
            f'    <edge id="e{index}" source={source} target={target}>'
            f'<data key="relation">{escape(str(edge.get("relation") or ""))}</data>'
            "</edge>"
        )
    lines.extend(["  </graph>", "</graphml>", ""])
    return "\n".join(lines)


def neo4j(graph: dict[str, Any]) -> dict[str, Any]:
    nodes = []
    for node in graph.get("nodes") or []:
        if not isinstance(node, dict):
            continue
        properties = _node_properties(node)
        properties["modules"] = node.get("modules") or []
        nodes.append(
            {
                "id": str(node.get("id") or ""),
                "labels": ["Entity", str(node.get("type") or "unknown")],
                "properties": properties,
            }
        )
    relationships = []
    for index, edge in enumerate(graph.get("edges") or []):
        if not isinstance(edge, dict):
            continue
        relationships.append(
            {
                "id": f"r{index}",
                "type": str(edge.get("relation") or "RELATED").upper().replace("-", "_"),
                "startNode": str(edge.get("source") or ""),
                "endNode": str(edge.get("target") or ""),
                "properties": {
                    "modules": edge.get("modules") or [],
                },
            }
        )
    return {"nodes": nodes, "relationships": relationships}
