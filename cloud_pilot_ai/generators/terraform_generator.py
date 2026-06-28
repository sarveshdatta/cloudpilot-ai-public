"""Terraform Generator for CloudPilot AI.

Generates syntactically valid Terraform HCL templates for AWS architectures.
Includes AWS provider configuration, resource definitions for core services,
and follows AWS best practices for resource naming and tagging.
"""

from typing import Callable

from cloud_pilot_ai.models.models import AWSArchitecture, AWSServiceDetail


def _sanitize_name(name: str) -> str:
    """Convert a service name to a valid Terraform resource name.

    Uses lowercase_underscore naming convention.
    E.g., "API Gateway" -> "api_gateway", "My RDS Instance" -> "my_rds_instance"
    """
    sanitized = name.lower().strip()
    sanitized = sanitized.replace("-", "_").replace(" ", "_")
    # Remove any characters that aren't alphanumeric or underscore
    sanitized = "".join(c for c in sanitized if c.isalnum() or c == "_")
    # Collapse multiple underscores
    while "__" in sanitized:
        sanitized = sanitized.replace("__", "_")
    # Strip leading/trailing underscores
    sanitized = sanitized.strip("_")
    return sanitized or "resource"


def _generate_provider_block(region: str, need_random: bool) -> str:
    """Generate the terraform and provider blocks.

    Args:
        region: AWS region for the provider.
        need_random: Whether the hashicorp/random provider is required
            (for unique S3 bucket names and generated DB passwords).
    """
    random_provider = ""
    if need_random:
        random_provider = '''
    random = {
      source  = "hashicorp/random"
      version = "~> 3.5"
    }'''

    return f'''terraform {{
  required_providers {{
    aws = {{
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }}{random_provider}
  }}
}}

provider "aws" {{
  region = "{region}"
}}
'''


def _generate_variables(need_rds: bool, project_name: str = "cloudpilot") -> str:
    """Generate input variables for the configuration.

    Always emits `project_name` (used for globally-unique naming and
    project-scoped CloudWatch log groups). Emits a DB username variable
    when RDS is present.
    """
    blocks = [
        'variable "project_name" {',
        '  description = "Project identifier used for unique resource naming."',
        '  type        = string',
        f'  default     = "{project_name}"',
        '}',
    ]
    if need_rds:
        blocks += [
            '',
            'variable "db_username" {',
            '  description = "Master username for the RDS database."',
            '  type        = string',
            '  default     = "cloudpilot_admin"',
            '}',
        ]
    return "\n".join(blocks)


def _generate_random_resources(need_s3: bool, need_rds: bool) -> str:
    """Generate random_id / random_password helper resources.

    - random_id provides a globally-unique suffix for S3 bucket names.
    - random_password generates a secure DB password without hardcoding secrets.
    """
    blocks: list[str] = []
    if need_s3:
        blocks += [
            '# Random suffix to guarantee globally-unique S3 bucket names',
            'resource "random_id" "bucket_suffix" {',
            '  byte_length = 4',
            '}',
        ]
    if need_rds:
        if blocks:
            blocks.append('')
        blocks += [
            '# Securely generated database password (never hardcoded)',
            'resource "random_password" "db" {',
            '  length  = 20',
            '  special = false',
            '}',
        ]
    return "\n".join(blocks)


def _generate_tags(service_name: str) -> str:
    """Generate standard tags block for a resource."""
    return f'''  tags = {{
    Name        = "{service_name}"
    Environment = "production"
    ManagedBy   = "terraform"
  }}'''


def _generate_vpc_resource(service: AWSServiceDetail, resource_name: str, project_name: str) -> str:
    """Generate aws_vpc resource."""
    cidr = service.configuration.get("cidr_block", "10.0.0.0/16")
    lines = [
        f'# {service.purpose}',
        f'resource "aws_vpc" "{resource_name}" {{',
        f'  cidr_block           = "{cidr}"',
        f'  enable_dns_hostnames = true',
        f'  enable_dns_support   = true',
        '',
        _generate_tags(service.name),
        '}',
    ]
    return "\n".join(lines)


