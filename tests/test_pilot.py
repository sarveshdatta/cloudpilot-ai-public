"""Unit tests for the CloudPilotAI main workflow orchestrator."""

import pytest

from cloud_pilot_ai.models.models import (
    CompleteSolution,
    GatheredRequirements,
    ProjectProfile,
    ProjectType,
    Question,
    ValidationSummary,
)
from cloud_pilot_ai.pilot import CloudPilotAI, WorkflowPhase


@pytest.fixture
def pilot():
    """Fresh CloudPilotAI instance."""
    return CloudPilotAI()


@pytest.fixture
def sample_description():
    """A realistic project description with multiple extractable attributes."""
    return (
        "I'm building a web application called 'ShopEasy' that aims to "
        "create an online marketplace for small businesses. Target users are "
        "small business owners. We expect 10000 users/month. Budget is $500/month. "
        "Timeline is 3 months. We're using React and Node.js."
    )


@pytest.fixture
def sample_answers():
    """Sample answers to follow-up questions."""
    return {
        "region": "ap-south-1",
        "database_preference": "PostgreSQL",
        "authentication": "OAuth2 with social login",
        "payment_integration": "yes",
        "file_uploads": "yes",
        "notifications": "email, push",
        "data_sensitivity": "medium",
        "high_availability": "yes",
        "disaster_recovery": "Multi-AZ failover",
        "compliance": "DPDP",
        "expected_users": "10000 monthly active users",
        "monthly_budget": "$500/month",
    }


class TestWorkflowPhases:
    """Test workflow phase transitions."""

    def test_initial_phase_is_analyzing(self, pilot):
        assert pilot.phase == WorkflowPhase.ANALYZING

    def test_analyze_transitions_to_gathering(self, pilot, sample_description):
        pilot.analyze(sample_description)
        assert pilot.phase == WorkflowPhase.GATHERING

    def test_provide_answers_transitions_to_validating(
        self, pilot, sample_description, sample_answers
    ):
        pilot.analyze(sample_description)
        pilot.get_questions()
        pilot.provide_answers(sample_answers)
        assert pilot.phase == WorkflowPhase.VALIDATING

    def test_confirm_transitions_to_generating(
        self, pilot, sample_description, sample_answers
    ):
        pilot.analyze(sample_description)
        pilot.get_questions()
        pilot.provide_answers(sample_answers)
        pilot.get_summary()
        pilot.confirm()
        assert pilot.phase == WorkflowPhase.GENERATING

    def test_generate_transitions_to_completed(
        self, pilot, sample_description, sample_answers
    ):
        pilot.analyze(sample_description)
        pilot.get_questions()
        pilot.provide_answers(sample_answers)
        pilot.get_summary()
        pilot.confirm()
        pilot.generate_solution()
        assert pilot.phase == WorkflowPhase.COMPLETED


class TestAnalyze:
    """Test analyze() method."""

    def test_returns_project_profile(self, pilot, sample_description):
        result = pilot.analyze(sample_description)
        assert isinstance(result, ProjectProfile)

    def test_extracts_project_name(self, pilot):
        result = pilot.analyze("Building a project called 'MyApp' for developers.")
        assert result.project_name == "MyApp"

    def test_extracts_project_type(self, pilot, sample_description):
        result = pilot.analyze(sample_description)
        assert result.project_type == ProjectType.web_app

    def test_sets_profile_property(self, pilot, sample_description):
        pilot.analyze(sample_description)
        assert pilot.profile is not None
        assert pilot.profile.project_type == ProjectType.web_app

    def test_raises_on_empty_description(self, pilot):
        with pytest.raises(ValueError, match="cannot be empty"):
            pilot.analyze("")

    def test_raises_on_blank_description(self, pilot):
        with pytest.raises(ValueError, match="cannot be empty"):
            pilot.analyze("   ")

    def test_re_analyze_resets_downstream_state(self, pilot, sample_description, sample_answers):
        pilot.analyze(sample_description)
        pilot.get_questions()
        pilot.provide_answers(sample_answers)
        pilot.get_summary()

        # Re-analyze should reset everything
        pilot.analyze("A new mobile backend project for fitness tracking.")
        assert pilot.questions is None
        assert pilot.requirements is None
        assert pilot.summary is None
        assert pilot.solution is None


class TestGetQuestions:
    """Test get_questions() method."""

    def test_returns_list_of_questions(self, pilot, sample_description):
        pilot.analyze(sample_description)
        result = pilot.get_questions()
        assert isinstance(result, list)
        assert all(isinstance(q, Question) for q in result)

    def test_questions_sorted_by_priority(self, pilot, sample_description):
        pilot.analyze(sample_description)
        questions = pilot.get_questions()
        priority_order = {"high": 0, "medium": 1, "low": 2}
        for i in range(len(questions) - 1):
            assert priority_order[questions[i].priority] <= priority_order[questions[i + 1].priority]

    def test_raises_before_analyze(self, pilot):
        with pytest.raises(ValueError, match="not been analyzed"):
            pilot.get_questions()

    def test_sets_questions_property(self, pilot, sample_description):
        pilot.analyze(sample_description)
        pilot.get_questions()
        assert pilot.questions is not None
        assert len(pilot.questions) > 0


