"""Tests for the Cost Estimator module."""

import pytest

from cloud_pilot_ai.generators.cost_estimator import (
    _build_calculation_basis,
    _compute_traffic_multiplier,
    _lookup_base_cost,
    estimate_costs,
)
from cloud_pilot_ai.models.models import AWSServiceDetail, CostEstimate, ServiceCost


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


# --- Unit tests for estimate_costs ---


class TestEstimateCosts:
    """Tests for the main estimate_costs function."""

    def test_currency_is_always_inr(self):
        """Cost estimate currency should always be INR."""
        services = [_make_service("Lambda")]
        result = estimate_costs(services, {})
        assert result.currency == "INR"

    def test_empty_services_returns_zero_total(self):
        """No services means zero total cost."""
        result = estimate_costs([], {})
        assert result.currency == "INR"
        assert result.monthly_total == 0.0
        assert result.breakdown == []

    def test_one_service_one_breakdown_entry(self):
        """Each service gets exactly one breakdown entry."""
        services = [_make_service("S3")]
        result = estimate_costs(services, {})
        assert len(result.breakdown) == 1
        assert result.breakdown[0].service_name == "S3"

    def test_multiple_services_one_entry_each(self):
        """Multiple services each get exactly one breakdown entry."""
        services = [
            _make_service("Lambda"),
            _make_service("DynamoDB"),
            _make_service("S3"),
            _make_service("API Gateway"),
        ]
        result = estimate_costs(services, {})
        assert len(result.breakdown) == 4
        service_names = [sc.service_name for sc in result.breakdown]
        assert service_names == ["Lambda", "DynamoDB", "S3", "API Gateway"]

    def test_all_costs_are_positive(self):
        """Every service cost should be positive."""
        services = [
            _make_service("Lambda"),
            _make_service("EC2"),
            _make_service("RDS"),
            _make_service("CloudFront"),
        ]
        result = estimate_costs(services, {"requests_per_day": 5000})
        for sc in result.breakdown:
            assert sc.monthly_cost > 0

    def test_monthly_total_equals_sum_of_breakdown(self):
        """Monthly total should equal the sum of all breakdown costs."""
        services = [
            _make_service("Lambda"),
            _make_service("S3"),
            _make_service("RDS"),
        ]
        result = estimate_costs(services, {"storage_gb": 50})
        expected_total = round(sum(sc.monthly_cost for sc in result.breakdown), 2)
        assert result.monthly_total == expected_total

    def test_calculation_basis_is_non_empty(self):
        """Every service cost should have a non-empty calculation_basis."""
        services = [_make_service("Lambda"), _make_service("S3")]
        result = estimate_costs(services, {"requests_per_day": 1000})
        for sc in result.breakdown:
            assert sc.calculation_basis
            assert len(sc.calculation_basis) > 0

    def test_calculation_basis_references_traffic(self):
        """When traffic data is provided, calculation_basis should reference it."""
        services = [_make_service("Lambda")]
        traffic = {"requests_per_day": 10000}
        result = estimate_costs(services, traffic)
        assert "10000" in result.breakdown[0].calculation_basis

    def test_traffic_affects_cost(self):
        """Higher traffic should result in higher costs for compute services."""
        services = [_make_service("Lambda")]
        low_traffic = {"requests_per_day": 100}
        high_traffic = {"requests_per_day": 200000}
        result_low = estimate_costs(services, low_traffic)
        result_high = estimate_costs(services, high_traffic)
        assert result_high.breakdown[0].monthly_cost > result_low.breakdown[0].monthly_cost

    def test_unknown_service_gets_default_cost(self):
        """An unknown service should still get a positive cost."""
        services = [_make_service("MyCustomService")]
        result = estimate_costs(services, {})
        assert len(result.breakdown) == 1
        assert result.breakdown[0].monthly_cost > 0

    def test_result_is_valid_pydantic_model(self):
        """The returned CostEstimate should be a valid Pydantic model."""
        services = [_make_service("EC2"), _make_service("RDS")]
        result = estimate_costs(services, {"monthly_users": 5000})
        assert isinstance(result, CostEstimate)
        assert all(isinstance(sc, ServiceCost) for sc in result.breakdown)

    def test_aws_prefixed_service_names(self):
        """Services with 'Amazon' or 'AWS' prefixes are recognized."""
        services = [
            _make_service("Amazon S3"),
            _make_service("AWS Lambda"),
            _make_service("Amazon DynamoDB"),
        ]
        result = estimate_costs(services, {})
        # Should all map to known services (not default cost)
        for sc in result.breakdown:
            assert sc.monthly_cost > 0


# --- Unit tests for helper functions ---


class TestLookupBaseCost:
    """Tests for the _lookup_base_cost helper."""

    def test_known_service_exact_match(self):
        assert _lookup_base_cost("lambda") == 5.0
        assert _lookup_base_cost("ec2") == 30.0
        assert _lookup_base_cost("rds") == 50.0

    def test_case_insensitive(self):
        assert _lookup_base_cost("Lambda") == 5.0
        assert _lookup_base_cost("LAMBDA") == 5.0
        assert _lookup_base_cost("EC2") == 30.0

    def test_aws_prefix_stripped(self):
        assert _lookup_base_cost("AWS Lambda") == 5.0
        assert _lookup_base_cost("Amazon S3") == 5.0

    def test_unknown_service_returns_default(self):
        result = _lookup_base_cost("SomeUnknownService")
        assert result == 10.0  # default


class TestComputeTrafficMultiplier:
    """Tests for the _compute_traffic_multiplier helper."""

    def test_no_traffic_returns_one(self):
        assert _compute_traffic_multiplier("Lambda", {}) == 1.0

    def test_high_requests_increases_multiplier(self):
        multiplier = _compute_traffic_multiplier(
            "Lambda", {"requests_per_day": 200000}
        )
        assert multiplier > 1.0

    def test_high_storage_increases_multiplier_for_storage_service(self):
        multiplier = _compute_traffic_multiplier("S3", {"storage_gb": 500})
        assert multiplier > 1.0

    def test_storage_does_not_affect_compute_only_service(self):
        """Storage traffic shouldn't increase multiplier for pure compute services."""
        multiplier = _compute_traffic_multiplier("Lambda", {"storage_gb": 500})
        assert multiplier == 1.0


class TestBuildCalculationBasis:
    """Tests for the _build_calculation_basis helper."""

    def test_no_relevant_traffic_shows_base_cost(self):
        result = _build_calculation_basis("CloudWatch", {}, 1.0)
        assert "Base cost estimate" in result

    def test_relevant_traffic_included(self):
        result = _build_calculation_basis(
            "Lambda", {"requests_per_day": 5000}, 1.2
        )
        assert "5000" in result
        assert "requests/day" in result
