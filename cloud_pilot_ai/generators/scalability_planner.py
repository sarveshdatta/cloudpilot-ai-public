"""Scalability Planner for CloudPilot AI.

Generates a three-tier scalability plan based on the current architecture and cost estimate.
Each tier describes service changes needed to handle increasing scale, with strictly
increasing estimated monthly costs across tiers.
"""

from cloud_pilot_ai.models.models import (
    AWSArchitecture,
    CostEstimate,
    ScalabilityPlan,
    ScalabilityTier,
)


def _has_service(architecture: AWSArchitecture, *keywords: str) -> bool:
    """Check if any service in the architecture matches the given keywords."""
    for service in architecture.services:
        name_lower = service.name.lower()
        if any(kw in name_lower for kw in keywords):
            return True
    return False


def _generate_small_startup_changes(architecture: AWSArchitecture) -> list[str]:
    """Generate service changes for the Small Startup tier.

    Recommends minimal, cost-effective configurations suitable for early-stage
    startups with low traffic.
    """
    changes: list[str] = []

    if _has_service(architecture, "ec2", "ecs", "eks", "fargate"):
        changes.append("Use smaller instance sizes (t3.micro/t3.small) for compute services")

    if _has_service(architecture, "rds", "aurora"):
        changes.append("Use single-AZ RDS with db.t3.micro instance class")

    if _has_service(architecture, "elasticache"):
        changes.append("Use single-node ElastiCache with cache.t3.micro instance")

    if _has_service(architecture, "s3"):
        changes.append("Use S3 Intelligent-Tiering for automatic cost optimization")

    if _has_service(architecture, "lambda"):
        changes.append("Configure Lambda with minimum memory (128-256 MB) and short timeouts")

    if _has_service(architecture, "cloudfront"):
        changes.append("Use CloudFront with price class restricted to lowest-cost regions")

    if _has_service(architecture, "dynamodb"):
        changes.append("Use DynamoDB on-demand capacity mode to avoid over-provisioning")

    if _has_service(architecture, "api gateway", "apigateway"):
        changes.append("Use API Gateway with throttling limits to control costs")

    # Always provide at least one general recommendation
    if not changes:
        changes.append("Deploy in a single availability zone to minimize costs")
        changes.append("Use AWS Free Tier eligible services where possible")

    return changes


def _generate_growing_startup_changes(architecture: AWSArchitecture) -> list[str]:
    """Generate service changes for the Growing Startup tier.

    Recommends scaling improvements for startups experiencing growth: multi-AZ,
    caching layers, read replicas, and CDN.
    """
    changes: list[str] = []

    if _has_service(architecture, "ec2", "ecs", "eks", "fargate"):
        changes.append("Scale to multi-AZ deployment with auto-scaling groups (t3.medium/t3.large)")

    if _has_service(architecture, "rds", "aurora"):
        changes.append("Enable Multi-AZ RDS with read replicas for read-heavy workloads")

    if _has_service(architecture, "elasticache"):
        changes.append("Add ElastiCache Redis cluster with multi-AZ replication for session/data caching")
    else:
        changes.append("Add ElastiCache Redis for application-level caching and session management")

    if _has_service(architecture, "s3"):
        changes.append("Enable S3 Transfer Acceleration and cross-region replication for critical data")

    if _has_service(architecture, "lambda"):
        changes.append("Increase Lambda memory (512 MB-1 GB) and add provisioned concurrency for latency-sensitive paths")

    if _has_service(architecture, "cloudfront"):
        changes.append("Expand CloudFront to all edge locations with custom caching policies")
    else:
        changes.append("Add CloudFront CDN for static asset delivery and API acceleration")

    if _has_service(architecture, "dynamodb"):
        changes.append("Switch DynamoDB to provisioned capacity with auto-scaling and DAX for caching")

    if _has_service(architecture, "api gateway", "apigateway"):
        changes.append("Enable API Gateway caching and increase throttle limits")

    if _has_service(architecture, "sqs", "sns"):
        changes.append("Add dead-letter queues and increase message retention for reliability")

    # Always include at least one general recommendation
    if not changes:
        changes.append("Deploy across multiple availability zones for high availability")
        changes.append("Add application-level caching layer to reduce database load")
        changes.append("Implement CDN for static content delivery")

    return changes


