"""Comprehensive unit tests for the Amazon Bedrock integration layer.

All tests use mocked Bedrock responses — no real AWS account needed.
Tests cover: BedrockConfig, BedrockService, PromptBuilder, ResponseParser,
and the SolutionGenerator with Bedrock integration.
"""

import json
from unittest.mock import MagicMock, patch

import pytest

from cloud_pilot_ai.bedrock.config import BedrockConfig
from cloud_pilot_ai.bedrock.prompt_builder import SYSTEM_PROMPT, build_architecture_prompt
from cloud_pilot_ai.bedrock.response_parser import (
    BedrockResponseParseError,
    parse_architecture_response,
)
from cloud_pilot_ai.bedrock.service import BedrockInvocationError, BedrockService
from cloud_pilot_ai.components.solution_generator import SolutionGenerator
from cloud_pilot_ai.models.models import (
    AWSArchitecture,
    CompleteSolution,
    GatheredRequirements,
    ProjectProfile,
    ProjectType,
    ValidatedRequirements,
)


# --- Sample Bedrock Response ---

SAMPLE_BEDROCK_RESPONSE = {
    "services": [
        {
            "name": "API Gateway",
            "purpose": "Managed REST API endpoint for client requests",
            "why_selected": "Serverless, auto-scaling API management with built-in auth",
            "alternatives_considered": ["ALB", "AppSync"],
        },
        {
            "name": "Lambda",
            "purpose": "Serverless compute for business logic",
            "why_selected": "Pay-per-invocation, zero infrastructure management",
            "alternatives_considered": ["ECS Fargate", "EC2"],
        },
        {
            "name": "DynamoDB",
            "purpose": "NoSQL database for application data",
            "why_selected": "Single-digit ms latency with on-demand scaling",
            "alternatives_considered": ["RDS", "Aurora"],
        },
        {
            "name": "S3",
            "purpose": "Object storage for static assets",
            "why_selected": "Highly durable and cost-effective storage",
            "alternatives_considered": ["EFS"],
        },
        {
            "name": "CloudWatch",
            "purpose": "Monitoring and observability",
            "why_selected": "Native AWS integration for metrics and logs",
            "alternatives_considered": ["Datadog"],
        },
    ],
    "connections": [
        {"source": "API Gateway", "target": "Lambda", "description": "Invokes functions"},
        {"source": "Lambda", "target": "DynamoDB", "description": "CRUD operations"},
        {"source": "Lambda", "target": "S3", "description": "File storage"},
    ],
    "region": "ap-south-1",
    "availability_zones": ["ap-south-1a", "ap-south-1b"],
    "architecture_explanation": "Serverless architecture optimized for cost and scalability",
    "data_flow_description": "Clients hit API Gateway, which invokes Lambda for processing. Lambda reads/writes to DynamoDB and stores files in S3.",
    "better_solution": None,
}


def _make_mock_bedrock_service(response_data: dict | None = None) -> BedrockService:
    """Create a BedrockService with a mocked client that returns the given data."""
    mock_client = MagicMock()
    response = response_data or SAMPLE_BEDROCK_RESPONSE

    # Mock the converse API response structure
    mock_client.converse.return_value = {
        "output": {
            "message": {
                "content": [{"text": json.dumps(response)}]
            }
        }
    }

    config = BedrockConfig(
        region="ap-south-1",
        model_id="anthropic.claude-3-haiku-20240307-v1:0",
        max_tokens=4096,
        temperature=0.3,
        top_p=0.9,
    )
    return BedrockService(config=config, client=mock_client)