def _generate_ec2_resource(service: AWSServiceDetail, resource_name: str, project_name: str) -> str:
    """Generate aws_instance resource."""
    instance_type = service.configuration.get("instance_type", "t3.micro")
    ami = service.configuration.get("ami", "ami-0c55b159cbfafe1f0")
    lines = [
        f'# {service.purpose}',
        f'resource "aws_instance" "{resource_name}" {{',
        f'  ami           = "{ami}"',
        f'  instance_type = "{instance_type}"',
        '',
        _generate_tags(service.name),
        '}',
    ]
    return "\n".join(lines)


def _generate_rds_resource(service: AWSServiceDetail, resource_name: str, project_name: str) -> str:
    """Generate aws_db_instance resource with all mandatory fields.

    Includes engine, username, password (via random_password), db_name,
    and skip_final_snapshot for a valid, deployable PostgreSQL instance.
    """
    engine = service.configuration.get("engine", "postgres")
    instance_class = service.configuration.get("instance_class", "db.t3.micro")
    allocated_storage = service.configuration.get("allocated_storage", 20)
    # db_name must be alphanumeric for PostgreSQL
    db_name = service.configuration.get("db_name", f"{resource_name}db")
    db_name = "".join(c for c in db_name if c.isalnum()) or "appdb"
    lines = [
        f'# {service.purpose}',
        f'resource "aws_db_instance" "{resource_name}" {{',
        f'  engine              = "{engine}"',
        f'  instance_class      = "{instance_class}"',
        f'  allocated_storage   = {allocated_storage}',
        f'  db_name             = "{db_name}"',
        f'  username            = var.db_username',
        f'  password            = random_password.db.result',
        f'  skip_final_snapshot = true',
        f'  publicly_accessible = false',
        '',
        _generate_tags(service.name),
        '}',
    ]
    return "\n".join(lines)


def _generate_s3_resource(service: AWSServiceDetail, resource_name: str, project_name: str) -> str:
    """Generate aws_s3_bucket resource with a globally-unique name.

    Uses random_id suffix so the bucket name never collides across accounts.
    """
    lines = [
        f'# {service.purpose}',
        f'resource "aws_s3_bucket" "{resource_name}" {{',
        f'  bucket = "${{var.project_name}}-{resource_name}-${{random_id.bucket_suffix.hex}}"',
        '',
        _generate_tags(service.name),
        '}',
    ]
    return "\n".join(lines)


def _generate_lambda_resource(service: AWSServiceDetail, resource_name: str, project_name: str) -> str:
    """Generate aws_lambda_function resource (stub)."""
    runtime = service.configuration.get("runtime", "python3.12")
    lines = [
        f'# {service.purpose}',
        f'resource "aws_lambda_function" "{resource_name}" {{',
        f'  function_name = "{resource_name}"',
        f'  runtime       = "{runtime}"',
        f'  handler       = "index.handler"',
        f'  filename      = "lambda_placeholder.zip"',
        f'  role          = "arn:aws:iam::000000000000:role/{resource_name}-role"',
        '',
        _generate_tags(service.name),
        '}',
    ]
    return "\n".join(lines)


def _generate_dynamodb_resource(service: AWSServiceDetail, resource_name: str, project_name: str) -> str:
    """Generate aws_dynamodb_table resource."""
    hash_key = service.configuration.get("hash_key", "id")
    billing_mode = service.configuration.get("billing_mode", "PAY_PER_REQUEST")
    lines = [
        f'# {service.purpose}',
        f'resource "aws_dynamodb_table" "{resource_name}" {{',
        f'  name         = "{resource_name}"',
        f'  billing_mode = "{billing_mode}"',
        f'  hash_key     = "{hash_key}"',
        '',
        f'  attribute {{',
        f'    name = "{hash_key}"',
        f'    type = "S"',
        f'  }}',
        '',
        _generate_tags(service.name),
        '}',
    ]
    return "\n".join(lines)


def _generate_ecs_resource(service: AWSServiceDetail, resource_name: str, project_name: str) -> str:
    """Generate aws_ecs_cluster resource."""
    lines = [
        f'# {service.purpose}',
        f'resource "aws_ecs_cluster" "{resource_name}" {{',
        f'  name = "{resource_name}"',
        '',
        _generate_tags(service.name),
        '}',
    ]
    return "\n".join(lines)


