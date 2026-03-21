from __future__ import annotations


def render_mermaid_skill_graph(visual_graph: dict) -> str:
    lines = [
        "flowchart LR",
        "classDef grounded fill:#2E8B57,color:#ffffff,stroke:#1f6a43;",
        "classDef warning fill:#D98E04,color:#111111,stroke:#a66d03;",
        "classDef blocker fill:#C0392B,color:#ffffff,stroke:#922B21;",
        "classDef placeholder fill:#7F8C8D,color:#ffffff,stroke:#566573;",
        "classDef low_confidence fill:#5B6C8F,color:#ffffff,stroke:#44506b;",
    ]

    for node in sorted(visual_graph["nodes"], key=lambda item: item["id"]):
        label = node["label"].replace('"', "'")
        lines.append(f'    {node["id"]}["{label}"]')
    for edge in sorted(visual_graph["edges"], key=lambda item: item["id"]):
        lines.append(f'    {edge["source"]} -->|{edge["edge_type"]}| {edge["target"]}')
    for node in sorted(visual_graph["nodes"], key=lambda item: item["id"]):
        lines.append(f'    class {node["id"]} {node["status_class"]};')

    return "\n".join(lines) + "\n"
