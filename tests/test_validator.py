"""Unit tests for the Validator component."""

import pytest

from cloud_pilot_ai.components.validator import Validator
from cloud_pilot_ai.models.models import (
    GatheredRequirements,
    ProjectProfile,
    ProjectType,
    ValidationSummary,
)


@pytest.fixture
def validator():
    return Validator()


@pytest.fixture
def full_profile():
    return ProjectProfile(
        project_name="TestApp",
        project_goal="Build an e-commerce platform",
        project_type=ProjectType.web_app,
        target_users="Small businesses",
        expected_traffic="10000 requests/day",
        budget="$500/month",
        timeline="3 months",
        existing_technology=["Python", "React"],
        user_proposed_solution="Use Lambda and DynamoDB",
    )


@pytest.fixture
def full_requirements():
    return GatheredRequirements(
        expected_users="5000",
        monthly_budget="$500",
        region="ap-south-1",
        performance_requirements="Low latency",
        processing_mode="real-time",
        authentication="OAuth2",
        payment_integration=True,
        file_uploads=True,
        notifications=["email", "sms"],
        database_preference="PostgreSQL",
        data_sensitivity="high",
        compliance=["DPDP", "PCI-DSS"],
        high_availability=True,
        disaster_recovery="Multi-region failover",
    )


