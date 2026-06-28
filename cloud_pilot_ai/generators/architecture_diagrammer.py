"""Architecture Diagrammer for CloudPilot AI.

Generates Mermaid flowchart and ASCII art diagrams from an AWSArchitecture specification.
Includes all services, connections, data flow directions, and multi-AZ distribution.
"""

import re

from cloud_pilot_ai.models.models import AWSArchitecture


def _sanitize_node_id(name: str) -> str:
    """Convert a service name into a valid Mermaid node ID.

    Replaces spaces and special characters with underscores, ensuring the ID
    starts with a letter.
    """
    sanitized = re.sub(r"[^a-zA-Z0-9]", "_", name)
    # Ensure it starts with a letter
    if sanitized and not sanitized[0].isalpha():
        sanitized = "svc_" + sanitized
    return sanitized


def _generate_mermaid(architecture: AWSArchitecture) -> str:
    """Generate a valid Mermaid flowchart diagram from the architecture."""
    lines: list[str] = ["flowchart TD"]

    has_multiple_azs = len(architecture.availability_zones) > 1

    if has_multiple_azs:
        # Group services into AZs using subgraphs
        # Distribute services across AZs round-robin for visualization
        az_groups: dict[str, list[str]] = {
            az: [] for az in architecture.availability_zones
        }
        for i, service in enumerate(architecture.services):
            az = architecture.availability_zones[i % len(architecture.availability_zones)]
            az_groups[az].append(service.name)

        for az, service_names in az_groups.items():
            az_id = _sanitize_node_id(az)
            lines.append(f"    subgraph {az_id}[\"{az}\"]")
            for svc_name in service_names:
                node_id = _sanitize_node_id(svc_name)
                lines.append(f"        {node_id}[\"{svc_name}\"]")
            lines.append("    end")
    else:
        # No multi-AZ: just list all services as nodes
        for service in architecture.services:
            node_id = _sanitize_node_id(service.name)
            lines.append(f"    {node_id}[\"{service.name}\"]")

    # Add connections as edges
    for conn in architecture.connections:
        source_id = _sanitize_node_id(conn.source)
        target_id = _sanitize_node_id(conn.target)
        # Use pipe-delimited label for Mermaid edge labels
        label = conn.description.replace('"', "'")
        lines.append(f"    {source_id} -->|\"{label}\"| {target_id}")

    return "\n".join(lines)


def _generate_ascii(architecture: AWSArchitecture) -> str:
    """Generate an ASCII art diagram from the architecture."""
    lines: list[str] = []

    has_multiple_azs = len(architecture.availability_zones) > 1

    # Header
    lines.append(f"Region: {architecture.region}")
    lines.append("=" * 60)
    lines.append("")

    if has_multiple_azs:
        # Group services into AZs round-robin
        az_groups: dict[str, list[str]] = {
            az: [] for az in architecture.availability_zones
        }
        for i, service in enumerate(architecture.services):
            az = architecture.availability_zones[i % len(architecture.availability_zones)]
            az_groups[az].append(service.name)

        for az, service_names in az_groups.items():
            lines.append(f"┌─── {az} ───┐")
            for svc_name in service_names:
                box_width = max(len(svc_name) + 4, 20)
                lines.append(f"│  ┌{'─' * (box_width - 2)}┐  │")
                lines.append(f"│  │ {svc_name:<{box_width - 4}} │  │")
                lines.append(f"│  └{'─' * (box_width - 2)}┘  │")
            lines.append(f"└{'─' * (len(az) + 6)}┘")
            lines.append("")
    else:
        lines.append("Services:")
        lines.append("-" * 40)
        for service in architecture.services:
            box_width = max(len(service.name) + 4, 20)
            lines.append(f"  ┌{'─' * (box_width - 2)}┐")
            lines.append(f"  │ {service.name:<{box_width - 4}} │")
            lines.append(f"  └{'─' * (box_width - 2)}┘")
        lines.append("")

    # Connections section
    if architecture.connections:
        lines.append("Connections:")
        lines.append("-" * 40)
        for conn in architecture.connections:
            lines.append(f"  {conn.source} ──→ {conn.target}")
            lines.append(f"      [{conn.description}]")
        lines.append("")

    return "\n".join(lines)


def generate_diagrams(architecture: AWSArchitecture) -> tuple[str, str]:
    """Generate both Mermaid and ASCII diagrams for an AWS architecture.

    Args:
        architecture: The AWSArchitecture specification containing services,
            connections, availability zones, and region.

    Returns:
        A tuple of (mermaid_diagram, ascii_diagram) strings.
    """
    mermaid = _generate_mermaid(architecture)
    ascii_art = _generate_ascii(architecture)
    return mermaid, ascii_art