class TestProvideAnswers:
    """Test provide_answers() method."""

    def test_returns_gathered_requirements(self, pilot, sample_description, sample_answers):
        pilot.analyze(sample_description)
        pilot.get_questions()
        result = pilot.provide_answers(sample_answers)
        assert isinstance(result, GatheredRequirements)

    def test_maps_string_answers(self, pilot, sample_description):
        pilot.analyze(sample_description)
        pilot.get_questions()
        result = pilot.provide_answers({"region": "ap-south-1"})
        assert result.region == "ap-south-1"

    def test_maps_boolean_answers(self, pilot, sample_description):
        pilot.analyze(sample_description)
        pilot.get_questions()
        result = pilot.provide_answers({"payment_integration": "yes", "file_uploads": "no"})
        assert result.payment_integration is True
        assert result.file_uploads is False

    def test_maps_list_answers(self, pilot, sample_description):
        pilot.analyze(sample_description)
        pilot.get_questions()
        result = pilot.provide_answers({"notifications": "email, sms, push"})
        assert result.notifications == ["email", "sms", "push"]

    def test_maps_processing_mode(self, pilot, sample_description):
        pilot.analyze(sample_description)
        pilot.get_questions()
        result = pilot.provide_answers({"processing_mode": "real-time"})
        assert result.processing_mode == "real-time"

    def test_maps_data_sensitivity(self, pilot, sample_description):
        pilot.analyze(sample_description)
        pilot.get_questions()
        result = pilot.provide_answers({"data_sensitivity": "high"})
        assert result.data_sensitivity == "high"

    def test_ignores_empty_answers(self, pilot, sample_description):
        pilot.analyze(sample_description)
        pilot.get_questions()
        result = pilot.provide_answers({"region": "", "database_preference": "  "})
        assert result.region is None
        assert result.database_preference is None

    def test_raises_before_get_questions(self, pilot, sample_description):
        pilot.analyze(sample_description)
        with pytest.raises(ValueError, match="questions have not been generated"):
            pilot.provide_answers({"region": "us-east-1"})

    def test_sets_requirements_property(self, pilot, sample_description, sample_answers):
        pilot.analyze(sample_description)
        pilot.get_questions()
        pilot.provide_answers(sample_answers)
        assert pilot.requirements is not None


class TestGetSummary:
    """Test get_summary() method."""

    def test_returns_validation_summary(self, pilot, sample_description, sample_answers):
        pilot.analyze(sample_description)
        pilot.get_questions()
        pilot.provide_answers(sample_answers)
        result = pilot.get_summary()
        assert isinstance(result, ValidationSummary)

    def test_summary_not_confirmed(self, pilot, sample_description, sample_answers):
        pilot.analyze(sample_description)
        pilot.get_questions()
        pilot.provide_answers(sample_answers)
        result = pilot.get_summary()
        assert result.confirmed is False

    def test_raises_before_analyze(self, pilot):
        with pytest.raises(ValueError, match="not been analyzed"):
            pilot.get_summary()

    def test_raises_before_provide_answers(self, pilot, sample_description):
        pilot.analyze(sample_description)
        pilot.get_questions()
        with pytest.raises(ValueError, match="requirements have not been gathered"):
            pilot.get_summary()


class TestApplyCorrections:
    """Test apply_corrections() method."""

    def test_returns_updated_summary(self, pilot, sample_description, sample_answers):
        pilot.analyze(sample_description)
        pilot.get_questions()
        pilot.provide_answers(sample_answers)
        pilot.get_summary()
        result = pilot.apply_corrections({"region": "us-east-1"})
        assert isinstance(result, ValidationSummary)
        assert result.confirmed is False

    def test_corrections_reflected_in_summary(self, pilot, sample_description, sample_answers):
        pilot.analyze(sample_description)
        pilot.get_questions()
        pilot.provide_answers(sample_answers)
        pilot.get_summary()
        result = pilot.apply_corrections({"region": "eu-west-1"})
        # Find the region in the updated summary
        all_values = []
        for section in result.sections:
            all_values.extend(section.items.values())
        assert "eu-west-1" in all_values

    def test_multiple_corrections(self, pilot, sample_description, sample_answers):
        pilot.analyze(sample_description)
        pilot.get_questions()
        pilot.provide_answers(sample_answers)
        pilot.get_summary()
        # First correction
        pilot.apply_corrections({"region": "us-west-2"})
        # Second correction
        result = pilot.apply_corrections({"database_preference": "MongoDB"})
        assert result.corrections is not None
        assert len(result.corrections) >= 2

    def test_raises_before_get_summary(self, pilot, sample_description, sample_answers):
        pilot.analyze(sample_description)
        pilot.get_questions()
        pilot.provide_answers(sample_answers)
        with pytest.raises(ValueError, match="summary has not been created"):
            pilot.apply_corrections({"region": "us-east-1"})


