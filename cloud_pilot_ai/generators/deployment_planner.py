"""Deployment Planner for CloudPilot AI.

Generates an ordered deployment plan based on service dependencies within an
AWS architecture. Uses topological sort to ensure foundational services
(VPC, IAM, etc.) are deployed before services that depend on them.
"""

from collections import defaultdict, deque

from cloud_pilot_ai.models.models import (
    AWSArchitecture,
    DeploymentPlan,
    DeploymentStep,
)

# Service layer priorities — lower layer number means deployed earlier.
# Services not listed default to layer 3 (compute).
_SERVICE_LAYERS: dict[str, int] = {
    # Layer 0: Foundational infrastructure (always first)
    "vpc": 0,
    "iam": 0,
    "security group": 0,
    "security groups": 0,
    "route 53": 0,
    "route53": 0,
    # Layer 1: Networking and edge
    "alb": 1,
    "nlb": 1,
    "elb": 1,
    "cloudfront": 1,
    "api gateway": 1,
    "apigateway": 1,
    "nat gateway": 1,
    # Layer 2: Data stores and messaging
    "rds": 2,
    "aurora": 2,
    "dynamodb": 2,
    "s3": 2,
    "elasticache": 2,
    "sqs": 2,
    "sns": 2,
    "kinesis": 2,
    "redshift": 2,
    "documentdb": 2,
    "opensearch": 2,
    "elasticsearch": 2,
    # Layer 3: Compute (default)
    "ec2": 3,
    "ecs": 3,
    "eks": 3,
    "lambda": 3,
    "fargate": 3,
    "batch": 3,
    "step functions": 3,
    # Layer 4: Monitoring and observability
    "cloudwatch": 4,
    "cloudtrail": 4,
    "x-ray": 4,
    "config": 4,
}


def _get_service_layer(service_name: str) -> int:
    """Determine the deployment layer for a service based on its name.

    Matches service names case-insensitively against known service keywords.
    Defaults to layer 3 (compute) for unrecognized services.
    """
    name_lower = service_name.lower()
    for keyword, layer in _SERVICE_LAYERS.items():
        if keyword in name_lower:
            return layer
    return 3


def _build_dependency_graph(
    architecture: AWSArchitecture,
) -> tuple[dict[str, set[str]], dict[str, set[str]]]:
    """Build a dependency graph from architecture connections.

    A connection from source → target means target depends on source
    (source must be deployed first for target to work).

    Returns:
        Tuple of (dependencies, dependents) where:
        - dependencies[service] = set of services that must be deployed before it
        - dependents[service] = set of services that depend on it
    """
    dependencies: dict[str, set[str]] = defaultdict(set)
    dependents: dict[str, set[str]] = defaultdict(set)

    # Initialize all services in the graph
    service_names = {s.name for s in architecture.services}
    for name in service_names:
        dependencies.setdefault(name, set())
        dependents.setdefault(name, set())

    # Add explicit connection-based dependencies
    for conn in architecture.connections:
        # source → target means target depends on source
        if conn.source in service_names and conn.target in service_names:
            dependencies[conn.target].add(conn.source)
            dependents[conn.source].add(conn.target)

    return dependencies, dependents


def _topological_sort(
    service_names: list[str],
    dependencies: dict[str, set[str]],
) -> list[str]:
    """Perform a topological sort of services respecting dependencies and layer priority.

    Uses Kahn's algorithm with a priority queue (sorted by layer) to break ties
    deterministically — services with lower layer numbers are deployed first.

    Args:
        service_names: All service names in the architecture.
        dependencies: Map of service → set of services it depends on.

    Returns:
        List of service names in deployment order.
    """
    # Compute in-degree for each service (only counting edges within our service set)
    in_degree: dict[str, int] = {name: 0 for name in service_names}
    for name in service_names:
        for dep in dependencies.get(name, set()):
            if dep in in_degree:
                in_degree[name] += 1

    # Start with services that have no dependencies
    # Sort by (layer, name) for deterministic ordering
    ready = sorted(
        [name for name, deg in in_degree.items() if deg == 0],
        key=lambda n: (_get_service_layer(n), n),
    )
    queue: deque[str] = deque(ready)

    result: list[str] = []

    while queue:
        current = queue.popleft()
        result.append(current)

        # Find services that depend on current and decrement their in-degree
        for name in service_names:
            if current in dependencies.get(name, set()):
                in_degree[name] -= 1
                if in_degree[name] == 0:
                    queue.append(name)

        # Re-sort the queue by layer priority for deterministic ordering
        sorted_queue = sorted(queue, key=lambda n: (_get_service_layer(n), n))
        queue = deque(sorted_queue)

    # Handle any remaining services (in case of cycles — shouldn't happen
    # in well-formed architectures, but handle gracefully)
    remaining = [name for name in service_names if name not in result]
    remaining.sort(key=lambda n: (_get_service_layer(n), n))
    result.extend(remaining)

    return result


