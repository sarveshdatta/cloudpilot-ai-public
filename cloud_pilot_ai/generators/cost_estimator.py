"""Cost Estimator for CloudPilot AI.

Estimates AWS service costs in Indian Rupees (INR) based on service configurations
and traffic/usage patterns. Provides per-service monthly breakdown with calculation basis.
"""

from cloud_pilot_ai.models.models import AWSServiceDetail, CostEstimate, ServiceCost

# Approximate USD to INR conversion rate
_USD_TO_INR = 83.0

# Base monthly cost estimates in USD for common AWS services.
# These are rough estimates for typical startup workloads.
_BASE_COSTS_USD: dict[str, float] = {
    "lambda": 5.0,
    "ec2": 30.0,
    "rds": 50.0,
    "s3": 5.0,
    "dynamodb": 15.0,
    "api gateway": 10.0,
    "apigateway": 10.0,
    "cloudfront": 10.0,
    "ecs": 40.0,
    "ecs fargate": 40.0,
    "fargate": 40.0,
    "elasticache": 30.0,
    "sqs": 3.0,
    "sns": 2.0,
    "cognito": 5.0,
    "route 53": 2.0,
    "route53": 2.0,
    "cloudwatch": 8.0,
    "cloudtrail": 3.0,
    "secrets manager": 2.0,
    "waf": 10.0,
    "elb": 20.0,
    "alb": 20.0,
    "nlb": 20.0,
    "eks": 75.0,
    "ecr": 3.0,
    "kinesis": 25.0,
    "redshift": 60.0,
    "opensearch": 45.0,
    "elasticsearch": 45.0,
    "aurora": 60.0,
    "eventbridge": 3.0,
    "step functions": 5.0,
    "ses": 2.0,
    "amplify": 10.0,
    "appsync": 8.0,
    "glue": 20.0,
    "athena": 5.0,
    "sagemaker": 80.0,
    "iot core": 15.0,
    "msk": 50.0,
    "elasticbeanstalk": 25.0,
    "elastic beanstalk": 25.0,
    "codepipeline": 5.0,
    "codebuild": 5.0,
    "vpc": 5.0,
}

# Default cost for services not in the lookup table
_DEFAULT_BASE_COST_USD = 10.0


def _lookup_base_cost(service_name: str) -> float:
    """Look up the base monthly cost in USD for a given service name.

    Performs case-insensitive matching against known AWS services.
    Returns a default cost if the service is not found.
    """
    name_lower = service_name.lower().strip()

    # Try exact match first
    if name_lower in _BASE_COSTS_USD:
        return _BASE_COSTS_USD[name_lower]

    # Try prefix/substring matching for services like "Amazon S3" or "AWS Lambda"
    # Strip common AWS prefixes
    stripped = name_lower
    for prefix in ("amazon ", "aws ", "amazon_", "aws_"):
        if stripped.startswith(prefix):
            stripped = stripped[len(prefix):]
            break

    if stripped in _BASE_COSTS_USD:
        return _BASE_COSTS_USD[stripped]

    # Try matching any key as a substring of the service name
    for key, cost in _BASE_COSTS_USD.items():
        if key in name_lower:
            return cost

    return _DEFAULT_BASE_COST_USD


