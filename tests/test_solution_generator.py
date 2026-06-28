"""Unit tests for the SolutionGenerator orchestrator component."""

import pytest

from cloud_pilot_ai.components.solution_generator import SolutionGenerator
from cloud_pilot_ai.models.models import (
    CompleteSolution,
    GatheredRequirements,
    ProjectProfile,
    ProjectType,
    ValidatedRequirements,
)


@pytest.fixture
def generator():
    """Create a SolutionGenerator instance."""
    return SolutionGenerator()


@pytest.fixture
def minimal_validated():
    """Create minimal ValidatedRequirements with only required fields."""
    return ValidatedRequirements(
        profile=ProjectProfile(),
        requirements=GatheredRequirements(),
        confirmed=True,
    )


@pytest.fixture
def full_validated():
    """Create fully populated ValidatedRequirements."""
    return ValidatedRequirements(
        profile=ProjectProfile(
            project_name="ShopEasy",
            project_goal="Build an e-commerce platform for local artisans",
            project_type=ProjectType.web_app,
            target_users="Small business owners and consumers in India",
            expected_traffic="10,000 monthly active users",
            budget="₹50,000/month",
            timeline="3 months",
            existing_technology=["React", "Node.js"],
            user_proposed_solution=None,
        ),
        requirements=GatheredRequirements(
            expected_users="10,000 monthly active users",
            monthly_budget="₹50,000",
            region="ap-south-1",
            performance_requirements="Page load under 2 seconds",
            processing_mode="real-time",
            authentication="Email and Google OAuth",
            payment_integration=True,
            file_uploads=True,
            notifications=["email", "push"],
            database_preference="postgres",
            data_sensitivity="medium",
            compliance=["DPDP"],
            high_availability=True,
            disaster_recovery="RPO 1 hour, RTO 4 hours",
        ),
        confirmed=True,
    )


class TestSolutionGeneratorOutput:
    """Tests verifying that generate returns a CompleteSolution with all non-null required fields."""

    def test_returns_complete_solution_type(self, generator, minimal_validated):
        """Generate returns a CompleteSolution instance."""
        result = generator.generate(minimal_validated)
        assert isinstance(result, CompleteSolution)

    def test_all_required_fields_non_null_minimal(self, generator, minimal_validated):
        """All required fields are non-null even with minimal input."""
        result = generator.generate(minimal_validated)
        assert result.project_summary is not None and result.project_summary != ""
        assert result.architecture is not None
        assert result.services is not None and len(result.services) > 0
        assert result.diagram_mermaid is not None and result.diagram_mermaid != ""
        assert result.diagram_ascii is not None and result.diagram_ascii != ""
        assert result.data_flow is not None and result.data_flow != ""
        assert result.cost_estimate is not None
        assert result.security is not None
        assert result.scalability is not None
        assert result.deployment is not None
        assert result.terraform is not None and result.terraform != ""

    def test_all_required_fields_non_null_full(self, generator, full_validated):
        """All required fields are non-null with full input."""
        result = generator.generate(full_validated)
        assert result.project_summary is not None and result.project_summary != ""
        assert result.architecture is not None
        assert result.services is not None and len(result.services) > 0
        assert result.diagram_mermaid is not None and result.diagram_mermaid != ""
        assert result.diagram_ascii is not None and result.diagram_ascii != ""
        assert result.data_flow is not None and result.data_flow != ""
        assert result.cost_estimate is not None
        assert result.security is not None
        assert result.scalability is not None
        assert result.deployment is not None
        assert result.terraform is not None and result.terraform != ""


class TestServiceJustification:
    """Tests verifying that services have why_selected and alternatives."""

    def test_services_have_why_selected(self, generator, minimal_validated):
        """Every service has a non-empty why_selected field."""
        result = generator.generate(minimal_validated)
        for service in result.services:
            assert service.why_selected, f"Service {service.name} has empty why_selected"
            assert len(service.why_selected) > 0

    def test_services_have_alternatives(self, generator, minimal_validated):
        """Every service has at least one alternative_considered."""
        result = generator.generate(minimal_validated)
        for service in result.services:
            assert len(service.alternatives_considered) >= 1, (
                f"Service {service.name} has no alternatives_considered"
            )

    def test_services_have_purpose(self, generator, full_validated):
        """Every service has a non-empty purpose field."""
        result = generator.generate(full_validated)
        for service in result.services:
            assert service.purpose, f"Service {service.name} has empty purpose"


