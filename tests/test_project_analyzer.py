"""Unit tests for the ProjectAnalyzer component."""

import pytest

from cloud_pilot_ai.components.project_analyzer import ProjectAnalyzer
from cloud_pilot_ai.models.models import ProjectProfile, ProjectType


@pytest.fixture
def analyzer():
    return ProjectAnalyzer()


class TestProjectAnalyzerBasics:
    """Test basic analyzer behavior."""

    def test_empty_string_returns_empty_profile(self, analyzer):
        result = analyzer.analyze("")
        assert result == ProjectProfile()

    def test_whitespace_only_returns_empty_profile(self, analyzer):
        result = analyzer.analyze("   \n\t  ")
        assert result == ProjectProfile()

    def test_returns_project_profile_instance(self, analyzer):
        result = analyzer.analyze("some description")
        assert isinstance(result, ProjectProfile)


class TestProjectNameExtraction:
    """Test project name extraction patterns."""

    def test_called_pattern(self, analyzer):
        result = analyzer.analyze("Building a web app called ShopEasy")
        assert result.project_name == "ShopEasy"

    def test_named_pattern(self, analyzer):
        result = analyzer.analyze("The project named CloudSync handles files")
        assert result.project_name == "CloudSync"

    def test_project_name_is_pattern(self, analyzer):
        result = analyzer.analyze("The project name is TaskMaster")
        assert result.project_name == "TaskMaster"

    def test_quoted_name(self, analyzer):
        result = analyzer.analyze("Building a project called 'MyApp'")
        assert result.project_name == "MyApp"

    def test_no_name_returns_none(self, analyzer):
        result = analyzer.analyze("I need a todo app")
        assert result.project_name is None


class TestProjectGoalExtraction:
    """Test project goal extraction patterns."""

    def test_goal_is_to_pattern(self, analyzer):
        result = analyzer.analyze("The goal is to automate customer onboarding.")
        assert result.project_goal == "automate customer onboarding"

    def test_want_to_pattern(self, analyzer):
        result = analyzer.analyze("I want to build a real-time chat system.")
        assert result.project_goal == "build a real-time chat system"

    def test_aim_to_pattern(self, analyzer):
        result = analyzer.analyze("We aim to reduce processing time by 50%.")
        assert result.project_goal == "reduce processing time by 50%"

    def test_no_goal_returns_none(self, analyzer):
        result = analyzer.analyze("A web app with React frontend")
        assert result.project_goal is None


class TestProjectTypeExtraction:
    """Test project type identification."""

    def test_web_app(self, analyzer):
        result = analyzer.analyze("Building a web application for e-commerce")
        assert result.project_type == ProjectType.web_app

    def test_mobile_backend(self, analyzer):
        result = analyzer.analyze("Need a mobile backend for our iOS app")
        assert result.project_type == ProjectType.mobile_backend

    def test_data_pipeline(self, analyzer):
        result = analyzer.analyze("Setting up a data pipeline for ETL processing")
        assert result.project_type == ProjectType.data_pipeline

    def test_iot_platform(self, analyzer):
        result = analyzer.analyze("Building an IoT platform for smart devices")
        assert result.project_type == ProjectType.iot_platform

    def test_ml_platform(self, analyzer):
        result = analyzer.analyze("Need a machine learning platform for predictions")
        assert result.project_type == ProjectType.ml_platform

    def test_static_site(self, analyzer):
        result = analyzer.analyze("Creating a static site for my portfolio")
        assert result.project_type == ProjectType.static_site

    def test_api_service(self, analyzer):
        result = analyzer.analyze("Building a REST API service for payments")
        assert result.project_type == ProjectType.api_service

    def test_indeterminate_returns_none(self, analyzer):
        result = analyzer.analyze("I need a system that does some things")
        assert result.project_type is None

    def test_type_always_valid_enum_or_none(self, analyzer):
        descriptions = [
            "web app", "mobile", "pipeline", "iot",
            "machine learning", "static", "api", "unknown"
        ]
        for desc in descriptions:
            result = analyzer.analyze(desc)
            assert result.project_type is None or isinstance(result.project_type, ProjectType)


class TestTargetUsersExtraction:
    """Test target users extraction patterns."""

    def test_for_n_users(self, analyzer):
        result = analyzer.analyze("Building a platform for 1000 users")
        assert result.target_users == "1000 users"

    def test_targeting_pattern(self, analyzer):
        result = analyzer.analyze("Targeting small businesses in India")
        assert result.target_users == "small businesses in India"

    def test_designed_for_pattern(self, analyzer):
        result = analyzer.analyze("Designed for enterprise customers.")
        assert result.target_users == "enterprise customers"

    def test_no_target_users_returns_none(self, analyzer):
        result = analyzer.analyze("A simple utility script")
        assert result.target_users is None


