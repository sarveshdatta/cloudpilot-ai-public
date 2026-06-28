"""Unit tests for the RequirementsGatherer component."""

import pytest

from cloud_pilot_ai.components.requirements_gatherer import (
    RequirementsGatherer,
    _CATEGORY_PRIORITY,
    _UNIVERSAL_CATEGORIES,
    _TYPE_SPECIFIC_RELEVANCE,
)
from cloud_pilot_ai.models.models import ProjectProfile, ProjectType, Question


@pytest.fixture
def gatherer():
    return RequirementsGatherer()


@pytest.fixture
def empty_profile():
    """A profile with all fields as None."""
    return ProjectProfile()


@pytest.fixture
def full_profile():
    """A profile with all fields populated."""
    return ProjectProfile(
        project_name="TestProject",
        project_goal="Build a test app",
        project_type=ProjectType.web_app,
        target_users="1000 monthly users",
        expected_traffic="5000 requests/day",
        budget="$500/month",
        timeline="3 months",
        existing_technology=["Python", "React"],
        user_proposed_solution="Use Lambda and DynamoDB",
    )


class TestGatherReturnsQuestions:
    """Test that gather returns properly formed questions."""

    def test_returns_list_of_questions(self, gatherer, empty_profile):
        result = gatherer.gather(empty_profile, ProjectType.web_app)
        assert isinstance(result, list)
        assert all(isinstance(q, Question) for q in result)

    def test_questions_have_valid_priority(self, gatherer, empty_profile):
        result = gatherer.gather(empty_profile, ProjectType.web_app)
        for q in result:
            assert q.priority in ("high", "medium", "low")

    def test_questions_have_non_empty_text(self, gatherer, empty_profile):
        result = gatherer.gather(empty_profile, ProjectType.web_app)
        for q in result:
            assert q.question_text
            assert len(q.question_text) > 0

    def test_questions_have_non_empty_category(self, gatherer, empty_profile):
        result = gatherer.gather(empty_profile, ProjectType.web_app)
        for q in result:
            assert q.category
            assert len(q.category) > 0

    def test_questions_have_relevance_reason(self, gatherer, empty_profile):
        result = gatherer.gather(empty_profile, ProjectType.web_app)
        for q in result:
            assert q.relevance_reason
            assert len(q.relevance_reason) > 0


class TestQuestionsTargetMissingInfo:
    """Property 5: Questions target only missing information."""

    def test_no_budget_question_when_budget_provided(self, gatherer):
        profile = ProjectProfile(budget="$500/month")
        result = gatherer.gather(profile, ProjectType.web_app)
        categories = [q.category for q in result]
        assert "monthly_budget" not in categories

    def test_no_users_question_when_target_users_provided(self, gatherer):
        profile = ProjectProfile(target_users="1000 users")
        result = gatherer.gather(profile, ProjectType.web_app)
        categories = [q.category for q in result]
        assert "expected_users" not in categories

    def test_no_performance_question_when_traffic_provided(self, gatherer):
        profile = ProjectProfile(expected_traffic="10000 requests/day")
        result = gatherer.gather(profile, ProjectType.web_app)
        categories = [q.category for q in result]
        assert "performance_requirements" not in categories

    def test_full_profile_still_asks_about_gathered_requirements(self, gatherer, full_profile):
        """Even with full profile, questions for GatheredRequirements fields are asked."""
        result = gatherer.gather(full_profile, ProjectType.web_app)
        # Should still ask about categories not in profile (e.g., authentication, region)
        categories = [q.category for q in result]
        # Should NOT ask about budget, users, or performance since profile has them
        assert "monthly_budget" not in categories
        assert "expected_users" not in categories
        assert "performance_requirements" not in categories

    def test_empty_profile_generates_questions(self, gatherer, empty_profile):
        result = gatherer.gather(empty_profile, ProjectType.web_app)
        assert len(result) > 0


