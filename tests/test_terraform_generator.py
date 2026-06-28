"""Tests for the Terraform Generator module."""

import pytest

from cloud_pilot_ai.generators.terraform_generator import (
    generate_template,
    _sanitize_name,
)
from cloud_pilot_ai.models.models import (
    AWSArchitecture,
    AWSServiceDetail,
    Connection,
)


# --- Helpers ---


def _make_service(
    name: str,
    purpose: str = "General purpose",
    configuration: dict | None = None,
) -> AWSServiceDetail:
    """Helper to create a minimal AWSServiceDetail."""
    return AWSServiceDetail(
        name=name,
        purpose=purpose,
        why_selected="Best fit for requirements",
        alternatives_considered=["Alternative A"],
        configuration=configuration or {},
    )


def _make_architecture(
    service_names: list[str] | None = None,
    services: list[AWSServiceDetail] | None = None,
    connections: list[tuple[str, str, str]] | None = None,
    region: str = "ap-south-1",
    availability_zones: list[str] | None = None,
) -> AWSArchitecture:
    """Helper to create an AWSArchitecture."""
    if services is None:
        services = [_make_service(name) for name in (service_names or [])]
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


# --- Unit Tests: Template Structure ---


class TestTerraformTemplateStructure:
    """Tests verifying the Terraform template has correct overall structure."""

    def test_contains_terraform_block(self):
        """Template contains a terraform required_providers block."""
        arch = _make_architecture(["EC2"])
        result = generate_template(arch)
        assert "terraform {" in result
        assert "required_providers {" in result
        assert 'source  = "hashicorp/aws"' in result
        assert 'version = "~> 5.0"' in result

    def test_contains_aws_provider_block(self):
        """Template contains a provider 'aws' block with the correct region."""
        arch = _make_architecture(["EC2"], region="us-east-1")
        result = generate_template(arch)
        assert 'provider "aws" {' in result
        assert 'region = "us-east-1"' in result

    def test_region_from_architecture(self):
        """Provider region matches the architecture's region."""
        arch = _make_architecture(["S3"], region="eu-west-1")
        result = generate_template(arch)
        assert 'region = "eu-west-1"' in result

    def test_contains_at_least_one_resource(self):
        """Template contains at least one resource definition for non-empty architectures."""
        arch = _make_architecture(["VPC"])
        result = generate_template(arch)
        assert 'resource "' in result

    def test_returns_string(self):
        """generate_template returns a string."""
        arch = _make_architecture(["EC2"])
        result = generate_template(arch)
        assert isinstance(result, str)

    def test_empty_architecture_has_provider_only(self):
        """An architecture with no services still has provider block but no resources."""
        arch = _make_architecture([])
        result = generate_template(arch)
        assert 'provider "aws" {' in result
        assert 'resource "' not in result


# --- Unit Tests: Resource Generation ---


class TestTerraformResourceGeneration:
    """Tests verifying resource generation for different service types."""

    def test_vpc_generates_aws_vpc(self):
        """VPC service generates an aws_vpc resource."""
        arch = _make_architecture(["VPC"])
        result = generate_template(arch)
        assert 'resource "aws_vpc"' in result
        assert "cidr_block" in result

    def test_ec2_generates_aws_instance(self):
        """EC2 service generates an aws_instance resource."""
        arch = _make_architecture(["EC2"])
        result = generate_template(arch)
        assert 'resource "aws_instance"' in result
        assert "ami" in result
        assert "instance_type" in result

    def test_rds_generates_aws_db_instance(self):
        """RDS service generates an aws_db_instance resource."""
        arch = _make_architecture(["RDS"])
        result = generate_template(arch)
        assert 'resource "aws_db_instance"' in result
        assert "engine" in result

    def test_s3_generates_aws_s3_bucket(self):
        """S3 service generates an aws_s3_bucket resource."""
        arch = _make_architecture(["S3"])
        result = generate_template(arch)
        assert 'resource "aws_s3_bucket"' in result

    def test_lambda_generates_aws_lambda_function(self):
        """Lambda service generates an aws_lambda_function resource."""
        arch = _make_architecture(["Lambda"])
        result = generate_template(arch)
        assert 'resource "aws_lambda_function"' in result
        assert "runtime" in result
        assert "handler" in result

    def test_dynamodb_generates_aws_dynamodb_table(self):
        """DynamoDB service generates an aws_dynamodb_table resource."""
        arch = _make_architecture(["DynamoDB"])
        result = generate_template(arch)
        assert 'resource "aws_dynamodb_table"' in result
        assert "hash_key" in result

    def test_ecs_generates_aws_ecs_cluster(self):
        """ECS service generates an aws_ecs_cluster resource."""
        arch = _make_architecture(["ECS"])
        result = generate_template(arch)
        assert 'resource "aws_ecs_cluster"' in result

    def test_cloudfront_generates_aws_cloudfront_distribution(self):
        """CloudFront service generates an aws_cloudfront_distribution resource."""
        arch = _make_architecture(["CloudFront"])
        result = generate_template(arch)
        assert 'resource "aws_cloudfront_distribution"' in result

    def test_api_gateway_generates_aws_apigatewayv2_api(self):
        """API Gateway service generates an aws_apigatewayv2_api resource."""
        arch = _make_architecture(["API Gateway"])
        result = generate_template(arch)
        assert 'resource "aws_apigatewayv2_api"' in result

    def test_elasticache_generates_aws_elasticache_cluster(self):
        """ElastiCache service generates an aws_elasticache_cluster resource."""
        arch = _make_architecture(["ElastiCache"])
        result = generate_template(arch)
        assert 'resource "aws_elasticache_cluster"' in result

    def test_sqs_generates_aws_sqs_queue(self):
        """SQS service generates an aws_sqs_queue resource."""
        arch = _make_architecture(["SQS"])
        result = generate_template(arch)
        assert 'resource "aws_sqs_queue"' in result

    def test_sns_generates_aws_sns_topic(self):
        """SNS service generates an aws_sns_topic resource."""
        arch = _make_architecture(["SNS"])
        result = generate_template(arch)
        assert 'resource "aws_sns_topic"' in result

    def test_cloudwatch_generates_aws_cloudwatch_log_group(self):
        """CloudWatch service generates an aws_cloudwatch_log_group resource."""
        arch = _make_architecture(["CloudWatch"])
        result = generate_template(arch)
        assert 'resource "aws_cloudwatch_log_group"' in result

    def test_unknown_service_generates_comment(self):
        """Unknown service type generates a TODO comment."""
        arch = _make_architecture(["CustomMagicService"])
        result = generate_template(arch)
        assert "# TODO:" in result
        assert "CustomMagicService" in result