def _make_validated(
    project_type: ProjectType = ProjectType.web_app,
    user_proposed_solution: str | None = None,
) -> ValidatedRequirements:
    """Create sample ValidatedRequirements for testing."""
    return ValidatedRequirements(
        profile=ProjectProfile(
            project_name="TestApp",
            project_goal="Build a web platform",
            project_type=project_type,
            target_users="Small businesses",
            expected_traffic="5000 users/month",
            budget="$500/month",
            timeline="3 months",
            existing_technology=["React"],
            user_proposed_solution=user_proposed_solution,
        ),
        requirements=GatheredRequirements(
            expected_users="5000",
            monthly_budget="$500",
            region="ap-south-1",
            performance_requirements="Under 200ms latency",
            processing_mode="real-time",
            authentication="OAuth2",
            payment_integration=True,
            file_uploads=True,
            notifications=["email", "push"],
            database_preference="NoSQL",
            data_sensitivity="medium",
            compliance=["DPDP"],
            high_availability=True,
            disaster_recovery="Multi-AZ",
        ),
        confirmed=True,
    )


# --- Tests: BedrockConfig ---


class TestBedrockConfig:
    """Tests for BedrockConfig."""

    def test_from_env_defaults(self):
        """Config loads sensible defaults when no env vars set."""
        with patch.dict("os.environ", {}, clear=True):
            config = BedrockConfig.from_env()
            assert config.region == "us-east-1"
            assert "claude" in config.model_id or "anthropic" in config.model_id
            assert config.max_tokens == 4096
            assert config.temperature == 0.3
            assert config.top_p == 0.9

    def test_from_env_custom_values(self):
        """Config reads custom values from environment."""
        env = {
            "BEDROCK_REGION": "eu-west-1",
            "BEDROCK_MODEL_ID": "anthropic.claude-3-sonnet-20240229-v1:0",
            "BEDROCK_MAX_TOKENS": "8192",
            "BEDROCK_TEMPERATURE": "0.7",
            "BEDROCK_TOP_P": "0.95",
        }
        with patch.dict("os.environ", env, clear=True):
            config = BedrockConfig.from_env()
            assert config.region == "eu-west-1"
            assert config.model_id == "anthropic.claude-3-sonnet-20240229-v1:0"
            assert config.max_tokens == 8192
            assert config.temperature == 0.7
            assert config.top_p == 0.95

    def test_config_is_frozen(self):
        """Config is immutable."""
        config = BedrockConfig(
            region="us-east-1",
            model_id="test",
            max_tokens=100,
            temperature=0.5,
            top_p=0.9,
        )
        with pytest.raises(Exception):
            config.region = "eu-west-1"  # type: ignore[misc]


# --- Tests: BedrockService ---