class TestCreateSummary:
    """Test create_summary method."""

    def test_returns_validation_summary(self, validator, full_profile, full_requirements):
        result = validator.create_summary(full_profile, full_requirements)
        assert isinstance(result, ValidationSummary)

    def test_summary_not_confirmed_by_default(self, validator, full_profile, full_requirements):
        result = validator.create_summary(full_profile, full_requirements)
        assert result.confirmed is False

    def test_summary_has_no_corrections_initially(self, validator, full_profile, full_requirements):
        result = validator.create_summary(full_profile, full_requirements)
        assert result.corrections is None

    def test_summary_has_four_sections_when_all_populated(
        self, validator, full_profile, full_requirements
    ):
        result = validator.create_summary(full_profile, full_requirements)
        section_titles = [s.title for s in result.sections]
        assert "Project Overview" in section_titles
        assert "Technical Requirements" in section_titles
        assert "Non-Functional Requirements" in section_titles
        assert "Budget & Timeline" in section_titles

    def test_project_overview_contains_profile_fields(
        self, validator, full_profile, full_requirements
    ):
        result = validator.create_summary(full_profile, full_requirements)
        overview = next(s for s in result.sections if s.title == "Project Overview")
        assert "Project Name" in overview.items
        assert overview.items["Project Name"] == "TestApp"
        assert "Project Goal" in overview.items
        assert "Project Type" in overview.items
        assert "Target Users" in overview.items
        assert "Proposed Solution" in overview.items

    def test_technical_requirements_section(self, validator, full_profile, full_requirements):
        result = validator.create_summary(full_profile, full_requirements)
        tech = next(s for s in result.sections if s.title == "Technical Requirements")
        assert "Database Preference" in tech.items
        assert tech.items["Database Preference"] == "PostgreSQL"
        assert "Authentication" in tech.items
        assert "Payment Integration" in tech.items
        assert "File Uploads" in tech.items
        assert "Notifications" in tech.items

    def test_nonfunctional_requirements_section(self, validator, full_profile, full_requirements):
        result = validator.create_summary(full_profile, full_requirements)
        nfr = next(s for s in result.sections if s.title == "Non-Functional Requirements")
        assert "Performance Requirements" in nfr.items
        assert "Data Sensitivity" in nfr.items
        assert "Region" in nfr.items
        assert "High Availability" in nfr.items
        assert "Disaster Recovery" in nfr.items

    def test_budget_timeline_section(self, validator, full_profile, full_requirements):
        result = validator.create_summary(full_profile, full_requirements)
        bt = next(s for s in result.sections if s.title == "Budget & Timeline")
        assert "Monthly Budget" in bt.items
        assert "Expected Users" in bt.items
        assert "Budget" in bt.items
        assert "Timeline" in bt.items
        assert "Expected Traffic" in bt.items

    def test_null_fields_excluded_from_summary(self, validator):
        profile = ProjectProfile(project_name="App")
        requirements = GatheredRequirements()
        result = validator.create_summary(profile, requirements)
        # Only Project Overview should have content
        all_items = {}
        for section in result.sections:
            all_items.update(section.items)
        assert "Project Name" in all_items
        # Null fields should not appear
        assert "Project Goal" not in all_items
        assert "Database Preference" not in all_items
        assert "Monthly Budget" not in all_items

    def test_empty_profile_and_requirements_produces_empty_sections(self, validator):
        profile = ProjectProfile()
        requirements = GatheredRequirements()
        result = validator.create_summary(profile, requirements)
        assert result.sections == []

    def test_boolean_fields_formatted(self, validator):
        profile = ProjectProfile()
        requirements = GatheredRequirements(payment_integration=True, file_uploads=False)
        result = validator.create_summary(profile, requirements)
        tech = next(s for s in result.sections if s.title == "Technical Requirements")
        assert tech.items["Payment Integration"] == "Yes"
        assert tech.items["File Uploads"] == "No"

    def test_list_fields_formatted(self, validator):
        profile = ProjectProfile(existing_technology=["Python", "Django", "React"])
        requirements = GatheredRequirements()
        result = validator.create_summary(profile, requirements)
        tech = next(s for s in result.sections if s.title == "Technical Requirements")
        assert tech.items["Existing Technology"] == "Python, Django, React"

    def test_enum_fields_formatted(self, validator):
        profile = ProjectProfile(project_type=ProjectType.web_app)
        requirements = GatheredRequirements()
        result = validator.create_summary(profile, requirements)
        overview = next(s for s in result.sections if s.title == "Project Overview")
        assert overview.items["Project Type"] == "web_app"

    def test_all_nonnull_fields_present_in_summary(
        self, validator, full_profile, full_requirements
    ):
        """Property 8: All non-null fields must appear in the summary."""
        result = validator.create_summary(full_profile, full_requirements)
        all_values = []
        for section in result.sections:
            all_values.extend(section.items.values())
        all_values_str = " ".join(all_values)

        # Check profile fields
        assert "TestApp" in all_values_str
        assert "e-commerce" in all_values_str
        assert "web_app" in all_values_str
        assert "Small businesses" in all_values_str
        assert "Lambda" in all_values_str

        # Check requirements fields
        assert "5000" in all_values_str
        assert "ap-south-1" in all_values_str
        assert "PostgreSQL" in all_values_str
        assert "OAuth2" in all_values_str
        assert "Low latency" in all_values_str