def _generate_enterprise_changes(architecture: AWSArchitecture) -> list[str]:
    """Generate service changes for the Enterprise tier.

    Recommends full enterprise-grade infrastructure: multi-region, advanced caching,
    dedicated instances, comprehensive monitoring, and disaster recovery.
    """
    changes: list[str] = []

    if _has_service(architecture, "ec2", "ecs", "eks", "fargate"):
        changes.append("Deploy across multiple regions with dedicated/reserved instances and global load balancing")

    if _has_service(architecture, "rds", "aurora"):
        changes.append("Upgrade to Aurora Global Database with multi-region read replicas and automated failover")

    if _has_service(architecture, "elasticache"):
        changes.append("Scale ElastiCache to global datastore with multi-region replication and larger node types")

    if _has_service(architecture, "s3"):
        changes.append("Enable S3 multi-region access points with replication and Object Lock for compliance")

    if _has_service(architecture, "lambda"):
        changes.append("Deploy Lambda@Edge for global low-latency execution with maximum memory allocation")

    if _has_service(architecture, "cloudfront"):
        changes.append("Enable CloudFront with Shield Advanced and WAF for DDoS protection")

    if _has_service(architecture, "dynamodb"):
        changes.append("Enable DynamoDB Global Tables for multi-region active-active replication")

    if _has_service(architecture, "api gateway", "apigateway"):
        changes.append("Deploy API Gateway across regions with Route 53 latency-based routing")

    # Enterprise-wide recommendations
    changes.append("Implement comprehensive disaster recovery with multi-region failover (RPO < 1 min, RTO < 5 min)")
    changes.append("Add advanced monitoring with CloudWatch cross-account observability and automated incident response")

    if not _has_service(architecture, "waf"):
        changes.append("Add AWS WAF and Shield Advanced for enterprise-grade security perimeter")

    return changes


def generate_plan(architecture: AWSArchitecture, cost_estimate: CostEstimate) -> ScalabilityPlan:
    """Generate a three-tier scalability plan based on architecture and current costs.

    The plan provides a growth roadmap with three tiers:
    - Small Startup: Cost-optimized minimal configuration
    - Growing Startup: Scaled for growth with HA and caching
    - Enterprise: Full multi-region enterprise-grade infrastructure

    Each tier has strictly increasing estimated monthly costs.

    Args:
        architecture: The current AWS architecture.
        cost_estimate: The current cost estimate for the architecture.

    Returns:
        ScalabilityPlan with exactly three tiers, each having non-empty
        services_changes and strictly increasing estimated_monthly_cost.
    """
    base_cost = cost_estimate.monthly_total

    # Ensure a minimum base cost so multipliers produce meaningful differences
    effective_base = max(base_cost, 100.0)

    # Small Startup: approximately 0.5-0.8x the current cost (optimized down)
    small_cost = round(effective_base * 0.6, 2)

    # Growing Startup: approximately 2-3x the current cost
    growing_cost = round(effective_base * 2.5, 2)

    # Enterprise: approximately 6-10x the current cost
    enterprise_cost = round(effective_base * 7.0, 2)

    # Ensure strictly increasing costs
    if small_cost >= growing_cost:
        growing_cost = small_cost + 1000.0
    if growing_cost >= enterprise_cost:
        enterprise_cost = growing_cost + 5000.0

    small_tier = ScalabilityTier(
        name="Small Startup",
        services_changes=_generate_small_startup_changes(architecture),
        estimated_monthly_cost=small_cost,
    )

    growing_tier = ScalabilityTier(
        name="Growing Startup",
        services_changes=_generate_growing_startup_changes(architecture),
        estimated_monthly_cost=growing_cost,
    )

    enterprise_tier = ScalabilityTier(
        name="Enterprise",
        services_changes=_generate_enterprise_changes(architecture),
        estimated_monthly_cost=enterprise_cost,
    )

    return ScalabilityPlan(tiers=[small_tier, growing_tier, enterprise_tier])