class TestBedrockService:
    """Tests for BedrockService with mocked client."""

    def test_invoke_returns_text(self):
        """invoke() returns text from the model response."""
        mock_client = MagicMock()
        mock_client.converse.return_value = {
            "output": {"message": {"content": [{"text": "Hello world"}]}}
        }
        service = BedrockService(
            config=BedrockConfig(
                region="us-east-1", model_id="test", max_tokens=100,
                temperature=0.5, top_p=0.9,
            ),
            client=mock_client,
        )
        result = service.invoke("test prompt")
        assert result == "Hello world"

    def test_invoke_passes_system_prompt(self):
        """invoke() passes system prompt to the API."""
        mock_client = MagicMock()
        mock_client.converse.return_value = {
            "output": {"message": {"content": [{"text": "response"}]}}
        }
        service = BedrockService(
            config=BedrockConfig(
                region="us-east-1", model_id="test", max_tokens=100,
                temperature=0.5, top_p=0.9,
            ),
            client=mock_client,
        )
        service.invoke("user prompt", system_prompt="You are an expert")
        call_kwargs = mock_client.converse.call_args[1]
        assert "system" in call_kwargs
        assert call_kwargs["system"][0]["text"] == "You are an expert"

    def test_invoke_raises_on_api_failure(self):
        """invoke() raises BedrockInvocationError when API fails."""
        mock_client = MagicMock()
        mock_client.converse.side_effect = Exception("Throttled")
        service = BedrockService(
            config=BedrockConfig(
                region="us-east-1", model_id="test", max_tokens=100,
                temperature=0.5, top_p=0.9,
            ),
            client=mock_client,
        )
        with pytest.raises(BedrockInvocationError, match="Throttled"):
            service.invoke("test")

    def test_invoke_raises_on_bad_response_structure(self):
        """invoke() raises when response has unexpected structure."""
        mock_client = MagicMock()
        mock_client.converse.return_value = {"unexpected": "format"}
        service = BedrockService(
            config=BedrockConfig(
                region="us-east-1", model_id="test", max_tokens=100,
                temperature=0.5, top_p=0.9,
            ),
            client=mock_client,
        )
        with pytest.raises(BedrockInvocationError, match="Unexpected response"):
            service.invoke("test")

    def test_invoke_json_parses_json(self):
        """invoke_json() returns parsed dict."""
        mock_client = MagicMock()
        mock_client.converse.return_value = {
            "output": {"message": {"content": [{"text": '{"key": "value"}'}]}}
        }
        service = BedrockService(
            config=BedrockConfig(
                region="us-east-1", model_id="test", max_tokens=100,
                temperature=0.5, top_p=0.9,
            ),
            client=mock_client,
        )
        result = service.invoke_json("give me json")
        assert result == {"key": "value"}

    def test_invoke_json_strips_markdown_fences(self):
        """invoke_json() handles responses wrapped in ```json fences."""
        mock_client = MagicMock()
        mock_client.converse.return_value = {
            "output": {"message": {"content": [
                {"text": '```json\n{"key": "value"}\n```'}
            ]}}
        }
        service = BedrockService(
            config=BedrockConfig(
                region="us-east-1", model_id="test", max_tokens=100,
                temperature=0.5, top_p=0.9,
            ),
            client=mock_client,
        )
        result = service.invoke_json("give me json")
        assert result == {"key": "value"}

    def test_invoke_json_raises_on_invalid_json(self):
        """invoke_json() raises when response is not valid JSON."""
        mock_client = MagicMock()
        mock_client.converse.return_value = {
            "output": {"message": {"content": [{"text": "not json at all"}]}}
        }
        service = BedrockService(
            config=BedrockConfig(
                region="us-east-1", model_id="test", max_tokens=100,
                temperature=0.5, top_p=0.9,
            ),
            client=mock_client,
        )
        with pytest.raises(BedrockInvocationError, match="Failed to parse"):
            service.invoke_json("test")

    def test_injectable_client(self):
        """BedrockService accepts an injected client for testing."""
        mock_client = MagicMock()
        mock_client.converse.return_value = {
            "output": {"message": {"content": [{"text": "injected"}]}}
        }
        service = BedrockService(client=mock_client)
        assert service.invoke("test") == "injected"

    def test_config_property(self):
        """config property returns the active configuration."""
        config = BedrockConfig(
            region="ap-south-1", model_id="custom-model",
            max_tokens=2048, temperature=0.1, top_p=0.8,
        )
        service = BedrockService(config=config, client=MagicMock())
        assert service.config == config


# --- Tests: Prompt Builder ---


class TestPromptBuilder:
    """Tests for the prompt builder."""

    def test_builds_prompt_with_all_fields(self):
        """Prompt includes all provided requirement fields."""
        validated = _make_validated()
        prompt = build_architecture_prompt(validated)
        assert "TestApp" in prompt
        assert "web_app" in prompt
        assert "Small businesses" in prompt
        assert "5000 users/month" in prompt
        assert "$500/month" in prompt
        assert "3 months" in prompt
        assert "React" in prompt
        assert "ap-south-1" in prompt
        assert "OAuth2" in prompt
        assert "DPDP" in prompt

    def test_builds_prompt_with_minimal_fields(self):
        """Prompt handles empty/None fields gracefully."""
        validated = ValidatedRequirements(
            profile=ProjectProfile(),
            requirements=GatheredRequirements(),
            confirmed=True,
        )
        prompt = build_architecture_prompt(validated)
        assert "Project Requirements" in prompt
        assert "Instructions" in prompt
        # Should not crash on empty fields

    def test_includes_user_proposed_solution(self):
        """Prompt includes user's proposed solution when provided."""
        validated = _make_validated(user_proposed_solution="I want to use EC2 and MongoDB")
        prompt = build_architecture_prompt(validated)
        assert "EC2 and MongoDB" in prompt

    def test_requests_json_output(self):
        """Prompt asks for structured JSON response."""
        validated = _make_validated()
        prompt = build_architecture_prompt(validated)
        assert "JSON" in prompt
        assert '"services"' in prompt
        assert '"connections"' in prompt

    def test_system_prompt_is_defined(self):
        """SYSTEM_PROMPT is a non-empty string."""
        assert SYSTEM_PROMPT
        assert "AWS" in SYSTEM_PROMPT
        assert "JSON" in SYSTEM_PROMPT


