"""Tests for the Security Advisor module."""

import pytest

from cloud_pilot_ai.generators.security_advisor import (
    generate_recommendations,
    _requires_dpdp_compliance,
    _has_service,
)
from cloud_pilot_ai.models.models import (
    AWSArchitecture,
    AWSServiceDetail,
    Connection,
    SecurityRecommendations,
)


# --- Helper factories ---


def _make_service(name: str, purpose: str = "General purpose") -> AWSServiceDetail:
    """Create a minimal AWSServiceDetail for testing."""
    return AWSServiceDetail(
        name=name,
        purpose=purpose,
        why_selected="Best fit for requirements",
        alternatives_considered=["Alternative A"],
        configuration={},
    )


def _make_architecture(
    services: list[str] | None = None,
    region: str = "us-east-1",
    availability_zones: list[str] | None = None,
) -> AWSArchitecture:
    """Create a minimal AWSArchitecture for testing."""
    if services is None:
        services = ["Lambda", "DynamoDB", "API Gateway"]
    if availability_zones is None:
        availability_zones = ["us-east-1a"]

    svc_details = [_make_service(name) for name in services]
    connections = []
    if len(svc_details) > 1:
        connections = [
            Connection(
                source=svc_details[0].name,
                target=svc_details[1].name,
                description="Data flow",
            )
        ]

    return AWSArchitecture(
        services=svc_details,
        connections=connections,
        availability_zones=availability_zones,
        region=region,
    )


# --- Unit tests for generate_recommendations ---


class TestGenerateRecommendations:
    """Tests for the main generate_recommendations function."""

    def test_returns_security_recommendations_model(self):
        """Should return a valid SecurityRecommendations instance."""
        arch = _make_architecture()
        result = generate_recommendations(arch, [])
        assert isinstance(result, SecurityRecommendations)

    def test_all_seven_domains_non_empty(self):
        """All seven security domains should have at least one recommendation."""
        arch = _make_architecture()
        result = generate_recommendations(arch, [])

        assert len(result.iam) > 0
        assert len(result.encryption) > 0
        assert len(result.vpc) > 0
        assert len(result.security_groups) > 0
        assert len(result.secrets_management) > 0
        assert len(result.auditing) > 0
        assert len(result.monitoring) > 0

    def test_all_domains_non_empty_single_service(self):
        """Even with a single service, all domains should be non-empty."""
        arch = _make_architecture(services=["S3"])
        result = generate_recommendations(arch, [])

        assert len(result.iam) > 0
        assert len(result.encryption) > 0
        assert len(result.vpc) > 0
        assert len(result.security_groups) > 0
        assert len(result.secrets_management) > 0
        assert len(result.auditing) > 0
        assert len(result.monitoring) > 0

    def test_all_domains_non_empty_many_services(self):
        """With many services, all domains should still be non-empty."""
        services = ["EC2", "RDS", "S3", "Lambda", "CloudFront", "ALB", "ElastiCache"]
        arch = _make_architecture(services=services)
        result = generate_recommendations(arch, [])

        assert len(result.iam) > 0
        assert len(result.encryption) > 0
        assert len(result.vpc) > 0
        assert len(result.security_groups) > 0
        assert len(result.secrets_management) > 0
        assert len(result.auditing) > 0
        assert len(result.monitoring) > 0

    def test_iam_includes_least_privilege(self):
        """IAM recommendations should include the least-privilege principle."""
        arch = _make_architecture()
        result = generate_recommendations(arch, [])

        iam_text = " ".join(result.iam).lower()
        assert "least-privilege" in iam_text or "least privilege" in iam_text

    def test_dpdp_compliance_none_for_non_indian_region(self):
        """dpdp_compliance should be None when not in India and no DPDP compliance."""
        arch = _make_architecture(region="us-east-1")
        result = generate_recommendations(arch, [])
        assert result.dpdp_compliance is None

    def test_dpdp_compliance_non_null_for_ap_south_1(self):
        """dpdp_compliance should be non-null when region is ap-south-1."""
        arch = _make_architecture(region="ap-south-1")
        result = generate_recommendations(arch, [])
        assert result.dpdp_compliance is not None
        assert len(result.dpdp_compliance) > 0

    def test_dpdp_compliance_non_null_for_dpdp_in_compliance_list(self):
        """dpdp_compliance should be non-null when compliance list contains 'DPDP'."""
        arch = _make_architecture(region="eu-west-1")
        result = generate_recommendations(arch, ["DPDP"])
        assert result.dpdp_compliance is not None
        assert len(result.dpdp_compliance) > 0

    def test_dpdp_compliance_case_insensitive(self):
        """DPDP detection in compliance list should be case-insensitive."""
        arch = _make_architecture(region="us-west-2")
        result = generate_recommendations(arch, ["dpdp"])
        assert result.dpdp_compliance is not None
        assert len(result.dpdp_compliance) > 0

    def test_dpdp_compliance_none_for_other_compliance(self):
        """dpdp_compliance should be None when compliance has unrelated items."""
        arch = _make_architecture(region="eu-west-1")
        result = generate_recommendations(arch, ["HIPAA", "SOC2", "PCI-DSS"])
        assert result.dpdp_compliance is None

    def test_recommendations_are_strings(self):
        """All recommendations should be non-empty strings."""
        arch = _make_architecture(
            services=["EC2", "RDS", "S3", "Lambda"],
            region="ap-south-1",
        )
        result = generate_recommendations(arch, ["DPDP"])

        for domain in [
            result.iam,
            result.encryption,
            result.vpc,
            result.security_groups,
            result.secrets_management,
            result.auditing,
            result.monitoring,
            result.dpdp_compliance,
        ]:
            assert domain is not None
            for rec in domain:
                assert isinstance(rec, str)
                assert len(rec.strip()) > 0

    def test_service_specific_recommendations_for_rds(self):
        """RDS in architecture should trigger database-specific recommendations."""
        arch = _make_architecture(services=["RDS", "Lambda"])
        result = generate_recommendations(arch, [])

        # Should have database-specific recommendations in encryption
        encryption_text = " ".join(result.encryption).lower()
        assert "rds" in encryption_text or "database" in encryption_text

    def test_service_specific_recommendations_for_lambda(self):
        """Lambda in architecture should trigger Lambda-specific recommendations."""
        arch = _make_architecture(services=["Lambda", "API Gateway"])
        result = generate_recommendations(arch, [])

        iam_text = " ".join(result.iam).lower()
        assert "lambda" in iam_text

    def test_empty_compliance_list(self):
        """Empty compliance list should work without errors."""
        arch = _make_architecture(region="us-east-1")
        result = generate_recommendations(arch, [])
        assert result.dpdp_compliance is None

    def test_multi_az_vpc_recommendations(self):
        """Multi-AZ architecture should trigger AZ distribution recommendation."""
        arch = _make_architecture(
            services=["EC2", "RDS"],
            availability_zones=["us-east-1a", "us-east-1b"],
        )
        result = generate_recommendations(arch, [])

        vpc_text = " ".join(result.vpc).lower()
        assert "availability zone" in vpc_text or "multiple" in vpc_text