class TestMinimalInput:
    """Tests with minimal ValidatedRequirements (all optional fields None)."""

    def test_generates_with_no_project_type(self, generator):
        """Generates a solution even when project_type is None (defaults to web_app)."""
        validated = ValidatedRequirements(
            profile=ProjectProfile(project_name="Unknown Project"),
            requirements=GatheredRequirements(),
            confirmed=True,
        )
        result = generator.generate(validated)
        assert isinstance(result, CompleteSolution)
        assert len(result.services) > 0

    def test_generates_with_empty_profile(self, generator):
        """Generates a solution even with completely empty profile."""
        validated = ValidatedRequirements(
            profile=ProjectProfile(),
            requirements=GatheredRequirements(),
            confirmed=True,
        )
        result = generator.generate(validated)
        assert isinstance(result, CompleteSolution)
        assert result.project_summary != ""

    def test_architecture_has_region(self, generator, minimal_validated):
        """Architecture has a valid region even with no region in requirements."""
        result = generator.generate(minimal_validated)
        assert result.architecture.region == "ap-south-1"

    def test_architecture_has_availability_zones(self, generator, minimal_validated):
        """Architecture has at least one availability zone."""
        result = generator.generate(minimal_validated)
        assert len(result.architecture.availability_zones) >= 1


class TestFullInput:
    """Tests with fully populated ValidatedRequirements."""

    def test_project_summary_includes_name(self, generator, full_validated):
        """Project summary references the project name."""
        result = generator.generate(full_validated)
        assert "ShopEasy" in result.project_summary

    def test_high_availability_multi_az(self, generator, full_validated):
        """High availability requirement results in multi-AZ architecture."""
        result = generator.generate(full_validated)
        assert len(result.architecture.availability_zones) >= 3

    def test_cost_estimate_in_inr(self, generator, full_validated):
        """Cost estimate uses INR currency."""
        result = generator.generate(full_validated)
        assert result.cost_estimate.currency == "INR"

    def test_cost_estimate_has_breakdown(self, generator, full_validated):
        """Cost estimate has per-service breakdown."""
        result = generator.generate(full_validated)
        assert len(result.cost_estimate.breakdown) > 0
        for cost in result.cost_estimate.breakdown:
            assert cost.monthly_cost > 0

    def test_security_includes_dpdp_for_indian_region(self, generator, full_validated):
        """Security includes DPDP compliance for ap-south-1 region."""
        result = generator.generate(full_validated)
        assert result.security.dpdp_compliance is not None
        assert len(result.security.dpdp_compliance) > 0

    def test_scalability_has_three_tiers(self, generator, full_validated):
        """Scalability plan has exactly three tiers with increasing costs."""
        result = generator.generate(full_validated)
        assert len(result.scalability.tiers) == 3
        assert result.scalability.tiers[0].name == "Small Startup"
        assert result.scalability.tiers[1].name == "Growing Startup"
        assert result.scalability.tiers[2].name == "Enterprise"
        # Costs are strictly increasing
        costs = [t.estimated_monthly_cost for t in result.scalability.tiers]
        assert costs[0] < costs[1] < costs[2]

    def test_terraform_has_provider_block(self, generator, full_validated):
        """Terraform template includes AWS provider block."""
        result = generator.generate(full_validated)
        assert 'provider "aws"' in result.terraform

    def test_deployment_steps_ordered(self, generator, full_validated):
        """Deployment plan has ordered steps."""
        result = generator.generate(full_validated)
        assert len(result.deployment.steps) > 0
        orders = [s.order for s in result.deployment.steps]
        assert orders == sorted(orders)


class TestBetterSolution:
    """Tests for the better_solution evaluation logic."""

    def test_better_solution_set_when_user_proposes_ec2(self, generator):
        """Recommends better solution when user proposes self-managed EC2."""
        validated = ValidatedRequirements(
            profile=ProjectProfile(
                project_name="MyApp",
                project_type=ProjectType.web_app,
                user_proposed_solution="I plan to use EC2 instances with nginx and self-managed postgres database",
            ),
            requirements=GatheredRequirements(),
            confirmed=True,
        )
        result = generator.generate(validated)
        assert result.better_solution is not None
        assert len(result.better_solution) > 0

    def test_better_solution_none_when_no_proposal(self, generator, minimal_validated):
        """better_solution is None when user has no proposed solution."""
        result = generator.generate(minimal_validated)
        assert result.better_solution is None

    def test_better_solution_none_when_proposal_is_optimal(self, generator):
        """better_solution is None when user proposal uses managed services."""
        validated = ValidatedRequirements(
            profile=ProjectProfile(
                project_name="MyApp",
                project_type=ProjectType.web_app,
                user_proposed_solution="Using ALB with ECS Fargate and RDS Aurora for the database",
            ),
            requirements=GatheredRequirements(),
            confirmed=True,
        )
        result = generator.generate(validated)
        assert result.better_solution is None


class TestProjectTypes:
    """Tests verifying solution generation works for all project types."""

    @pytest.mark.parametrize("project_type", list(ProjectType))
    def test_generates_for_all_project_types(self, generator, project_type):
        """Solution is generated successfully for every project type."""
        validated = ValidatedRequirements(
            profile=ProjectProfile(
                project_name="Test Project",
                project_type=project_type,
            ),
            requirements=GatheredRequirements(),
            confirmed=True,
        )
        result = generator.generate(validated)
        assert isinstance(result, CompleteSolution)
        assert len(result.services) > 0
        assert result.project_summary != ""
        # Every service has justification
        for service in result.services:
            assert service.why_selected
            assert len(service.alternatives_considered) >= 1