# --- Tests: Response Parser ---


class TestResponseParser:
    """Tests for parsing Bedrock responses into models."""

    def test_parses_valid_response(self):
        """Parses a well-formed response into AWSArchitecture."""
        arch, better, data_flow = parse_architecture_response(SAMPLE_BEDROCK_RESPONSE)
        assert isinstance(arch, AWSArchitecture)
        assert len(arch.services) == 5
        assert arch.region == "ap-south-1"
        assert len(arch.connections) == 3
        assert len(arch.availability_zones) == 2
        assert better is None
        assert "API Gateway" in data_flow or "Lambda" in data_flow

    def test_services_have_required_fields(self):
        """Parsed services have name, purpose, why_selected, alternatives."""
        arch, _, _ = parse_architecture_response(SAMPLE_BEDROCK_RESPONSE)
        for svc in arch.services:
            assert svc.name
            assert svc.purpose
            assert svc.why_selected
            assert len(svc.alternatives_considered) >= 1

    def test_parses_better_solution(self):
        """Parses better_solution when present."""
        data = {**SAMPLE_BEDROCK_RESPONSE, "better_solution": "Use Lambda instead of EC2"}
        _, better, _ = parse_architecture_response(data)
        assert better == "Use Lambda instead of EC2"

    def test_handles_missing_connections(self):
        """Handles response with no connections gracefully."""
        data = {**SAMPLE_BEDROCK_RESPONSE, "connections": []}
        arch, _, _ = parse_architecture_response(data)
        assert arch.connections == []

    def test_handles_missing_availability_zones(self):
        """Defaults AZs when not provided."""
        data = {**SAMPLE_BEDROCK_RESPONSE, "availability_zones": []}
        arch, _, _ = parse_architecture_response(data)
        assert len(arch.availability_zones) >= 2

    def test_raises_on_empty_services(self):
        """Raises error when services list is empty."""
        data = {**SAMPLE_BEDROCK_RESPONSE, "services": []}
        with pytest.raises(BedrockResponseParseError, match="no services"):
            parse_architecture_response(data)

    def test_handles_partial_service_data(self):
        """Fills defaults for services with missing fields."""
        data = {
            "services": [{"name": "S3"}],
            "connections": [],
            "region": "us-east-1",
            "availability_zones": ["us-east-1a"],
        }
        arch, _, _ = parse_architecture_response(data)
        assert arch.services[0].name == "S3"
        assert arch.services[0].why_selected  # has default
        assert arch.services[0].alternatives_considered  # has default

    def test_generates_data_flow_from_connections(self):
        """Generates data flow text from connections when data_flow_description missing."""
        data = {**SAMPLE_BEDROCK_RESPONSE}
        del data["data_flow_description"]
        _, _, data_flow = parse_architecture_response(data)
        assert "API Gateway" in data_flow
        assert "Lambda" in data_flow


# --- Tests: SolutionGenerator with Bedrock ---