# --- Unit Tests: Naming and Tagging ---


class TestTerraformNamingAndTagging:
    """Tests verifying naming conventions and tagging best practices."""

    def test_resource_name_is_lowercase_underscore(self):
        """Resource names use lowercase_underscore convention."""
        arch = _make_architecture(["API Gateway"])
        result = generate_template(arch)
        assert '"api_gateway"' in result

    def test_tags_include_name(self):
        """Resources include a Name tag."""
        arch = _make_architecture(["EC2"])
        result = generate_template(arch)
        assert "Name" in result

    def test_tags_include_environment(self):
        """Resources include an Environment tag."""
        arch = _make_architecture(["EC2"])
        result = generate_template(arch)
        assert "Environment" in result

    def test_tags_include_managed_by_terraform(self):
        """Resources include a ManagedBy = terraform tag."""
        arch = _make_architecture(["EC2"])
        result = generate_template(arch)
        assert "ManagedBy" in result
        assert '"terraform"' in result

    def test_purpose_comment_before_resource(self):
        """Each resource has a comment explaining its purpose."""
        service = _make_service("EC2", purpose="Hosts the web application")
        arch = _make_architecture(services=[service])
        result = generate_template(arch)
        assert "# Hosts the web application" in result

    def test_sanitize_name_spaces(self):
        """_sanitize_name converts spaces to underscores."""
        assert _sanitize_name("API Gateway") == "api_gateway"

    def test_sanitize_name_hyphens(self):
        """_sanitize_name converts hyphens to underscores."""
        assert _sanitize_name("my-service") == "my_service"

    def test_sanitize_name_special_chars(self):
        """_sanitize_name removes special characters."""
        assert _sanitize_name("service@2.0!") == "service20"

    def test_sanitize_name_empty_string(self):
        """_sanitize_name returns 'resource' for empty strings."""
        assert _sanitize_name("") == "resource"
        assert _sanitize_name("   ") == "resource"


# --- Unit Tests: Configuration Passthrough ---


class TestTerraformConfiguration:
    """Tests verifying configuration values are used in resource definitions."""

    def test_ec2_custom_instance_type(self):
        """EC2 resource uses custom instance_type from configuration."""
        service = _make_service("EC2", configuration={"instance_type": "m5.large"})
        arch = _make_architecture(services=[service])
        result = generate_template(arch)
        assert "m5.large" in result

    def test_rds_custom_engine(self):
        """RDS resource uses custom engine from configuration."""
        service = _make_service("RDS", configuration={"engine": "mysql"})
        arch = _make_architecture(services=[service])
        result = generate_template(arch)
        assert "mysql" in result

    def test_vpc_custom_cidr(self):
        """VPC resource uses custom cidr_block from configuration."""
        service = _make_service("VPC", configuration={"cidr_block": "172.16.0.0/16"})
        arch = _make_architecture(services=[service])
        result = generate_template(arch)
        assert "172.16.0.0/16" in result

    def test_lambda_custom_runtime(self):
        """Lambda resource uses custom runtime from configuration."""
        service = _make_service("Lambda", configuration={"runtime": "nodejs20.x"})
        arch = _make_architecture(services=[service])
        result = generate_template(arch)
        assert "nodejs20.x" in result


