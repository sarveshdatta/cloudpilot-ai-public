"""Tests for the Deployment Planner module."""

import pytest

from cloud_pilot_ai.generators.deployment_planner import generate_plan
from cloud_pilot_ai.models.models import (
    AWSArchitecture,
    AWSServiceDetail,
    Connection,
    DeploymentPlan,
    DeploymentStep,
)


# --- Helpers ---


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
    connections: list[tuple[str, str, str]] | None = None,
    region: str = "ap-south-1",
    availability_zones: list[str] | None = None,
) -> AWSArchitecture:
    """Helper to create an AWSArchitecture with given services and connections.

    Args:
        service_names: Names of services in the architecture.
        connections: List of (source, target, description) tuples.
        region: AWS region.
        availability_zones: AZ list; defaults to ["ap-south-1a"].
    """
    services = [_make_service(name) for name in service_names]
    conn_list = []
    if connections:
        conn_list = [
            Connection(source=src, target=tgt, description=desc)
            for src, tgt, desc in connections
        ]
    if availability_zones is None:
        availability_zones = ["ap-south-1a"]
    return AWSArchitecture(
        services=services,
        connections=conn_list,
        availability_zones=availability_zones,
        region=region,
    )


# --- Unit Tests ---


class TestDeploymentPlanStructure:
    """Tests verifying the deployment plan has correct structure."""

    def test_returns_deployment_plan(self):
        """generate_plan returns a DeploymentPlan instance."""
        arch = _make_architecture(["EC2", "RDS"])
        result = generate_plan(arch)
        assert isinstance(result, DeploymentPlan)

    def test_one_step_per_service(self):
        """Plan contains exactly one step per service."""
        services = ["VPC", "EC2", "RDS", "S3"]
        arch = _make_architecture(services)
        result = generate_plan(arch)
        assert len(result.steps) == len(services)

    def test_steps_have_sequential_order(self):
        """Steps have sequential 1-based order numbers."""
        arch = _make_architecture(["VPC", "EC2", "Lambda"])
        result = generate_plan(arch)
        orders = [step.order for step in result.steps]
        assert orders == list(range(1, len(result.steps) + 1))

    def test_all_services_appear_in_plan(self):
        """Every service from the architecture appears in the plan."""
        services = ["VPC", "IAM", "EC2", "RDS", "CloudWatch"]
        arch = _make_architecture(services)
        result = generate_plan(arch)
        plan_services = {step.service for step in result.steps}
        assert plan_services == set(services)

    def test_empty_architecture_returns_empty_plan(self):
        """An architecture with no services returns a plan with no steps."""
        arch = _make_architecture([])
        result = generate_plan(arch)
        assert result.steps == []

    def test_single_service_has_no_dependencies(self):
        """A single-service architecture has a step with empty dependencies."""
        arch = _make_architecture(["Lambda"])
        result = generate_plan(arch)
        assert len(result.steps) == 1
        assert result.steps[0].dependencies == []

    def test_steps_have_nonempty_action(self):
        """Every step has a non-empty action string."""
        arch = _make_architecture(["VPC", "EC2", "S3", "CloudWatch"])
        result = generate_plan(arch)
        for step in result.steps:
            assert isinstance(step.action, str)
            assert len(step.action) > 0


class TestDeploymentPlanDependencyOrdering:
    """Tests verifying topological ordering of dependencies."""

    def test_dependency_appears_before_dependent(self):
        """A service's dependency appears at an earlier order position."""
        # RDS depends on VPC (connection: VPC -> RDS)
        arch = _make_architecture(
            ["RDS", "VPC"],
            connections=[("VPC", "RDS", "RDS runs inside VPC")],
        )
        result = generate_plan(arch)
        position = {step.service: step.order for step in result.steps}
        assert position["VPC"] < position["RDS"]

    def test_all_step_dependencies_appear_earlier(self):
        """For every step, all listed dependencies have earlier order positions."""
        arch = _make_architecture(
            ["VPC", "EC2", "RDS", "ALB", "CloudWatch"],
            connections=[
                ("VPC", "EC2", "EC2 in VPC"),
                ("VPC", "RDS", "RDS in VPC"),
                ("EC2", "ALB", "ALB routes to EC2"),
                ("EC2", "CloudWatch", "EC2 monitored"),
            ],
        )
        result = generate_plan(arch)
        position = {step.service: step.order for step in result.steps}
        for step in result.steps:
            for dep in step.dependencies:
                assert position[dep] < step.order, (
                    f"Dependency '{dep}' (order {position[dep]}) should appear before "
                    f"'{step.service}' (order {step.order})"
                )

    def test_chain_dependency_ordering(self):
        """A chain A → B → C is deployed in order A, B, C."""
        arch = _make_architecture(
            ["C", "A", "B"],
            connections=[
                ("A", "B", "B depends on A"),
                ("B", "C", "C depends on B"),
            ],
        )
        result = generate_plan(arch)
        position = {step.service: step.order for step in result.steps}
        assert position["A"] < position["B"] < position["C"]

    def test_diamond_dependency_ordering(self):
        """Diamond pattern: A → B, A → C, B → D, C → D."""
        arch = _make_architecture(
            ["D", "B", "C", "A"],
            connections=[
                ("A", "B", "B depends on A"),
                ("A", "C", "C depends on A"),
                ("B", "D", "D depends on B"),
                ("C", "D", "D depends on C"),
            ],
        )
        result = generate_plan(arch)
        position = {step.service: step.order for step in result.steps}
        assert position["A"] < position["B"]
        assert position["A"] < position["C"]
        assert position["B"] < position["D"]
        assert position["C"] < position["D"]