class TestSolutionGeneratorWithBedrock:
    """Tests for SolutionGenerator using mocked Bedrock."""

    def test_uses_bedrock_when_available(self):
        """SolutionGenerator uses Bedrock response for architecture."""
        service = _make_mock_bedrock_service()
        generator = SolutionGenerator(bedrock_service=service)
        validated = _make_validated()

        result = generator.generate(validated)
        assert isinstance(result, CompleteSolution)
        # Verify it used Bedrock's services (API Gateway, Lambda, DynamoDB from mock)
        service_names = [s.name for s in result.services]
        assert "API Gateway" in service_names
        assert "Lambda" in service_names
        assert "DynamoDB" in service_names

    def test_all_sections_non_null_with_bedrock(self):
        """All CompleteSolution sections are populated when using Bedrock."""
        service = _make_mock_bedrock_service()
        generator = SolutionGenerator(bedrock_service=service)
        validated = _make_validated()

        result = generator.generate(validated)
        assert result.project_summary
        assert result.architecture is not None
        assert result.services
        assert result.diagram_mermaid
        assert result.diagram_ascii
        assert result.data_flow
        assert result.cost_estimate is not None
        assert result.security is not None
        assert result.scalability is not None
        assert result.deployment is not None
        assert result.terraform

    def test_existing_generators_still_used(self):
        """Existing generators (diagrams, cost, security, etc.) are still called."""
        service = _make_mock_bedrock_service()
        generator = SolutionGenerator(bedrock_service=service)
        validated = _make_validated()

        result = generator.generate(validated)
        # Mermaid diagram from architecture_diagrammer
        assert "flowchart TD" in result.diagram_mermaid
        # Cost in INR from cost_estimator
        assert result.cost_estimate.currency == "INR"
        # Security recommendations from security_advisor
        assert len(result.security.iam) > 0
        # Scalability from scalability_planner
        assert len(result.scalability.tiers) == 3
        # Terraform from terraform_generator
        assert 'provider "aws"' in result.terraform

    def test_falls_back_on_bedrock_failure(self):
        """Falls back to rule-based when Bedrock invocation fails."""
        mock_client = MagicMock()
        mock_client.converse.side_effect = Exception("Service unavailable")
        service = BedrockService(
            config=BedrockConfig(
                region="us-east-1", model_id="test", max_tokens=100,
                temperature=0.5, top_p=0.9,
            ),
            client=mock_client,
        )
        generator = SolutionGenerator(bedrock_service=service)
        validated = _make_validated()

        # Should NOT crash — falls back to rule-based
        result = generator.generate(validated)
        assert isinstance(result, CompleteSolution)
        assert result.services  # Still has services from rule-based fallback

    def test_falls_back_on_invalid_json_response(self):
        """Falls back to rule-based when Bedrock returns invalid JSON."""
        mock_client = MagicMock()
        mock_client.converse.return_value = {
            "output": {"message": {"content": [{"text": "This is not JSON"}]}}
        }
        service = BedrockService(
            config=BedrockConfig(
                region="us-east-1", model_id="test", max_tokens=100,
                temperature=0.5, top_p=0.9,
            ),
            client=mock_client,
        )
        generator = SolutionGenerator(bedrock_service=service)
        validated = _make_validated()

        result = generator.generate(validated)
        assert isinstance(result, CompleteSolution)
        assert result.services  # Rule-based fallback works

    def test_no_bedrock_uses_rule_based(self):
        """Without BedrockService, uses rule-based approach (backward compatible)."""
        generator = SolutionGenerator()  # No bedrock_service
        validated = _make_validated()

        result = generator.generate(validated)
        assert isinstance(result, CompleteSolution)
        assert result.services

    def test_bedrock_better_solution_passed_through(self):
        """better_solution from Bedrock is included in output."""
        response = {
            **SAMPLE_BEDROCK_RESPONSE,
            "better_solution": "Use serverless instead of EC2 for lower cost",
        }
        service = _make_mock_bedrock_service(response)
        generator = SolutionGenerator(bedrock_service=service)
        validated = _make_validated(user_proposed_solution="I want EC2")

        result = generator.generate(validated)
        assert result.better_solution == "Use serverless instead of EC2 for lower cost"

    def test_bedrock_dpdp_compliance_from_region(self):
        """DPDP compliance included when Bedrock returns ap-south-1 region."""
        service = _make_mock_bedrock_service()
        generator = SolutionGenerator(bedrock_service=service)
        validated = _make_validated()

        result = generator.generate(validated)
        # Region is ap-south-1 and compliance includes DPDP
        assert result.security.dpdp_compliance is not None
        assert len(result.security.dpdp_compliance) > 0
