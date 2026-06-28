"""Tests for the Architecture Diagrammer component."""

import pytest

from cloud_pilot_ai.generators.architecture_diagrammer import (
    generate_diagrams,
    _sanitize_node_id,
)
from cloud_pilot_ai.models.models import AWSArchitecture, AWSServiceDetail, Connection


# --- Fixtures ---


def _make_service(name: str) -> AWSServiceDetail:
    """Helper to create a minimal AWSServiceDetail."""
    return AWSServiceDetail(
        name=name,
        purpose=f"Purpose of {name}",
        why_selected=f"Best fit for {name} use case",
        alternatives_considered=["Alternative A"],
        configuration={},
    )


def _make_architecture(
    service_names: list[str],
    connections: list[tuple[str, str, str]] | None = None,
    availability_zones: list[str] | None = None,
    region: str = "ap-south-1",
) -> AWSArchitecture:
    """Helper to build an AWSArchitecture from simple inputs."""
    services = [_make_service(name) for name in service_names]
    conns = [
        Connection(source=src, target=tgt, description=desc)
        for src, tgt, desc in (connections or [])
    ]
    azs = availability_zones or ["ap-south-1a"]
    return AWSArchitecture(
        services=services,
        connections=conns,
        availability_zones=azs,
        region=region,
    )


# --- Unit Tests: _sanitize_node_id ---


class TestSanitizeNodeId:
    def test_simple_name(self):
        assert _sanitize_node_id("Lambda") == "Lambda"

    def test_name_with_spaces(self):
        assert _sanitize_node_id("API Gateway") == "API_Gateway"

    def test_name_with_special_chars(self):
        assert _sanitize_node_id("S3 (Bucket)") == "S3__Bucket_"

    def test_name_starting_with_number(self):
        result = _sanitize_node_id("3rdPartyAPI")
        assert result[0].isalpha()

    def test_empty_string(self):
        result = _sanitize_node_id("")
        assert result == ""


# --- Unit Tests: Single service, no connections ---


class TestSingleService:
    def test_mermaid_contains_service_name(self):
        arch = _make_architecture(["Lambda"])
        mermaid, _ = generate_diagrams(arch)
        assert "Lambda" in mermaid

    def test_ascii_contains_service_name(self):
        arch = _make_architecture(["Lambda"])
        _, ascii_art = generate_diagrams(arch)
        assert "Lambda" in ascii_art

    def test_mermaid_starts_with_flowchart(self):
        arch = _make_architecture(["Lambda"])
        mermaid, _ = generate_diagrams(arch)
        assert mermaid.startswith("flowchart TD")


# --- Unit Tests: Multiple services with connections ---


class TestMultipleServicesWithConnections:
    @pytest.fixture
    def arch(self):
        return _make_architecture(
            service_names=["API Gateway", "Lambda", "DynamoDB"],
            connections=[
                ("API Gateway", "Lambda", "HTTP request"),
                ("Lambda", "DynamoDB", "Read/Write data"),
            ],
        )

    def test_mermaid_contains_all_services(self, arch):
        mermaid, _ = generate_diagrams(arch)
        assert "API Gateway" in mermaid
        assert "Lambda" in mermaid
        assert "DynamoDB" in mermaid

    def test_ascii_contains_all_services(self, arch):
        _, ascii_art = generate_diagrams(arch)
        assert "API Gateway" in ascii_art
        assert "Lambda" in ascii_art
        assert "DynamoDB" in ascii_art

    def test_mermaid_contains_connections(self, arch):
        mermaid, _ = generate_diagrams(arch)
        assert "HTTP request" in mermaid
        assert "Read/Write data" in mermaid

    def test_ascii_contains_connections(self, arch):
        _, ascii_art = generate_diagrams(arch)
        assert "API Gateway" in ascii_art
        assert "DynamoDB" in ascii_art
        assert "HTTP request" in ascii_art
        assert "Read/Write data" in ascii_art

    def test_mermaid_has_edge_syntax(self, arch):
        mermaid, _ = generate_diagrams(arch)
        # Verify arrow syntax is present
        assert "-->" in mermaid


# --- Unit Tests: Multi-AZ distribution ---


class TestMultiAZDistribution:
    @pytest.fixture
    def arch(self):
        return _make_architecture(
            service_names=["EC2", "RDS", "ElastiCache", "S3"],
            connections=[("EC2", "RDS", "Database queries")],
            availability_zones=["ap-south-1a", "ap-south-1b"],
            region="ap-south-1",
        )

    def test_mermaid_contains_az_identifiers(self, arch):
        mermaid, _ = generate_diagrams(arch)
        assert "ap-south-1a" in mermaid
        assert "ap-south-1b" in mermaid

    def test_ascii_contains_az_identifiers(self, arch):
        _, ascii_art = generate_diagrams(arch)
        assert "ap-south-1a" in ascii_art
        assert "ap-south-1b" in ascii_art

    def test_mermaid_uses_subgraph_for_azs(self, arch):
        mermaid, _ = generate_diagrams(arch)
        assert "subgraph" in mermaid

    def test_mermaid_contains_all_services(self, arch):
        mermaid, _ = generate_diagrams(arch)
        for svc in ["EC2", "RDS", "ElastiCache", "S3"]:
            assert svc in mermaid

    def test_ascii_contains_all_services(self, arch):
        _, ascii_art = generate_diagrams(arch)
        for svc in ["EC2", "RDS", "ElastiCache", "S3"]:
            assert svc in ascii_art

    def test_ascii_contains_region(self, arch):
        _, ascii_art = generate_diagrams(arch)
        assert "ap-south-1" in ascii_art


# --- Unit Tests: Edge cases ---


class TestEdgeCases:
    def test_empty_services_list(self):
        arch = AWSArchitecture(
            services=[],
            connections=[],
            availability_zones=["us-east-1a"],
            region="us-east-1",
        )
        mermaid, ascii_art = generate_diagrams(arch)
        assert "flowchart TD" in mermaid
        assert "us-east-1" in ascii_art

    def test_service_name_with_special_characters(self):
        arch = _make_architecture(["AWS Lambda (Python 3.12)"])
        mermaid, ascii_art = generate_diagrams(arch)
        assert "AWS Lambda (Python 3.12)" in mermaid
        assert "AWS Lambda (Python 3.12)" in ascii_art

    def test_connection_description_with_quotes(self):
        arch = _make_architecture(
            service_names=["A", "B"],
            connections=[("A", "B", 'Send "data" payload')],
        )
        mermaid, _ = generate_diagrams(arch)
        # Should not break Mermaid syntax - quotes are escaped
        assert "Send" in mermaid
        assert "data" in mermaid

    def test_three_azs(self):
        arch = _make_architecture(
            service_names=["Svc1", "Svc2", "Svc3"],
            availability_zones=["us-east-1a", "us-east-1b", "us-east-1c"],
        )
        mermaid, ascii_art = generate_diagrams(arch)
        assert "us-east-1a" in mermaid
        assert "us-east-1b" in mermaid
        assert "us-east-1c" in mermaid
        assert "us-east-1a" in ascii_art
        assert "us-east-1b" in ascii_art
        assert "us-east-1c" in ascii_art

    def test_returns_tuple_of_strings(self):
        arch = _make_architecture(["Lambda"])
        result = generate_diagrams(arch)
        assert isinstance(result, tuple)
        assert len(result) == 2
        assert isinstance(result[0], str)
        assert isinstance(result[1], str)