class TestExpectedTrafficExtraction:
    """Test expected traffic extraction patterns."""

    def test_requests_per_day(self, analyzer):
        result = analyzer.analyze("We expect 10000 requests/day")
        assert result.expected_traffic is not None
        assert "10000" in result.expected_traffic

    def test_users_per_month(self, analyzer):
        result = analyzer.analyze("Expecting 5000 users/month")
        assert result.expected_traffic is not None
        assert "5000" in result.expected_traffic

    def test_concurrent_users(self, analyzer):
        result = analyzer.analyze("About 500 concurrent users at peak")
        assert result.expected_traffic is not None
        assert "500" in result.expected_traffic

    def test_no_traffic_returns_none(self, analyzer):
        result = analyzer.analyze("A simple blog for writing")
        assert result.expected_traffic is None


class TestBudgetExtraction:
    """Test budget extraction patterns."""

    def test_dollar_sign(self, analyzer):
        result = analyzer.analyze("Budget is $500/month")
        assert result.budget is not None
        assert "500" in result.budget

    def test_rupee_sign(self, analyzer):
        result = analyzer.analyze("Budget is ₹5000 per month")
        assert result.budget is not None
        assert "5000" in result.budget

    def test_budget_of_pattern(self, analyzer):
        result = analyzer.analyze("We have a budget of $2000/month")
        assert result.budget is not None
        assert "2000" in result.budget

    def test_can_spend_pattern(self, analyzer):
        result = analyzer.analyze("I can spend 100 USD/month")
        assert result.budget is not None
        assert "100" in result.budget

    def test_no_budget_returns_none(self, analyzer):
        result = analyzer.analyze("Building a simple app")
        assert result.budget is None


class TestTimelineExtraction:
    """Test timeline extraction patterns."""

    def test_within_months(self, analyzer):
        result = analyzer.analyze("Need this within 3 months")
        assert result.timeline is not None
        assert "3 months" in result.timeline

    def test_deadline_is(self, analyzer):
        result = analyzer.analyze("Deadline is March 2025.")
        assert result.timeline is not None
        assert "March 2025" in result.timeline

    def test_launch_by(self, analyzer):
        result = analyzer.analyze("Launching by June 2024")
        assert result.timeline is not None

    def test_no_timeline_returns_none(self, analyzer):
        result = analyzer.analyze("A web app for customers")
        assert result.timeline is None


class TestExistingTechnologyExtraction:
    """Test existing technology extraction patterns."""

    def test_using_pattern(self, analyzer):
        result = analyzer.analyze("Currently using Python and Django")
        assert result.existing_technology is not None
        assert "Python" in result.existing_technology
        assert "Django" in result.existing_technology

    def test_built_with_pattern(self, analyzer):
        result = analyzer.analyze("Built with React and Node.js")
        assert result.existing_technology is not None
        assert "React" in result.existing_technology

    def test_known_tech_detection(self, analyzer):
        result = analyzer.analyze("Our app uses PostgreSQL for storage and Redis for caching")
        assert result.existing_technology is not None
        assert "PostgreSQL" in result.existing_technology
        assert "Redis" in result.existing_technology

    def test_no_tech_returns_none(self, analyzer):
        result = analyzer.analyze("I want a simple blog")
        assert result.existing_technology is None


class TestUserProposedSolutionExtraction:
    """Test user proposed solution extraction patterns."""

    def test_plan_to_use(self, analyzer):
        result = analyzer.analyze("I plan to use AWS Lambda and DynamoDB")
        assert result.user_proposed_solution is not None
        assert "Lambda" in result.user_proposed_solution

    def test_thinking_of_using(self, analyzer):
        result = analyzer.analyze("Thinking of using ECS with Fargate")
        assert result.user_proposed_solution is not None
        assert "ECS" in result.user_proposed_solution

    def test_would_like_to_use(self, analyzer):
        result = analyzer.analyze("I'd like to use S3 and CloudFront")
        assert result.user_proposed_solution is not None
        assert "S3" in result.user_proposed_solution

    def test_my_proposed_solution(self, analyzer):
        result = analyzer.analyze("My proposed solution is a serverless architecture")
        assert result.user_proposed_solution is not None
        assert "serverless" in result.user_proposed_solution

    def test_no_proposed_solution_returns_none(self, analyzer):
        result = analyzer.analyze("I need a scalable web app")
        assert result.user_proposed_solution is None


class TestFullDescriptions:
    """Integration-level tests with realistic full descriptions."""

    def test_comprehensive_description(self, analyzer):
        desc = (
            "I want to build a project called 'HealthTrack'. "
            "The goal is to provide health monitoring for patients. "
            "It's a web application targeting healthcare providers. "
            "We expect about 5000 users/month. "
            "Budget is $1000/month. "
            "Timeline is within 6 months. "
            "Currently using Python and Flask. "
            "I plan to use AWS ECS and RDS."
        )
        result = analyzer.analyze(desc)
        assert result.project_name == "HealthTrack"
        assert result.project_goal is not None
        assert result.project_type == ProjectType.web_app
        assert result.target_users is not None
        assert result.expected_traffic is not None
        assert result.budget is not None
        assert result.timeline is not None
        assert result.existing_technology is not None
        assert result.user_proposed_solution is not None

    def test_minimal_description_returns_nulls(self, analyzer):
        result = analyzer.analyze("A simple todo app")
        assert result.project_name is None
        assert result.project_goal is None
        assert result.budget is None
        assert result.timeline is None
        assert result.expected_traffic is None
        assert result.user_proposed_solution is None
