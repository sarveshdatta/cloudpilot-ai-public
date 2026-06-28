"""Security Advisor for CloudPilot AI.

Generates security recommendations across seven domains based on the AWS architecture
and compliance requirements. Includes DPDP Act considerations when Indian user data
is involved (region ap-south-1 or compliance list contains "DPDP").
"""

from cloud_pilot_ai.models.models import AWSArchitecture, SecurityRecommendations


def _has_service(architecture: AWSArchitecture, *keywords: str) -> bool:
    """Check if any service in the architecture matches the given keywords."""
    for service in architecture.services:
        name_lower = service.name.lower()
        if any(kw in name_lower for kw in keywords):
            return True
    return False


def _generate_iam_recommendations(architecture: AWSArchitecture) -> list[str]:
    """Generate IAM recommendations applying least-privilege principle."""
    recommendations = [
        "Apply least-privilege principle: grant only permissions required for each role",
        "Use IAM roles instead of long-term access keys for service-to-service communication",
        "Enable MFA for all IAM users with console access",
    ]

    if _has_service(architecture, "lambda"):
        recommendations.append(
            "Scope Lambda execution roles to only the specific resources they need to access"
        )

    if _has_service(architecture, "ec2", "ecs", "eks", "fargate"):
        recommendations.append(
            "Use instance profiles with minimal permissions instead of embedding credentials"
        )

    if _has_service(architecture, "s3"):
        recommendations.append(
            "Use S3 bucket policies with explicit deny for unauthorized principals"
        )

    if _has_service(architecture, "rds", "aurora", "dynamodb"):
        recommendations.append(
            "Restrict database access to specific IAM roles and security groups only"
        )

    return recommendations


def _generate_encryption_recommendations(architecture: AWSArchitecture) -> list[str]:
    """Generate encryption recommendations for data at rest and in transit."""
    recommendations = [
        "Enable encryption at rest for all data stores using AWS KMS managed keys",
        "Enforce TLS 1.2+ for all data in transit",
    ]

    if _has_service(architecture, "s3"):
        recommendations.append(
            "Enable default S3 bucket encryption with SSE-KMS and block public access"
        )

    if _has_service(architecture, "rds", "aurora"):
        recommendations.append(
            "Enable RDS storage encryption and enforce SSL connections to database instances"
        )

    if _has_service(architecture, "dynamodb"):
        recommendations.append(
            "Enable DynamoDB encryption at rest with AWS-managed or customer-managed KMS keys"
        )

    if _has_service(architecture, "ebs", "ec2"):
        recommendations.append("Enable EBS volume encryption by default in the account")

    if _has_service(architecture, "sqs", "sns"):
        recommendations.append(
            "Enable server-side encryption for SQS queues and SNS topics"
        )

    return recommendations


def _generate_vpc_recommendations(architecture: AWSArchitecture) -> list[str]:
    """Generate VPC configuration recommendations."""
    recommendations = [
        "Deploy resources in private subnets; use NAT gateways for outbound internet access",
        "Use VPC flow logs for network traffic monitoring and anomaly detection",
    ]

    if _has_service(architecture, "rds", "aurora", "elasticache", "dynamodb"):
        recommendations.append(
            "Place database instances in isolated private subnets with no internet route"
        )

    if _has_service(architecture, "lambda"):
        recommendations.append(
            "Deploy Lambda functions inside VPC when they need access to private resources"
        )

    if _has_service(architecture, "alb", "elb", "nlb", "cloudfront"):
        recommendations.append(
            "Place load balancers in public subnets; backend services in private subnets"
        )

    if len(architecture.availability_zones) > 1:
        recommendations.append(
            "Distribute subnets across multiple availability zones for resilience"
        )

    return recommendations


def _generate_security_groups_recommendations(architecture: AWSArchitecture) -> list[str]:
    """Generate security group recommendations."""
    recommendations = [
        "Follow least-privilege for security groups: allow only required ports and source IPs",
        "Avoid using 0.0.0.0/0 in inbound rules; restrict to known CIDR blocks",
    ]

    if _has_service(architecture, "rds", "aurora", "elasticache"):
        recommendations.append(
            "Restrict database security groups to accept traffic only from application-tier security groups"
        )

    if _has_service(architecture, "ec2", "ecs", "eks"):
        recommendations.append(
            "Use separate security groups for each tier (web, app, data) to enforce segmentation"
        )

    if _has_service(architecture, "alb", "elb", "nlb"):
        recommendations.append(
            "Limit load balancer security groups to HTTPS (443) inbound from the internet"
        )

    return recommendations


def _generate_secrets_management_recommendations(architecture: AWSArchitecture) -> list[str]:
    """Generate secrets management recommendations."""
    recommendations = [
        "Use AWS Secrets Manager to store and rotate database credentials, API keys, and tokens",
        "Enable automatic rotation for all secrets with appropriate rotation intervals",
    ]

    if _has_service(architecture, "rds", "aurora"):
        recommendations.append(
            "Configure automatic rotation for RDS master credentials via Secrets Manager"
        )

    if _has_service(architecture, "lambda", "ecs", "eks", "ec2"):
        recommendations.append(
            "Retrieve secrets at runtime from Secrets Manager; never hardcode in code or environment variables"
        )

    return recommendations