# --- Unit Tests: Multi-Service Architecture ---


class TestTerraformMultiService:
    """Tests for architectures with multiple services."""

    def test_all_services_have_resources(self):
        """Each service in the architecture produces a resource or comment."""
        services = ["VPC", "EC2", "RDS", "S3", "Lambda"]
        arch = _make_architecture(services)
        result = generate_template(arch)
        # Each known service type should produce a resource block
        assert 'resource "aws_vpc"' in result
        assert 'resource "aws_instance"' in result
        assert 'resource "aws_db_instance"' in result
        assert 'resource "aws_s3_bucket"' in result
        assert 'resource "aws_lambda_function"' in result

    def test_duplicate_service_names_get_unique_resource_names(self):
        """Duplicate service names result in unique resource identifiers."""
        arch = _make_architecture(["S3", "S3"])
        result = generate_template(arch)
        assert '"s3"' in result
        assert '"s3_1"' in result

    def test_multiple_services_single_provider(self):
        """Multiple services share a single provider block."""
        arch = _make_architecture(["VPC", "EC2", "RDS"])
        result = generate_template(arch)
        # Only one provider block
        assert result.count('provider "aws"') == 1


# --- Tests: Phase 5 deployment fixes (RDS / S3 / CloudWatch) ---


class TestDeploymentFixes:
    """Tests verifying generated Terraform deploys successfully."""

    def test_rds_includes_mandatory_username(self):
        """RDS resource includes the mandatory username field."""
        arch = _make_architecture(["RDS"])
        result = generate_template(arch)
        assert "username" in result
        assert "var.db_username" in result

    def test_rds_includes_password(self):
        """RDS resource sets a password (via random_password, not hardcoded)."""
        arch = _make_architecture(["RDS"])
        result = generate_template(arch)
        assert "password" in result
        assert "random_password.db.result" in result
        assert 'resource "random_password" "db"' in result

    def test_rds_includes_engine_and_skip_final_snapshot(self):
        """RDS resource includes engine and skip_final_snapshot."""
        arch = _make_architecture(["RDS"])
        result = generate_template(arch)
        assert 'engine              = "postgres"' in result
        assert "skip_final_snapshot = true" in result

    def test_rds_includes_db_name(self):
        """RDS resource includes a valid alphanumeric db_name."""
        arch = _make_architecture(["RDS"])
        result = generate_template(arch)
        assert "db_name" in result

    def test_rds_declares_db_username_variable(self):
        """A db_username variable is declared when RDS is present."""
        arch = _make_architecture(["RDS"])
        result = generate_template(arch)
        assert 'variable "db_username"' in result

    def test_s3_bucket_name_is_unique(self):
        """S3 bucket name uses random_id suffix for global uniqueness."""
        arch = _make_architecture(["S3"])
        result = generate_template(arch)
        assert "random_id.bucket_suffix.hex" in result
        assert 'resource "random_id" "bucket_suffix"' in result
        # Never the old fixed name
        assert 'bucket = "s3-bucket"' not in result

    def test_s3_bucket_includes_project_name(self):
        """S3 bucket name incorporates the project_name variable."""
        arch = _make_architecture(["S3"])
        result = generate_template(arch)
        assert "var.project_name" in result

    def test_cloudwatch_log_group_is_project_scoped(self):
        """CloudWatch log group uses /aws/cloudpilot/<project> prefix, not /aws/cloudwatch."""
        arch = _make_architecture(["CloudWatch"])
        result = generate_template(arch)
        assert "/aws/cloudpilot/" in result
        assert '"/aws/cloudwatch"' not in result

    def test_random_provider_declared_when_needed(self):
        """hashicorp/random provider is declared when S3 or RDS present."""
        arch = _make_architecture(["S3", "RDS"])
        result = generate_template(arch)
        assert 'source  = "hashicorp/random"' in result

    def test_random_provider_absent_when_not_needed(self):
        """random provider not declared when no S3/RDS."""
        arch = _make_architecture(["Lambda", "DynamoDB"])
        result = generate_template(arch)
        assert 'source  = "hashicorp/random"' not in result

    def test_project_name_variable_always_present(self):
        """project_name variable is always declared."""
        arch = _make_architecture(["Lambda"])
        result = generate_template(arch)
        assert 'variable "project_name"' in result

    def test_custom_project_name_used(self):
        """Custom project_name default is reflected in the variable block."""
        arch = _make_architecture(["S3"])
        result = generate_template(arch, project_name="shopeasy")
        assert 'default     = "shopeasy"' in result

    def test_no_random_password_when_no_rds(self):
        """random_password is only emitted when RDS is present."""
        arch = _make_architecture(["S3"])
        result = generate_template(arch)
        assert 'resource "random_password"' not in result
