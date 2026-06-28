"""Response Parser for Amazon Bedrock integration.

Parses Bedrock's JSON response into existing Pydantic models.
Does NOT replace existing models — maps AI output into them.
"""

from __future__ import annotations

import logging

from cloud_pilot_ai.bedrock.service import BedrockInvocationError
from cloud_pilot_ai.models.models import (
    AWSArchitecture,
    AWSServiceDetail,
    Connection,
)

logger = logging.getLogger(__name__)


class BedrockResponseParseError(Exception):
    """Raised when the Bedrock response cannot be parsed into models."""

    pass


def parse_architecture_response(data: dict) -> tuple[AWSArchitecture, str | None, str]:
    """Parse Bedrock's JSON response into AWSArchitecture and metadata.

    Args:
        data: Parsed JSON dict from Bedrock response.

    Returns:
        Tuple of (AWSArchitecture, better_solution, data_flow_description).

    Raises:
        BedrockResponseParseError: If the response structure is invalid.
    """
    try:
        # Parse services
        services: list[AWSServiceDetail] = []
        raw_services = data.get("services", [])
        if not raw_services:
            raise BedrockResponseParseError(
                "Bedrock response contains no services. "
                "Expected at least one AWS service recommendation."
            )

        for svc in raw_services:
            service = AWSServiceDetail(
                name=svc.get("name", "Unknown Service"),
                purpose=svc.get("purpose", "Not specified"),
                why_selected=svc.get("why_selected", "Recommended by AI"),
                alternatives_considered=svc.get("alternatives_considered", ["N/A"]),
                configuration=svc.get("configuration", {}),
            )
            # Ensure non-empty justification fields
            if not service.why_selected:
                service = service.model_copy(
                    update={"why_selected": "Recommended by AI based on project requirements"}
                )
            if not service.alternatives_considered:
                service = service.model_copy(
                    update={"alternatives_considered": ["N/A"]}
                )
            services.append(service)

        # Parse connections
        connections: list[Connection] = []
        for conn in data.get("connections", []):
            connections.append(
                Connection(
                    source=conn.get("source", ""),
                    target=conn.get("target", ""),
                    description=conn.get("description", "Data flow"),
                )
            )

        # Parse region and AZs
        region = data.get("region", "ap-south-1")
        availability_zones = data.get("availability_zones", [f"{region}a", f"{region}b"])
        if not availability_zones:
            availability_zones = [f"{region}a", f"{region}b"]

        architecture = AWSArchitecture(
            services=services,
            connections=connections,
            availability_zones=availability_zones,
            region=region,
        )

        # Parse optional fields
        better_solution = data.get("better_solution")
        if better_solution and isinstance(better_solution, str) and better_solution.strip():
            better_solution = better_solution.strip()
        else:
            better_solution = None

        data_flow = data.get("data_flow_description", "")
        if not data_flow:
            # Generate a basic data flow from connections
            if connections:
                parts = [f"{c.source} → {c.target}: {c.description}" for c in connections]
                data_flow = "Data flow:\n" + "\n".join(f"  {i+1}. {p}" for i, p in enumerate(parts))
            else:
                data_flow = f"Data flows through: {', '.join(s.name for s in services)}"

        return architecture, better_solution, data_flow

    except BedrockResponseParseError:
        raise
    except Exception as e:
        raise BedrockResponseParseError(
            f"Failed to parse Bedrock response into architecture models: {e}"
        )