def _generate_cloudfront_resource(service: AWSServiceDetail, resource_name: str, project_name: str) -> str:
    """Generate aws_cloudfront_distribution resource (stub)."""
    lines = [
        f'# {service.purpose}',
        f'resource "aws_cloudfront_distribution" "{resource_name}" {{',
        f'  enabled = true',
        '',
        f'  origin {{',
        f'    domain_name = "example.com"',
        f'    origin_id   = "{resource_name}-origin"',
        '',
        f'    custom_origin_config {{',
        f'      http_port              = 80',
        f'      https_port             = 443',
        f'      origin_protocol_policy = "https-only"',
        f'      origin_ssl_protocols   = ["TLSv1.2"]',
        f'    }}',
        f'  }}',
        '',
        f'  default_cache_behavior {{',
        f'    allowed_methods        = ["GET", "HEAD"]',
        f'    cached_methods         = ["GET", "HEAD"]',
        f'    target_origin_id       = "{resource_name}-origin"',
        f'    viewer_protocol_policy = "redirect-to-https"',
        '',
        f'    forwarded_values {{',
        f'      query_string = false',
        f'      cookies {{',
        f'        forward = "none"',
        f'      }}',
        f'    }}',
        f'  }}',
        '',
        f'  restrictions {{',
        f'    geo_restriction {{',
        f'      restriction_type = "none"',
        f'    }}',
        f'  }}',
        '',
        f'  viewer_certificate {{',
        f'    cloudfront_default_certificate = true',
        f'  }}',
        '',
        _generate_tags(service.name),
        '}',
    ]
    return "\n".join(lines)


def _generate_api_gateway_resource(service: AWSServiceDetail, resource_name: str, project_name: str) -> str:
    """Generate aws_apigatewayv2_api resource."""
    protocol_type = service.configuration.get("protocol_type", "HTTP")
    lines = [
        f'# {service.purpose}',
        f'resource "aws_apigatewayv2_api" "{resource_name}" {{',
        f'  name          = "{resource_name}"',
        f'  protocol_type = "{protocol_type}"',
        '',
        _generate_tags(service.name),
        '}',
    ]
    return "\n".join(lines)


def _generate_elasticache_resource(service: AWSServiceDetail, resource_name: str, project_name: str) -> str:
    """Generate aws_elasticache_cluster resource."""
    engine = service.configuration.get("engine", "redis")
    node_type = service.configuration.get("node_type", "cache.t3.micro")
    num_nodes = service.configuration.get("num_cache_nodes", 1)
    lines = [
        f'# {service.purpose}',
        f'resource "aws_elasticache_cluster" "{resource_name}" {{',
        f'  cluster_id      = "{resource_name}"',
        f'  engine          = "{engine}"',
        f'  node_type       = "{node_type}"',
        f'  num_cache_nodes = {num_nodes}',
        '',
        _generate_tags(service.name),
        '}',
    ]
    return "\n".join(lines)


def _generate_sqs_resource(service: AWSServiceDetail, resource_name: str, project_name: str) -> str:
    """Generate aws_sqs_queue resource."""
    lines = [
        f'# {service.purpose}',
        f'resource "aws_sqs_queue" "{resource_name}" {{',
        f'  name = "{resource_name}"',
        '',
        _generate_tags(service.name),
        '}',
    ]
    return "\n".join(lines)


def _generate_sns_resource(service: AWSServiceDetail, resource_name: str, project_name: str) -> str:
    """Generate aws_sns_topic resource."""
    lines = [
        f'# {service.purpose}',
        f'resource "aws_sns_topic" "{resource_name}" {{',
        f'  name = "{resource_name}"',
        '',
        _generate_tags(service.name),
        '}',
    ]
    return "\n".join(lines)


def _generate_cloudwatch_resource(service: AWSServiceDetail, resource_name: str, project_name: str) -> str:
    """Generate aws_cloudwatch_log_group resource with a project-scoped name.

    Uses /aws/cloudpilot/<project_name>/<resource> to avoid collisions with
    existing generic log groups in the account.
    """
    retention = service.configuration.get("retention_in_days", 30)
    lines = [
        f'# {service.purpose}',
        f'resource "aws_cloudwatch_log_group" "{resource_name}" {{',
        f'  name              = "/aws/cloudpilot/${{var.project_name}}/{resource_name}"',
        f'  retention_in_days = {retention}',
        '',
        _generate_tags(service.name),
        '}',
    ]
    return "\n".join(lines)