def _generate_action(service_name: str) -> str:
    """Generate a deployment action description for a service."""
    name_lower = service_name.lower()

    if any(kw in name_lower for kw in ("vpc", "security group")):
        return f"Create and configure {service_name} with appropriate CIDR blocks and rules"
    elif "iam" in name_lower:
        return f"Configure {service_name} roles and policies with least-privilege access"
    elif any(kw in name_lower for kw in ("route 53", "route53")):
        return f"Set up {service_name} hosted zone and DNS records"
    elif any(kw in name_lower for kw in ("alb", "nlb", "elb")):
        return f"Deploy {service_name} with target groups and health checks"
    elif "cloudfront" in name_lower:
        return f"Configure {service_name} distribution with origin and caching policies"
    elif any(kw in name_lower for kw in ("api gateway", "apigateway")):
        return f"Deploy {service_name} with routes, stages, and integration endpoints"
    elif any(kw in name_lower for kw in ("rds", "aurora")):
        return f"Provision {service_name} instance with parameter groups and backup configuration"
    elif "dynamodb" in name_lower:
        return f"Create {service_name} tables with capacity settings and indexes"
    elif "s3" in name_lower:
        return f"Create {service_name} buckets with versioning, encryption, and access policies"
    elif "elasticache" in name_lower:
        return f"Deploy {service_name} cluster with replication and parameter groups"
    elif any(kw in name_lower for kw in ("sqs", "sns")):
        return f"Create {service_name} queues/topics with appropriate policies and DLQ configuration"
    elif any(kw in name_lower for kw in ("ec2", "ecs", "eks", "fargate")):
        return f"Launch {service_name} with auto-scaling, networking, and deployment configuration"
    elif "lambda" in name_lower:
        return f"Deploy {service_name} functions with runtime configuration and triggers"
    elif any(kw in name_lower for kw in ("cloudwatch", "cloudtrail")):
        return f"Enable {service_name} with log groups, metrics, alarms, and dashboards"
    else:
        return f"Deploy and configure {service_name}"


def generate_plan(architecture: AWSArchitecture) -> DeploymentPlan:
    """Generate a deployment plan with steps ordered by dependency.

    Performs topological sort on the architecture's services using both explicit
    connections and implicit layer-based priorities. Each step's dependencies
    list only includes services that appear at earlier positions in the plan.

    Args:
        architecture: The AWS architecture to generate a deployment plan for.

    Returns:
        DeploymentPlan with steps ordered so that all dependencies for each
        step appear at earlier positions.
    """
    if not architecture.services:
        return DeploymentPlan(steps=[])

    # Build dependency graph from connections
    dependencies, _ = _build_dependency_graph(architecture)

    # Get service names preserving the architecture's service list
    service_names = [s.name for s in architecture.services]

    # Add implicit layer-based dependencies:
    # A service in a higher layer implicitly depends on services in lower layers
    # that are directly connected to it. If no explicit connection exists,
    # we still respect layer ordering through the topological sort priority.

    # Perform topological sort
    sorted_services = _topological_sort(service_names, dependencies)

    # Build the ordered position map for determining valid dependencies
    position_map: dict[str, int] = {name: idx for idx, name in enumerate(sorted_services)}

    # Generate deployment steps
    steps: list[DeploymentStep] = []
    for order_idx, service_name in enumerate(sorted_services):
        # Only include dependencies that appear at earlier positions
        service_deps = dependencies.get(service_name, set())
        valid_deps = [
            dep
            for dep in service_deps
            if dep in position_map and position_map[dep] < position_map[service_name]
        ]
        # Sort dependencies for deterministic output
        valid_deps.sort(key=lambda d: position_map[d])

        step = DeploymentStep(
            order=order_idx + 1,  # 1-based ordering
            service=service_name,
            action=_generate_action(service_name),
            dependencies=valid_deps,
        )
        steps.append(step)

    return DeploymentPlan(steps=steps)
