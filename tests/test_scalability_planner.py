"""Tests for the Scalability Planner module."""

import pytest

from cloud_pilot_ai.generators.scalability_planner import generate_plan
from cloud_pilot_ai.models.models import (
    AWSArchitecture,
    AWSServiceDetail,
    Connection,
    CostEstimate,
    ScalabilityPlan,
    ServiceCost,
)


# --- Fixtures ---


def _make_service(name: str, purpose: str = "General purpose") -> AWSServiceDetail:
    """Helper to create a minimal AWSServiceDetail."""
    return AWSServiceDetail(
        name=name,
        purpose=purpose,
        why_selected="Best fit for requirements",
        alternatives_considered=["Alternative A"],
        configuration={},
    )


def _make_architecture(
    service_names: list[str],
    region: str = "ap-south-1",
    availability_zones: list[str] | None = None,
) -> AWSArchitecture:
    """Helper to create an AWSArchitecture with given services."""
    services = [_make_service(name) for name in service_names]
    connections = []
    if len(services) > 1:
        connections = [
            Connection(
                source=services[0].name,
                target=services[1].name,
                description="Data flow",
            )
        ]
    if availability_zones is None:
        availability_zones = ["ap-south-1a"]
    return AWSArchitecture(
        services=services,
        connections=connections,
        availability_zones=availability_zones,
        region=region,
    )


def _make_cost_estimate(monthly_total: float, service_names: list[str] | None = None) -> CostEstimate:
    """Helper to create a CostEstimate."""
    if service_names is None:
        service_names = ["EC2"]
    breakdown = [
        ServiceCost(
            service_name=name,
            monthly_cost=monthly_total / len(service_names),
            calculation_basis="Base estimate",
        )
        for name in service_names
    ]
    return CostEstimate(
        currency="INR",
        monthly_total=monthly_total,
        breakdown=breakdown,
    )


# --- Unit Tests ---


class TestScalabilityPlanStructure:
    """Tests verifying the plan has correct structure."""

    def test_returns_scalability_plan(self):
        """generate_plan returns a ScalabilityPlan instance."""
        arch = _make_architecture(["EC2", "RDS"])
        cost = _make_cost_estimate(5000.0, ["EC2", "RDS"])
        result = generate_plan(arch, cost)
        assert isinstance(result, ScalabilityPlan)

    def test_exactly_three_tiers(self):
        """Plan contains exactly three tiers."""
        arch = _make_architecture(["Lambda", "DynamoDB", "S3"])
        cost = _make_cost_estimate(3000.0, ["Lambda", "DynamoDB", "S3"])
        result = generate_plan(arch, cost)
        assert len(result.tiers) == 3

    def test_tier_names_correct(self):
        """Tiers are named Small Startup, Growing Startup, Enterprise in order."""
        arch = _make_architecture(["EC2", "RDS", "ElastiCache"])
        cost = _make_cost_estimate(10000.0, ["EC2", "RDS", "ElastiCache"])
        result = generate_plan(arch, cost)
        assert result.tiers[0].name == "Small Startup"
        assert result.tiers[1].name == "Growing Startup"
        assert result.tiers[2].name == "Enterprise"

    def test_all_tiers_have_nonempty_services_changes(self):
        """Each tier has at least one service change."""
        arch = _make_architecture(["EC2", "S3", "CloudFront"])
        cost = _make_cost_estimate(8000.0, ["EC2", "S3", "CloudFront"])
        result = generate_plan(arch, cost)
        for tier in result.tiers:
            assert len(tier.services_changes) > 0, f"Tier '{tier.name}' has empty services_changes"

    def test_strictly_increasing_costs(self):
        """estimated_monthly_cost is strictly increasing across tiers."""
        arch = _make_architecture(["ECS Fargate", "RDS", "S3", "CloudFront"])
        cost = _make_cost_estimate(15000.0, ["ECS Fargate", "RDS", "S3", "CloudFront"])
        result = generate_plan(arch, cost)
        assert result.tiers[0].estimated_monthly_cost < result.tiers[1].estimated_monthly_cost
        assert result.tiers[1].estimated_monthly_cost < result.tiers[2].estimated_monthly_cost