# Type alias for resource generator functions
_ResourceGenerator = Callable[[AWSServiceDetail, str, str], str]

# Mapping of service name keywords to generator functions
_RESOURCE_GENERATORS: dict[str, _ResourceGenerator] = {
    "vpc": _generate_vpc_resource,
    "ec2": _generate_ec2_resource,
    "rds": _generate_rds_resource,
    "aurora": _generate_rds_resource,
    "s3": _generate_s3_resource,
    "lambda": _generate_lambda_resource,
    "dynamodb": _generate_dynamodb_resource,
    "ecs": _generate_ecs_resource,
    "cloudfront": _generate_cloudfront_resource,
    "api gateway": _generate_api_gateway_resource,
    "apigateway": _generate_api_gateway_resource,
    "api_gateway": _generate_api_gateway_resource,
    "elasticache": _generate_elasticache_resource,
    "redis": _generate_elasticache_resource,
    "sqs": _generate_sqs_resource,
    "sns": _generate_sns_resource,
    "cloudwatch": _generate_cloudwatch_resource,
}


def _find_generator(service_name: str) -> _ResourceGenerator | None:
    """Find the appropriate resource generator for a service name."""
    name_lower = service_name.lower()
    for keyword, generator in _RESOURCE_GENERATORS.items():
        if keyword in name_lower:
            return generator
    return None


def _generate_unknown_resource(service: AWSServiceDetail, resource_name: str, project_name: str) -> str:
    """Generate a comment placeholder for unknown service types."""
    lines = [
        f'# {service.purpose}',
        f'# TODO: Add resource definition for "{service.name}"',
        f'# Service purpose: {service.purpose}',
        f'# No built-in Terraform mapping for this service type.',
    ]
    return "\n".join(lines)


def generate_template(architecture: AWSArchitecture, project_name: str = "cloudpilot") -> str:
    """Generate a Terraform HCL template for the given AWS architecture.

    Produces a complete Terraform configuration with:
    - Required providers block (hashicorp/aws ~> 5.0, hashicorp/random when needed)
    - AWS provider configured with the architecture's region
    - Input variables (project_name, db_username when RDS present)
    - random_id / random_password helper resources when needed
    - Resource definitions for each service in the architecture
    - Standard tags (Name, Environment, ManagedBy) on all resources
    - Comments explaining each resource's purpose

    For unknown service types, a comment placeholder is generated.

    Args:
        architecture: The AWS architecture to generate Terraform for.
        project_name: Project identifier used for unique resource naming
            (default: "cloudpilot"). Surfaced as a Terraform variable default.

    Returns:
        A string containing valid Terraform HCL configuration.
    """
    sections: list[str] = []

    # Detect which service categories are present (drives unique-naming helpers)
    def _has(*keywords: str) -> bool:
        for svc in architecture.services:
            name_lower = svc.name.lower()
            if any(kw in name_lower for kw in keywords):
                return True
        return False

    need_s3 = _has("s3")
    need_rds = _has("rds", "aurora")
    need_random = need_s3 or need_rds

    # Provider configuration
    sections.append(_generate_provider_block(architecture.region, need_random))

    # Input variables
    sections.append(_generate_variables(need_rds, project_name))

    # Random helper resources (unique S3 names, generated DB password)
    if need_random:
        sections.append(_generate_random_resources(need_s3, need_rds))

    # Track resource names to avoid duplicates
    used_names: set[str] = set()

    # Generate resources for each service
    for service in architecture.services:
        resource_name = _sanitize_name(service.name)

        # Ensure unique resource names
        original_name = resource_name
        counter = 1
        while resource_name in used_names:
            resource_name = f"{original_name}_{counter}"
            counter += 1
        used_names.add(resource_name)

        # Find the appropriate generator
        generator = _find_generator(service.name)
        if generator:
            resource_hcl = generator(service, resource_name, project_name)
        else:
            resource_hcl = _generate_unknown_resource(service, resource_name, project_name)

        sections.append(resource_hcl)

    return "\n\n".join(sections) + "\n"