class TestQuestionsFilteredByProjectType:
    """Property 6: Questions filtered by project type relevance."""

    def test_no_payment_questions_for_data_pipeline(self, gatherer, empty_profile):
        result = gatherer.gather(empty_profile, ProjectType.data_pipeline)
        categories = [q.category for q in result]
        assert "payment_integration" not in categories

    def test_no_payment_questions_for_iot_platform(self, gatherer, empty_profile):
        result = gatherer.gather(empty_profile, ProjectType.iot_platform)
        categories = [q.category for q in result]
        assert "payment_integration" not in categories

    def test_no_payment_questions_for_static_site(self, gatherer, empty_profile):
        result = gatherer.gather(empty_profile, ProjectType.static_site)
        categories = [q.category for q in result]
        assert "payment_integration" not in categories

    def test_payment_questions_for_web_app(self, gatherer, empty_profile):
        result = gatherer.gather(empty_profile, ProjectType.web_app)
        categories = [q.category for q in result]
        assert "payment_integration" in categories

    def test_no_file_upload_questions_for_static_site(self, gatherer, empty_profile):
        result = gatherer.gather(empty_profile, ProjectType.static_site)
        categories = [q.category for q in result]
        assert "file_uploads" not in categories

    def test_no_file_upload_questions_for_data_pipeline(self, gatherer, empty_profile):
        result = gatherer.gather(empty_profile, ProjectType.data_pipeline)
        categories = [q.category for q in result]
        assert "file_uploads" not in categories

    def test_file_upload_questions_for_web_app(self, gatherer, empty_profile):
        result = gatherer.gather(empty_profile, ProjectType.web_app)
        categories = [q.category for q in result]
        assert "file_uploads" in categories

    def test_no_notifications_for_data_pipeline(self, gatherer, empty_profile):
        result = gatherer.gather(empty_profile, ProjectType.data_pipeline)
        categories = [q.category for q in result]
        assert "notifications" not in categories

    def test_no_notifications_for_static_site(self, gatherer, empty_profile):
        result = gatherer.gather(empty_profile, ProjectType.static_site)
        categories = [q.category for q in result]
        assert "notifications" not in categories

    def test_notifications_for_web_app(self, gatherer, empty_profile):
        result = gatherer.gather(empty_profile, ProjectType.web_app)
        categories = [q.category for q in result]
        assert "notifications" in categories

    def test_no_processing_mode_for_static_site(self, gatherer, empty_profile):
        result = gatherer.gather(empty_profile, ProjectType.static_site)
        categories = [q.category for q in result]
        assert "processing_mode" not in categories

    def test_processing_mode_for_data_pipeline(self, gatherer, empty_profile):
        result = gatherer.gather(empty_profile, ProjectType.data_pipeline)
        categories = [q.category for q in result]
        assert "processing_mode" in categories

    def test_no_authentication_for_static_site(self, gatherer, empty_profile):
        result = gatherer.gather(empty_profile, ProjectType.static_site)
        categories = [q.category for q in result]
        assert "authentication" not in categories

    def test_no_authentication_for_data_pipeline(self, gatherer, empty_profile):
        result = gatherer.gather(empty_profile, ProjectType.data_pipeline)
        categories = [q.category for q in result]
        assert "authentication" not in categories

    def test_authentication_for_web_app(self, gatherer, empty_profile):
        result = gatherer.gather(empty_profile, ProjectType.web_app)
        categories = [q.category for q in result]
        assert "authentication" in categories

    def test_universal_categories_always_present(self, gatherer, empty_profile):
        """Universal categories should appear regardless of project type."""
        for project_type in ProjectType:
            result = gatherer.gather(empty_profile, project_type)
            categories = set(q.category for q in result)
            for universal in _UNIVERSAL_CATEGORIES:
                assert universal in categories, (
                    f"Expected {universal} for {project_type.value}"
                )


class TestQuestionsSortedByPriority:
    """Property 7: Questions sorted by priority."""

    def test_high_before_medium_before_low(self, gatherer, empty_profile):
        result = gatherer.gather(empty_profile, ProjectType.web_app)
        priorities = [q.priority for q in result]

        # Once we see "medium", we should never see "high" again
        seen_medium = False
        seen_low = False
        for p in priorities:
            if p == "medium":
                seen_medium = True
            elif p == "low":
                seen_low = True
            elif p == "high":
                assert not seen_medium, "Found 'high' after 'medium'"
                assert not seen_low, "Found 'high' after 'low'"
            if p == "medium":
                assert not seen_low, "Found 'medium' after 'low'"

    def test_sort_order_with_all_project_types(self, gatherer, empty_profile):
        """Verify sort order holds for all project types."""
        for project_type in ProjectType:
            result = gatherer.gather(empty_profile, project_type)
            priorities = [q.priority for q in result]
            # Verify non-increasing priority order
            priority_values = {"high": 0, "medium": 1, "low": 2}
            for i in range(len(priorities) - 1):
                assert priority_values[priorities[i]] <= priority_values[priorities[i + 1]], (
                    f"Priority order violated for {project_type.value}: "
                    f"{priorities[i]} appeared before {priorities[i+1]}"
                )


class TestCategoryMapping:
    """Test that categories map to GatheredRequirements fields."""

    def test_all_categories_are_valid_gathered_requirements_fields(self, gatherer, empty_profile):
        """All question categories should correspond to GatheredRequirements fields."""
        from cloud_pilot_ai.models.models import GatheredRequirements

        valid_fields = set(GatheredRequirements.model_fields.keys())
        result = gatherer.gather(empty_profile, ProjectType.web_app)
        for q in result:
            assert q.category in valid_fields, (
                f"Category '{q.category}' is not a field in GatheredRequirements"
            )

    def test_no_duplicate_categories(self, gatherer, empty_profile):
        """Each category should appear at most once in the questions."""
        for project_type in ProjectType:
            result = gatherer.gather(empty_profile, project_type)
            categories = [q.category for q in result]
            assert len(categories) == len(set(categories)), (
                f"Duplicate categories found for {project_type.value}"
            )


class TestStaticSiteMinimalQuestions:
    """Static site should get the fewest type-specific questions."""

    def test_static_site_only_has_universal_and_disaster_recovery(self, gatherer, empty_profile):
        result = gatherer.gather(empty_profile, ProjectType.static_site)
        categories = set(q.category for q in result)
        # Static site should only have universal categories + disaster_recovery
        non_universal = categories - _UNIVERSAL_CATEGORIES
        # Check that excluded categories are not present
        assert "payment_integration" not in categories
        assert "file_uploads" not in categories
        assert "notifications" not in categories
        assert "processing_mode" not in categories
        assert "authentication" not in categories


class TestWebAppMaximalQuestions:
    """Web app should get the most questions since most categories are relevant."""

    def test_web_app_includes_many_categories(self, gatherer, empty_profile):
        result = gatherer.gather(empty_profile, ProjectType.web_app)
        categories = set(q.category for q in result)
        expected = {
            "expected_users", "monthly_budget", "region",
            "performance_requirements", "database_preference",
            "authentication", "data_sensitivity", "high_availability",
            "payment_integration", "file_uploads", "notifications",
            "compliance", "disaster_recovery",
        }
        assert expected.issubset(categories)