def _compute_traffic_multiplier(service_name: str, traffic: dict) -> float:
    """Compute a cost multiplier based on traffic/usage patterns.

    Higher traffic means higher costs. The multiplier is based on
    common scaling factors for different service types.
    """
    multiplier = 1.0
    name_lower = service_name.lower()

    monthly_users = traffic.get("monthly_users", 0)
    requests_per_day = traffic.get("requests_per_day", 0)
    storage_gb = traffic.get("storage_gb", 0)
    data_transfer_gb = traffic.get("data_transfer_gb", 0)

    # Compute-oriented services scale with requests
    compute_services = ("lambda", "ec2", "ecs", "fargate", "eks", "api gateway", "apigateway", "alb", "elb", "nlb")
    if any(svc in name_lower for svc in compute_services):
        if requests_per_day > 100000:
            multiplier = 3.0
        elif requests_per_day > 10000:
            multiplier = 1.5
        elif requests_per_day > 1000:
            multiplier = 1.2

    # Storage services scale with storage
    storage_services = ("s3", "dynamodb", "rds", "aurora", "redshift", "opensearch", "elasticsearch")
    if any(svc in name_lower for svc in storage_services):
        if storage_gb > 1000:
            multiplier = max(multiplier, 3.0)
        elif storage_gb > 100:
            multiplier = max(multiplier, 2.0)
        elif storage_gb > 10:
            multiplier = max(multiplier, 1.3)

    # CDN/transfer services scale with data transfer
    transfer_services = ("cloudfront", "s3", "alb", "elb", "nlb")
    if any(svc in name_lower for svc in transfer_services):
        if data_transfer_gb > 1000:
            multiplier = max(multiplier, 2.5)
        elif data_transfer_gb > 100:
            multiplier = max(multiplier, 1.5)

    # User-scaling services (auth, notifications)
    user_services = ("cognito", "ses", "sns", "sqs")
    if any(svc in name_lower for svc in user_services):
        if monthly_users > 100000:
            multiplier = max(multiplier, 2.0)
        elif monthly_users > 10000:
            multiplier = max(multiplier, 1.5)

    return multiplier


def _build_calculation_basis(service_name: str, traffic: dict, multiplier: float) -> str:
    """Build a human-readable calculation basis string referencing traffic."""
    name_lower = service_name.lower()
    parts: list[str] = []

    monthly_users = traffic.get("monthly_users", 0)
    requests_per_day = traffic.get("requests_per_day", 0)
    storage_gb = traffic.get("storage_gb", 0)
    data_transfer_gb = traffic.get("data_transfer_gb", 0)

    compute_services = ("lambda", "ec2", "ecs", "fargate", "eks", "api gateway", "apigateway", "alb", "elb", "nlb")
    storage_services = ("s3", "dynamodb", "rds", "aurora", "redshift", "opensearch", "elasticsearch")
    transfer_services = ("cloudfront", "s3", "alb", "elb", "nlb")
    user_services = ("cognito", "ses", "sns", "sqs")

    if any(svc in name_lower for svc in compute_services) and requests_per_day > 0:
        parts.append(f"{requests_per_day} requests/day")

    if any(svc in name_lower for svc in storage_services) and storage_gb > 0:
        parts.append(f"{storage_gb} GB storage")

    if any(svc in name_lower for svc in transfer_services) and data_transfer_gb > 0:
        parts.append(f"{data_transfer_gb} GB data transfer/month")

    if any(svc in name_lower for svc in user_services) and monthly_users > 0:
        parts.append(f"{monthly_users} monthly users")

    if parts:
        traffic_desc = ", ".join(parts)
        return f"Based on {traffic_desc} with {multiplier:.1f}x scaling factor"

    return f"Base cost estimate for {service_name} at standard usage tier"


def estimate_costs(services: list[AWSServiceDetail], traffic: dict) -> CostEstimate:
    """Estimate monthly AWS costs in INR for the given services and traffic profile.

    Args:
        services: List of AWS services in the architecture.
        traffic: Traffic/usage profile dict. May contain keys like:
            - monthly_users: int
            - requests_per_day: int
            - storage_gb: int/float
            - data_transfer_gb: int/float

    Returns:
        CostEstimate with currency "INR", monthly total, and per-service breakdown.
    """
    breakdown: list[ServiceCost] = []

    for service in services:
        base_cost_usd = _lookup_base_cost(service.name)
        multiplier = _compute_traffic_multiplier(service.name, traffic)
        monthly_cost_inr = round(base_cost_usd * multiplier * _USD_TO_INR, 2)

        # Ensure positive cost (minimum ₹100)
        monthly_cost_inr = max(monthly_cost_inr, 100.0)

        calculation_basis = _build_calculation_basis(service.name, traffic, multiplier)

        breakdown.append(
            ServiceCost(
                service_name=service.name,
                monthly_cost=monthly_cost_inr,
                calculation_basis=calculation_basis,
            )
        )

    monthly_total = round(sum(sc.monthly_cost for sc in breakdown), 2)

    return CostEstimate(
        currency="INR",
        monthly_total=monthly_total,
        breakdown=breakdown,
    )