class TestDeploymentPlanLayerPriority:
    """Tests verifying layer-based priority ordering."""

    def test_vpc_deployed_before_compute(self):
        """VPC (layer 0) is deployed before EC2 (layer 3) even without explicit connection."""
        arch = _make_architecture(["EC2", "VPC"])
        result = generate_plan(arch)
        position = {step.service: step.order for step in result.steps}
        assert position["VPC"] < position["EC2"]

    def test_iam_deployed_before_lambda(self):
        """IAM (layer 0) is deployed before Lambda (layer 3) even without explicit connection."""
        arch = _make_architecture(["Lambda", "IAM"])
        result = generate_plan(arch)
        position = {step.service: step.order for step in result.steps}
        assert position["IAM"] < position["Lambda"]

    def test_data_stores_before_compute_without_connections(self):
        """Data stores (layer 2) are deployed before compute (layer 3) when no connections specified."""
        arch = _make_architecture(["EC2", "RDS", "VPC"])
        result = generate_plan(arch)
        position = {step.service: step.order for step in result.steps}
        assert position["VPC"] < position["RDS"]
        assert position["RDS"] < position["EC2"]

    def test_monitoring_deployed_last(self):
        """CloudWatch (layer 4) is deployed after compute services."""
        arch = _make_architecture(["CloudWatch", "EC2", "VPC"])
        result = generate_plan(arch)
        position = {step.service: step.order for step in result.steps}
        assert position["CloudWatch"] > position["EC2"]
        assert position["CloudWatch"] > position["VPC"]

    def test_foundational_services_come_first(self):
        """All layer-0 services appear before layer-3+ services."""
        arch = _make_architecture(
            ["Lambda", "VPC", "IAM", "EC2", "Security Groups"]
        )
        result = generate_plan(arch)
        position = {step.service: step.order for step in result.steps}
        foundational = ["VPC", "IAM", "Security Groups"]
        compute = ["Lambda", "EC2"]
        for f_svc in foundational:
            for c_svc in compute:
                assert position[f_svc] < position[c_svc], (
                    f"Foundational '{f_svc}' should deploy before compute '{c_svc}'"
                )


class TestDeploymentPlanDependencyLists:
    """Tests verifying dependency lists are correct."""

    def test_dependencies_only_contain_connected_services(self):
        """Dependencies list only contains services that are actual upstream dependencies."""
        arch = _make_architecture(
            ["VPC", "EC2", "S3"],
            connections=[("VPC", "EC2", "EC2 in VPC")],
        )
        result = generate_plan(arch)
        ec2_step = next(s for s in result.steps if s.service == "EC2")
        # EC2 depends on VPC, but not S3
        assert "VPC" in ec2_step.dependencies
        assert "S3" not in ec2_step.dependencies

    def test_service_with_no_upstream_has_empty_dependencies(self):
        """A service with no incoming connections has empty dependencies."""
        arch = _make_architecture(
            ["VPC", "EC2"],
            connections=[("VPC", "EC2", "EC2 in VPC")],
        )
        result = generate_plan(arch)
        vpc_step = next(s for s in result.steps if s.service == "VPC")
        assert vpc_step.dependencies == []

    def test_multiple_dependencies_all_listed(self):
        """A service depending on multiple others lists all of them."""
        arch = _make_architecture(
            ["VPC", "IAM", "EC2"],
            connections=[
                ("VPC", "EC2", "EC2 in VPC"),
                ("IAM", "EC2", "EC2 uses IAM role"),
            ],
        )
        result = generate_plan(arch)
        ec2_step = next(s for s in result.steps if s.service == "EC2")
        assert "VPC" in ec2_step.dependencies
        assert "IAM" in ec2_step.dependencies


class TestDeploymentPlanActions:
    """Tests verifying action descriptions are appropriate."""

    def test_vpc_action_mentions_configuration(self):
        """VPC step action mentions configuration."""
        arch = _make_architecture(["VPC"])
        result = generate_plan(arch)
        assert "VPC" in result.steps[0].action or "configure" in result.steps[0].action.lower()

    def test_iam_action_mentions_roles_or_policies(self):
        """IAM step action mentions roles or policies."""
        arch = _make_architecture(["IAM"])
        result = generate_plan(arch)
        action_lower = result.steps[0].action.lower()
        assert "role" in action_lower or "polic" in action_lower

    def test_unknown_service_gets_generic_action(self):
        """An unrecognized service gets a generic deploy action."""
        arch = _make_architecture(["CustomService"])
        result = generate_plan(arch)
        assert "CustomService" in result.steps[0].action