class TestConfirm:
    """Test confirm() method."""

    def test_returns_confirmed_summary(self, pilot, sample_description, sample_answers):
        pilot.analyze(sample_description)
        pilot.get_questions()
        pilot.provide_answers(sample_answers)
        pilot.get_summary()
        result = pilot.confirm()
        assert result.confirmed is True

    def test_raises_before_get_summary(self, pilot, sample_description, sample_answers):
        pilot.analyze(sample_description)
        pilot.get_questions()
        pilot.provide_answers(sample_answers)
        with pytest.raises(ValueError, match="summary has not been created"):
            pilot.confirm()


class TestGenerateSolution:
    """Test generate_solution() method."""

    def test_returns_complete_solution(self, pilot, sample_description, sample_answers):
        pilot.analyze(sample_description)
        pilot.get_questions()
        pilot.provide_answers(sample_answers)
        pilot.get_summary()
        pilot.confirm()
        result = pilot.generate_solution()
        assert isinstance(result, CompleteSolution)

    def test_all_sections_non_null(self, pilot, sample_description, sample_answers):
        pilot.analyze(sample_description)
        pilot.get_questions()
        pilot.provide_answers(sample_answers)
        pilot.get_summary()
        pilot.confirm()
        result = pilot.generate_solution()
        assert result.project_summary is not None
        assert result.architecture is not None
        assert result.services is not None
        assert result.diagram_mermaid is not None
        assert result.diagram_ascii is not None
        assert result.data_flow is not None
        assert result.cost_estimate is not None
        assert result.security is not None
        assert result.scalability is not None
        assert result.deployment is not None
        assert result.terraform is not None

    def test_sets_solution_property(self, pilot, sample_description, sample_answers):
        pilot.analyze(sample_description)
        pilot.get_questions()
        pilot.provide_answers(sample_answers)
        pilot.get_summary()
        pilot.confirm()
        pilot.generate_solution()
        assert pilot.solution is not None

    def test_raises_before_confirm(self, pilot, sample_description, sample_answers):
        """Calling generate before confirm should raise ValueError."""
        pilot.analyze(sample_description)
        pilot.get_questions()
        pilot.provide_answers(sample_answers)
        pilot.get_summary()
        # Don't confirm
        with pytest.raises(ValueError, match="not been confirmed"):
            pilot.generate_solution()

    def test_raises_before_summary(self, pilot, sample_description, sample_answers):
        pilot.analyze(sample_description)
        pilot.get_questions()
        pilot.provide_answers(sample_answers)
        with pytest.raises(ValueError, match="summary has not been created"):
            pilot.generate_solution()


class TestEndToEndWorkflow:
    """Integration tests for the full workflow."""

    def test_full_workflow(self, pilot, sample_description, sample_answers):
        """End-to-end: analyze → questions → answers → summary → confirm → generate."""
        # Step 1: Analyze
        profile = pilot.analyze(sample_description)
        assert profile.project_type == ProjectType.web_app

        # Step 2: Questions
        questions = pilot.get_questions()
        assert len(questions) > 0

        # Step 2b: Answers
        requirements = pilot.provide_answers(sample_answers)
        assert requirements.region == "ap-south-1"

        # Step 3: Summary
        summary = pilot.get_summary()
        assert summary.confirmed is False

        # Step 3c: Confirm
        confirmed = pilot.confirm()
        assert confirmed.confirmed is True

        # Step 4: Generate
        solution = pilot.generate_solution()
        assert solution.project_summary is not None
        assert len(solution.services) > 0
        assert solution.cost_estimate.currency == "INR"

    def test_workflow_with_corrections(self, pilot, sample_description, sample_answers):
        """Test corrections flow: apply corrections, re-confirm, then generate."""
        pilot.analyze(sample_description)
        pilot.get_questions()
        pilot.provide_answers(sample_answers)
        pilot.get_summary()

        # Apply corrections
        corrected = pilot.apply_corrections({"region": "us-east-1"})
        assert corrected.confirmed is False

        # Confirm after corrections
        confirmed = pilot.confirm()
        assert confirmed.confirmed is True
        assert confirmed.corrections is not None

        # Generate solution
        solution = pilot.generate_solution()
        assert solution is not None

    def test_workflow_with_mobile_backend(self, pilot):
        """Test workflow with a different project type."""
        description = (
            "I'm building a mobile backend for a fitness tracking app. "
            "Target users are fitness enthusiasts. "
            "Budget is $200/month. Timeline is 2 months."
        )
        profile = pilot.analyze(description)
        assert profile.project_type == ProjectType.mobile_backend

        questions = pilot.get_questions()
        assert len(questions) > 0

        answers = {
            "region": "ap-south-1",
            "database_preference": "DynamoDB",
            "authentication": "Cognito",
            "expected_users": "5000",
            "monthly_budget": "$200",
            "data_sensitivity": "medium",
            "high_availability": "no",
        }
        pilot.provide_answers(answers)
        pilot.get_summary()
        pilot.confirm()
        solution = pilot.generate_solution()
        assert solution is not None
        assert len(solution.services) > 0