class TestScalabilityPlanCostScaling:
    """Tests verifying cost scaling behavior."""

    def test_small_startup_is_cheapest(self):
        """Small Startup tier should be the cheapest option."""
        arch = _make_architecture(["EC2", "RDS"])
        cost = _make_cost_estimate(10000.0, ["EC2", "RDS"])
        result = generate_plan(arch, cost)
        assert result.tiers[0].estimated_monthly_cost < result.tiers[1].estimated_monthly_cost

    def test_enterprise_is_most_expensive(self):
        """Enterprise tier should be the most expensive option."""
        arch = _make_architecture(["Lambda", "DynamoDB"])
        cost = _make_cost_estimate(5000.0, ["Lambda", "DynamoDB"])
        result = generate_plan(arch, cost)
        assert result.tiers[2].estimated_monthly_cost > result.tiers[1].estimated_monthly_cost

    def test_costs_positive(self):
        """All tier costs should be positive."""
        arch = _make_architecture(["S3"])
        cost = _make_cost_estimate(1000.0, ["S3"])
        result = generate_plan(arch, cost)
        for tier in result.tiers:
            assert tier.estimated_monthly_cost > 0

    def test_zero_cost_estimate_still_produces_increasing_costs(self):
        """Even with zero monthly_total, costs are strictly increasing."""
        arch = _make_architecture(["EC2"])
        cost = _make_cost_estimate(0.0, ["EC2"])
        result = generate_plan(arch, cost)
        assert result.tiers[0].estimated_monthly_cost < result.tiers[1].estimated_monthly_cost
        assert result.tiers[1].estimated_monthly_cost < result.tiers[2].estimated_monthly_cost

    def test_very_small_cost_still_produces_valid_plan(self):
        """Very small monthly_total still produces valid plan with increasing costs."""
        arch = _make_architecture(["Lambda"])
        cost = _make_cost_estimate(10.0, ["Lambda"])
        result = generate_plan(arch, cost)
        assert result.tiers[0].estimated_monthly_cost < result.tiers[1].estimated_monthly_cost
        assert result.tiers[1].estimated_monthly_cost < result.tiers[2].estimated_monthly_cost


class TestScalabilityPlanServiceChanges:
    """Tests verifying service-specific recommendations appear."""

    def test_ec2_architecture_has_relevant_changes(self):
        """EC2-based architecture gets compute-related scaling recommendations."""
        arch = _make_architecture(["EC2", "RDS", "S3"])
        cost = _make_cost_estimate(10000.0, ["EC2", "RDS", "S3"])
        result = generate_plan(arch, cost)

        # Growing tier should mention multi-AZ or auto-scaling
        growing_changes = " ".join(result.tiers[1].services_changes).lower()
        assert "multi-az" in growing_changes or "auto-scaling" in growing_changes or "scale" in growing_changes

    def test_lambda_architecture_has_relevant_changes(self):
        """Lambda-based architecture gets serverless scaling recommendations."""
        arch = _make_architecture(["Lambda", "API Gateway", "DynamoDB"])
        cost = _make_cost_estimate(5000.0, ["Lambda", "API Gateway", "DynamoDB"])
        result = generate_plan(arch, cost)

        # Small tier should mention Lambda-specific configurations
        small_changes = " ".join(result.tiers[0].services_changes).lower()
        assert "lambda" in small_changes or "memory" in small_changes

    def test_enterprise_tier_mentions_multi_region_or_disaster_recovery(self):
        """Enterprise tier should include multi-region or DR recommendations."""
        arch = _make_architecture(["EC2", "RDS", "S3", "CloudFront"])
        cost = _make_cost_estimate(20000.0, ["EC2", "RDS", "S3", "CloudFront"])
        result = generate_plan(arch, cost)

        enterprise_changes = " ".join(result.tiers[2].services_changes).lower()
        assert "multi-region" in enterprise_changes or "disaster recovery" in enterprise_changes or "global" in enterprise_changes

    def test_minimal_architecture_still_produces_changes(self):
        """Architecture with unfamiliar services still produces non-empty changes."""
        arch = _make_architecture(["CustomService"])
        cost = _make_cost_estimate(3000.0, ["CustomService"])
        result = generate_plan(arch, cost)
        for tier in result.tiers:
            assert len(tier.services_changes) > 0

    def test_services_changes_are_strings(self):
        """All service changes are non-empty strings."""
        arch = _make_architecture(["EC2", "Lambda", "S3", "RDS", "ElastiCache"])
        cost = _make_cost_estimate(12000.0, ["EC2", "Lambda", "S3", "RDS", "ElastiCache"])
        result = generate_plan(arch, cost)
        for tier in result.tiers:
            for change in tier.services_changes:
                assert isinstance(change, str)
                assert len(change) > 0