def _generate_auditing_recommendations(architecture: AWSArchitecture) -> list[str]:
    """Generate auditing recommendations."""
    recommendations = [
        "Enable AWS CloudTrail in all regions for comprehensive API activity logging",
        "Store CloudTrail logs in a dedicated S3 bucket with restricted access and log file integrity validation",
    ]

    if _has_service(architecture, "s3"):
        recommendations.append(
            "Enable S3 access logging for buckets containing sensitive data"
        )

    if _has_service(architecture, "rds", "aurora"):
        recommendations.append(
            "Enable database audit logging (RDS Audit Logs or Aurora Advanced Auditing)"
        )

    if _has_service(architecture, "lambda", "api gateway", "apigateway"):
        recommendations.append(
            "Enable API Gateway access logging and Lambda invocation logging"
        )

    return recommendations


def _generate_monitoring_recommendations(architecture: AWSArchitecture) -> list[str]:
    """Generate monitoring recommendations."""
    recommendations = [
        "Configure CloudWatch alarms for critical metrics: CPU, memory, error rates, latency",
        "Set up CloudWatch dashboards for real-time visibility into system health",
    ]

    if _has_service(architecture, "lambda"):
        recommendations.append(
            "Monitor Lambda duration, errors, throttles, and concurrent executions"
        )

    if _has_service(architecture, "rds", "aurora"):
        recommendations.append(
            "Monitor database connections, read/write latency, and storage utilization"
        )

    if _has_service(architecture, "ecs", "eks", "ec2"):
        recommendations.append(
            "Enable Container Insights or detailed EC2 monitoring for compute resource metrics"
        )

    if _has_service(architecture, "alb", "elb", "nlb"):
        recommendations.append(
            "Monitor load balancer 5xx error rates and target group health checks"
        )

    return recommendations


def _generate_dpdp_recommendations(architecture: AWSArchitecture) -> list[str]:
    """Generate DPDP Act compliance recommendations for Indian data."""
    recommendations = [
        "Implement data localization: store Indian user personal data within India (ap-south-1 region)",
        "Establish consent management mechanisms for collecting and processing personal data",
        "Implement data retention policies with automated deletion after purpose fulfillment",
        "Provide data principal rights: access, correction, and erasure capabilities",
        "Maintain records of processing activities as required by the DPDP Act",
        "Implement breach notification procedures within the mandated 72-hour timeline",
    ]

    if _has_service(architecture, "s3", "rds", "dynamodb", "aurora"):
        recommendations.append(
            "Ensure all data stores containing personal data are in ap-south-1 with encryption enabled"
        )

    return recommendations


def _requires_dpdp_compliance(architecture: AWSArchitecture, compliance: list[str]) -> bool:
    """Determine if DPDP compliance recommendations are needed.

    Returns True if:
    - The architecture region is ap-south-1 (Mumbai), or
    - The compliance list contains "DPDP" or "dpdp" (case-insensitive match)
    """
    if architecture.region.lower() == "ap-south-1":
        return True

    for item in compliance:
        if item.lower().strip() == "dpdp":
            return True

    return False


def generate_recommendations(
    architecture: AWSArchitecture, compliance: list[str]
) -> SecurityRecommendations:
    """Generate security recommendations for the given AWS architecture.

    Produces recommendations across all seven security domains. When the architecture
    involves Indian data (region ap-south-1 or DPDP in compliance list), includes
    DPDP Act compliance recommendations.

    Args:
        architecture: The AWS architecture to generate recommendations for.
        compliance: List of compliance requirements (e.g., ["DPDP", "HIPAA"]).

    Returns:
        SecurityRecommendations with all seven domains populated and optional
        dpdp_compliance when Indian data is involved.
    """
    iam = _generate_iam_recommendations(architecture)
    encryption = _generate_encryption_recommendations(architecture)
    vpc = _generate_vpc_recommendations(architecture)
    security_groups = _generate_security_groups_recommendations(architecture)
    secrets_management = _generate_secrets_management_recommendations(architecture)
    auditing = _generate_auditing_recommendations(architecture)
    monitoring = _generate_monitoring_recommendations(architecture)

    dpdp_compliance: list[str] | None = None
    if _requires_dpdp_compliance(architecture, compliance):
        dpdp_compliance = _generate_dpdp_recommendations(architecture)

    return SecurityRecommendations(
        iam=iam,
        encryption=encryption,
        vpc=vpc,
        security_groups=security_groups,
        secrets_management=secrets_management,
        auditing=auditing,
        monitoring=monitoring,
        dpdp_compliance=dpdp_compliance,
    )