# --- Unit tests for helper functions ---


class TestRequiresDpdpCompliance:
    """Tests for the _requires_dpdp_compliance helper."""

    def test_ap_south_1_region(self):
        arch = _make_architecture(region="ap-south-1")
        assert _requires_dpdp_compliance(arch, []) is True

    def test_non_indian_region_no_dpdp(self):
        arch = _make_architecture(region="us-east-1")
        assert _requires_dpdp_compliance(arch, []) is False

    def test_dpdp_in_compliance_uppercase(self):
        arch = _make_architecture(region="eu-west-1")
        assert _requires_dpdp_compliance(arch, ["DPDP"]) is True

    def test_dpdp_in_compliance_lowercase(self):
        arch = _make_architecture(region="eu-west-1")
        assert _requires_dpdp_compliance(arch, ["dpdp"]) is True

    def test_dpdp_among_other_compliance(self):
        arch = _make_architecture(region="us-west-2")
        assert _requires_dpdp_compliance(arch, ["HIPAA", "DPDP", "SOC2"]) is True

    def test_no_dpdp_in_compliance(self):
        arch = _make_architecture(region="us-west-2")
        assert _requires_dpdp_compliance(arch, ["HIPAA", "SOC2"]) is False


class TestHasService:
    """Tests for the _has_service helper."""

    def test_finds_service_by_keyword(self):
        arch = _make_architecture(services=["Lambda", "S3"])
        assert _has_service(arch, "lambda") is True

    def test_case_insensitive_match(self):
        arch = _make_architecture(services=["Lambda"])
        assert _has_service(arch, "lambda") is True

    def test_no_match(self):
        arch = _make_architecture(services=["Lambda", "S3"])
        assert _has_service(arch, "rds") is False

    def test_multiple_keywords(self):
        arch = _make_architecture(services=["RDS"])
        assert _has_service(arch, "rds", "aurora") is True