class TestApplyCorrections:
    """Test apply_corrections method."""

    def test_correction_updates_existing_field(self, validator, full_profile, full_requirements):
        summary = validator.create_summary(full_profile, full_requirements)
        result = validator.apply_corrections(summary, {"project_name": "NewAppName"})
        overview = next(s for s in result.sections if s.title == "Project Overview")
        assert overview.items["Project Name"] == "NewAppName"

    def test_correction_tracks_old_and_new_value(
        self, validator, full_profile, full_requirements
    ):
        summary = validator.create_summary(full_profile, full_requirements)
        result = validator.apply_corrections(summary, {"project_name": "NewAppName"})
        assert result.corrections is not None
        assert len(result.corrections) == 1
        assert result.corrections[0].field == "project_name"
        assert result.corrections[0].old_value == "TestApp"
        assert result.corrections[0].new_value == "NewAppName"

    def test_correction_keeps_confirmed_false(self, validator, full_profile, full_requirements):
        summary = validator.create_summary(full_profile, full_requirements)
        result = validator.apply_corrections(summary, {"project_name": "NewName"})
        assert result.confirmed is False

    def test_multiple_corrections(self, validator, full_profile, full_requirements):
        summary = validator.create_summary(full_profile, full_requirements)
        corrections = {
            "project_name": "UpdatedApp",
            "region": "us-east-1",
        }
        result = validator.apply_corrections(summary, corrections)
        overview = next(s for s in result.sections if s.title == "Project Overview")
        assert overview.items["Project Name"] == "UpdatedApp"
        nfr = next(s for s in result.sections if s.title == "Non-Functional Requirements")
        assert nfr.items["Region"] == "us-east-1"
        assert result.corrections is not None
        assert len(result.corrections) == 2

    def test_correction_adds_new_field_to_section(self, validator):
        profile = ProjectProfile(project_name="App")
        requirements = GatheredRequirements()
        summary = validator.create_summary(profile, requirements)
        result = validator.apply_corrections(summary, {"project_goal": "New goal"})
        overview = next(s for s in result.sections if s.title == "Project Overview")
        assert overview.items["Project Goal"] == "New goal"

    def test_preserves_existing_corrections(self, validator, full_profile, full_requirements):
        summary = validator.create_summary(full_profile, full_requirements)
        result1 = validator.apply_corrections(summary, {"project_name": "First"})
        result2 = validator.apply_corrections(result1, {"project_name": "Second"})
        assert result2.corrections is not None
        assert len(result2.corrections) == 2

    def test_correction_reflected_in_summary(self, validator, full_profile, full_requirements):
        """Property 10: Corrections must be reflected in updated summary."""
        summary = validator.create_summary(full_profile, full_requirements)
        result = validator.apply_corrections(
            summary, {"database_preference": "MongoDB", "region": "eu-west-1"}
        )
        tech = next(s for s in result.sections if s.title == "Technical Requirements")
        assert tech.items["Database Preference"] == "MongoDB"
        nfr = next(s for s in result.sections if s.title == "Non-Functional Requirements")
        assert nfr.items["Region"] == "eu-west-1"


class TestConfirm:
    """Test confirm method."""

    def test_confirm_sets_confirmed_true(self, validator, full_profile, full_requirements):
        summary = validator.create_summary(full_profile, full_requirements)
        confirmed = Validator.confirm(summary)
        assert confirmed.confirmed is True

    def test_confirm_preserves_sections(self, validator, full_profile, full_requirements):
        summary = validator.create_summary(full_profile, full_requirements)
        confirmed = Validator.confirm(summary)
        assert confirmed.sections == summary.sections

    def test_confirm_preserves_corrections(self, validator, full_profile, full_requirements):
        summary = validator.create_summary(full_profile, full_requirements)
        corrected = validator.apply_corrections(summary, {"project_name": "New"})
        confirmed = Validator.confirm(corrected)
        assert confirmed.corrections == corrected.corrections


class TestValidateForGeneration:
    """Test validate_for_generation method."""

    def test_raises_when_not_confirmed(self, validator, full_profile, full_requirements):
        """Property 9: Solution generation blocked without confirmation."""
        summary = validator.create_summary(full_profile, full_requirements)
        with pytest.raises(ValueError, match="not been confirmed"):
            Validator.validate_for_generation(summary)

    def test_passes_when_confirmed(self, validator, full_profile, full_requirements):
        summary = validator.create_summary(full_profile, full_requirements)
        confirmed = Validator.confirm(summary)
        # Should not raise
        Validator.validate_for_generation(confirmed)

    def test_raises_for_default_summary(self):
        summary = ValidationSummary(sections=[], confirmed=False)
        with pytest.raises(ValueError):
            Validator.validate_for_generation(summary)

    def test_passes_for_manually_confirmed_summary(self):
        summary = ValidationSummary(sections=[], confirmed=True)
        # Should not raise
        Validator.validate_for_generation(summary)
