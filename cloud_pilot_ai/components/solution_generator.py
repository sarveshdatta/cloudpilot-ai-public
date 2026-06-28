"""Solution Generator orchestrator for CloudPilot AI.

Coordinates all sub-components (architecture diagrammer, cost estimator, security
advisor, scalability planner, deployment planner, and terraform generator) to produce
a complete cloud architecture solution from validated requirements.

Evaluates the user's proposed solution (if any) against best practices and recommends
a better alternative when applicable.

Phase 2: Optionally uses Amazon Bedrock for AI-powered architecture decisions.
If a BedrockService is injected, the generator uses Bedrock for service selection
and architecture planning. If Bedrock is unavailable or fails, it falls back to
the rule-based approach (Phase 1 behavior).
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from cloud_pilot_ai.generators.architecture_diagrammer import generate_diagrams
from cloud_pilot_ai.generators.cost_estimator import estimate_costs
from cloud_pilot_ai.generators.deployment_planner import generate_plan as generate_deployment_plan
from cloud_pilot_ai.generators.scalability_planner import generate_plan as generate_scalability_plan
from cloud_pilot_ai.generators.security_advisor import generate_recommendations
from cloud_pilot_ai.generators.terraform_generator import generate_template
from cloud_pilot_ai.models.models import (
    AWSArchitecture,
    AWSServiceDetail,
    CompleteSolution,
    Connection,
    GatheredRequirements,
    ProjectType,
    ValidatedRequirements,
)

if TYPE_CHECKING:
    from cloud_pilot_ai.bedrock.service import BedrockService

logger = logging.getLogger(__name__)

# Service catalog: project_type -> list of (name, purpose, why_selected, alternatives)
_SERVICE_CATALOG: dict[ProjectType, list[dict]] = {
    ProjectType.web_app: [
        {
            "name": "ALB",
            "purpose": "Distribute incoming HTTP/HTTPS traffic across application instances",
            "why_selected": "Managed load balancer with HTTP/2 support, path-based routing, and built-in health checks for web applications",
            "alternatives": ["NLB", "CloudFront with origin failover"],
        },
        {
            "name": "ECS Fargate",
            "purpose": "Run containerized application workloads without managing servers",
            "why_selected": "Serverless container orchestration eliminates server management overhead while providing auto-scaling",
            "alternatives": ["EC2 with Auto Scaling", "EKS", "Lambda"],
        },
        {
            "name": "RDS",
            "purpose": "Managed relational database for structured application data",
            "why_selected": "Fully managed database with automated backups, patching, and optional Multi-AZ for high availability",
            "alternatives": ["Aurora", "DynamoDB", "Self-managed database on EC2"],
        },
        {
            "name": "S3",
            "purpose": "Object storage for static assets, file uploads, and backups",
            "why_selected": "Highly durable and scalable object storage with lifecycle management and low cost",
            "alternatives": ["EFS", "EBS"],
        },
        {
            "name": "CloudFront",
            "purpose": "Content delivery network for low-latency static asset serving",
            "why_selected": "Global CDN with edge caching reduces latency and offloads origin servers",
            "alternatives": ["Direct S3 access", "Third-party CDN"],
        },
        {
            "name": "CloudWatch",
            "purpose": "Monitoring, logging, and alerting for application and infrastructure metrics",
            "why_selected": "Native AWS monitoring with deep integration across all services for observability",
            "alternatives": ["Datadog", "Prometheus + Grafana"],
        },
    ],
    ProjectType.mobile_backend: [
        {
            "name": "API Gateway",
            "purpose": "Managed REST/HTTP API endpoint for mobile clients",
            "why_selected": "Managed API service with throttling, authentication, and request validation built-in",
            "alternatives": ["ALB", "AppSync"],
        },
        {
            "name": "Lambda",
            "purpose": "Serverless compute for API request handling and business logic",
            "why_selected": "Pay-per-invocation model ideal for variable mobile traffic; zero server management",
            "alternatives": ["ECS Fargate", "EC2"],
        },
        {
            "name": "DynamoDB",
            "purpose": "NoSQL database for flexible mobile app data with low-latency access",
            "why_selected": "Serverless NoSQL with single-digit millisecond latency and automatic scaling",
            "alternatives": ["RDS", "Aurora", "DocumentDB"],
        },
        {
            "name": "Cognito",
            "purpose": "User authentication and authorization for mobile app users",
            "why_selected": "Managed user pools with social sign-in, MFA, and token-based auth designed for mobile apps",
            "alternatives": ["Auth0", "Custom JWT implementation"],
        },
        {
            "name": "S3",
            "purpose": "Storage for user-uploaded files, media, and app assets",
            "why_selected": "Highly durable object storage with pre-signed URLs for secure mobile uploads",
            "alternatives": ["EFS", "CloudFront + origin"],
        },
        {
            "name": "CloudWatch",
            "purpose": "Monitoring and logging for API and Lambda functions",
            "why_selected": "Native AWS monitoring with automatic Lambda log integration",
            "alternatives": ["Datadog", "Prometheus"],
        },
    ],
    ProjectType.data_pipeline: [
        {
            "name": "Kinesis",
            "purpose": "Real-time data streaming and ingestion",
            "why_selected": "Managed streaming service for real-time data ingestion with automatic scaling",
            "alternatives": ["MSK (Kafka)", "SQS"],
        },
        {
            "name": "Lambda",
            "purpose": "Event-driven processing for data transformation and routing",
            "why_selected": "Serverless compute triggered by stream events with automatic scaling to match throughput",
            "alternatives": ["ECS Fargate", "Glue"],
        },
        {
            "name": "S3",
            "purpose": "Data lake storage for raw and processed data",
            "why_selected": "Cost-effective, durable storage for data lake with lifecycle policies for tiering",
            "alternatives": ["HDFS on EMR", "Redshift Spectrum"],
        },
        {
            "name": "Glue",
            "purpose": "ETL jobs for data cataloging and batch transformation",
            "why_selected": "Serverless ETL with built-in data catalog and schema discovery",
            "alternatives": ["EMR", "Custom ETL on EC2"],
        },
        {
            "name": "Redshift",
            "purpose": "Data warehouse for analytics and business intelligence queries",
            "why_selected": "Managed columnar data warehouse optimized for complex analytical queries",
            "alternatives": ["Athena", "OpenSearch", "Aurora"],
        },
        {
            "name": "CloudWatch",
            "purpose": "Pipeline monitoring, alerting, and operational visibility",
            "why_selected": "Native integration with all pipeline services for end-to-end observability",
            "alternatives": ["Datadog", "Prometheus"],
        },
    ],
    ProjectType.iot_platform: [
        {
            "name": "IoT Core",
            "purpose": "Managed MQTT broker for device connectivity and message routing",
            "why_selected": "Managed IoT message broker with device shadow, rules engine, and secure connectivity",
            "alternatives": ["Self-managed MQTT broker", "Kinesis"],
        },
        {
            "name": "Lambda",
            "purpose": "Process IoT messages and trigger actions from device events",
            "why_selected": "Event-driven compute ideal for processing IoT rule engine triggers",
            "alternatives": ["ECS Fargate", "EC2"],
        },
        {
            "name": "DynamoDB",
            "purpose": "Store device state and telemetry data with low-latency access",
            "why_selected": "High-throughput NoSQL ideal for time-series IoT data with TTL for automatic cleanup",
            "alternatives": ["Timestream", "RDS"],
        },
        {
            "name": "S3",
            "purpose": "Long-term storage for historical telemetry data and firmware",
            "why_selected": "Cost-effective long-term storage with lifecycle policies for data archival",
            "alternatives": ["Glacier", "EFS"],
        },
        {
            "name": "Kinesis",
            "purpose": "Stream processing for high-volume device telemetry",
            "why_selected": "Managed streaming for real-time processing of high-volume IoT data",
            "alternatives": ["MSK", "SQS"],
        },
        {
            "name": "CloudWatch",
            "purpose": "Device fleet monitoring and operational alerts",
            "why_selected": "Integrated monitoring for IoT fleet health and rule execution metrics",
            "alternatives": ["Datadog", "Grafana"],
        },
    ],
    ProjectType.ml_platform: [
        {
            "name": "SageMaker",
            "purpose": "ML model training, tuning, and deployment",
            "why_selected": "End-to-end managed ML platform with built-in algorithms, training, and hosting",
            "alternatives": ["EC2 with custom ML setup", "EKS with Kubeflow"],
        },
        {
            "name": "S3",
            "purpose": "Storage for training data, model artifacts, and datasets",
            "why_selected": "Scalable object storage optimized for large ML datasets with versioning",
            "alternatives": ["EFS", "FSx for Lustre"],
        },
        {
            "name": "Lambda",
            "purpose": "Lightweight inference endpoints and data preprocessing triggers",
            "why_selected": "Serverless compute for lightweight ML inference and event-driven preprocessing",
            "alternatives": ["ECS Fargate", "SageMaker endpoints"],
        },
        {
            "name": "ECR",
            "purpose": "Container registry for ML training and inference images",
            "why_selected": "Managed container registry integrated with SageMaker and ECS for ML containers",
            "alternatives": ["Docker Hub", "Self-hosted registry"],
        },
        {
            "name": "Step Functions",
            "purpose": "Orchestrate multi-step ML pipelines and workflows",
            "why_selected": "Visual workflow orchestration with built-in error handling for complex ML pipelines",
            "alternatives": ["Airflow on MWAA", "Custom orchestration"],
        },
        {
            "name": "CloudWatch",
            "purpose": "Monitor model performance, training jobs, and endpoint health",
            "why_selected": "Native monitoring with SageMaker metric integration for ML observability",
            "alternatives": ["MLflow", "Weights & Biases"],
        },
    ],
    ProjectType.static_site: [
        {
            "name": "S3",
            "purpose": "Host static website files (HTML, CSS, JS, images)",
            "why_selected": "Native static website hosting with high durability and low cost",
            "alternatives": ["Amplify Hosting", "EC2 with Nginx"],
        },
        {
            "name": "CloudFront",
            "purpose": "Global CDN for fast content delivery to end users",
            "why_selected": "Edge caching with HTTPS, custom domains, and invalidation support",
            "alternatives": ["Direct S3 access", "Third-party CDN"],
        },
        {
            "name": "Route 53",
            "purpose": "DNS management and domain routing",
            "why_selected": "Managed DNS with alias records for CloudFront and health check routing",
            "alternatives": ["External DNS provider", "CloudFlare DNS"],
        },
        {
            "name": "CloudWatch",
            "purpose": "Monitor CDN performance and access patterns",
            "why_selected": "Built-in CloudFront metrics and alarms for availability monitoring",
            "alternatives": ["Third-party analytics", "Custom logging"],
        },
    ],
    ProjectType.api_service: [
        {
            "name": "API Gateway",
            "purpose": "Managed API endpoint with throttling and authentication",
            "why_selected": "Managed REST/HTTP API with rate limiting, API keys, and request validation",
            "alternatives": ["ALB", "AppSync"],
        },
        {
            "name": "Lambda",
            "purpose": "Serverless request handling for API endpoints",
            "why_selected": "Pay-per-request pricing with automatic scaling; no server management needed",
            "alternatives": ["ECS Fargate", "EC2"],
        },
        {
            "name": "DynamoDB",
            "purpose": "Low-latency data storage for API responses",
            "why_selected": "Single-digit millisecond reads with on-demand scaling for API workloads",
            "alternatives": ["RDS", "ElastiCache"],
        },
        {
            "name": "SQS",
            "purpose": "Async processing queue for long-running API operations",
            "why_selected": "Managed message queue for decoupling synchronous API from async processing",
            "alternatives": ["SNS", "EventBridge", "Kinesis"],
        },
        {
            "name": "CloudWatch",
            "purpose": "API monitoring, logging, and performance tracking",
            "why_selected": "Native API Gateway and Lambda metric integration for full observability",
            "alternatives": ["Datadog", "Prometheus"],
        },
    ],
}

# Default service connections by project type
_CONNECTION_PATTERNS: dict[ProjectType, list[tuple[str, str, str]]] = {
    ProjectType.web_app: [
        ("ALB", "ECS Fargate", "Routes HTTP requests to application containers"),
        ("ECS Fargate", "RDS", "Reads and writes application data"),
        ("ECS Fargate", "S3", "Stores and retrieves file uploads and assets"),
        ("CloudFront", "S3", "Serves cached static assets"),
        ("CloudFront", "ALB", "Forwards dynamic requests to origin"),
    ],
    ProjectType.mobile_backend: [
        ("API Gateway", "Lambda", "Invokes functions for API request handling"),
        ("Lambda", "DynamoDB", "Reads and writes application data"),
        ("Lambda", "S3", "Stores and retrieves user files"),
        ("Cognito", "API Gateway", "Authenticates and authorizes API requests"),
    ],
    ProjectType.data_pipeline: [
        ("Kinesis", "Lambda", "Triggers processing for each data batch"),
        ("Lambda", "S3", "Writes processed data to data lake"),
        ("S3", "Glue", "Provides raw data for ETL processing"),
        ("Glue", "Redshift", "Loads transformed data into warehouse"),
    ],
    ProjectType.iot_platform: [
        ("IoT Core", "Lambda", "Triggers processing via IoT rules engine"),
        ("Lambda", "DynamoDB", "Stores device state and telemetry"),
        ("IoT Core", "Kinesis", "Streams high-volume telemetry data"),
        ("Kinesis", "S3", "Archives telemetry to long-term storage"),
    ],
    ProjectType.ml_platform: [
        ("S3", "SageMaker", "Provides training data and stores model artifacts"),
        ("Step Functions", "SageMaker", "Orchestrates training and deployment jobs"),
        ("Step Functions", "Lambda", "Triggers preprocessing and postprocessing"),
        ("Lambda", "S3", "Reads input data and writes results"),
        ("SageMaker", "ECR", "Pulls training and inference container images"),
    ],
    ProjectType.static_site: [
        ("Route 53", "CloudFront", "Resolves domain to CDN distribution"),
        ("CloudFront", "S3", "Serves static files from origin bucket"),
    ],
    ProjectType.api_service: [
        ("API Gateway", "Lambda", "Invokes handler functions for each endpoint"),
        ("Lambda", "DynamoDB", "Reads and writes API data"),
        ("Lambda", "SQS", "Enqueues async processing tasks"),
    ],
}


class SolutionGenerator:
    """Orchestrates all sub-components to produce a complete cloud architecture solution.

    Coordinates the architecture diagrammer, cost estimator, security advisor,
    scalability planner, deployment planner, and terraform generator to assemble
    a cohesive CompleteSolution from validated requirements.

    Phase 2: If a BedrockService is provided, uses AI-powered architecture decisions.
    Falls back to rule-based approach if Bedrock is unavailable or fails.
    """

    def __init__(self, bedrock_service: "BedrockService | None" = None) -> None:
        """Initialize the SolutionGenerator.

        Args:
            bedrock_service: Optional BedrockService for AI-powered architecture
                decisions. If None, uses the existing rule-based approach.
        """
        self._bedrock_service = bedrock_service

    def generate(self, validated: ValidatedRequirements) -> CompleteSolution:
        """Generate a complete cloud architecture solution from validated requirements.

        If a BedrockService is configured, attempts AI-powered generation first.
        Falls back to rule-based generation if Bedrock fails.

        Args:
            validated: User-confirmed requirements including project profile
                and gathered requirements.

        Returns:
            CompleteSolution with all sections populated (non-null for required fields).
        """
        profile = validated.profile
        requirements = validated.requirements

        # 1. Build project summary
        project_summary = self._build_project_summary(validated)

        # 2. Try Bedrock-powered architecture or fall back to rule-based
        architecture: AWSArchitecture | None = None
        better_solution: str | None = None
        data_flow: str | None = None

        if self._bedrock_service is not None:
            architecture, better_solution, data_flow = self._generate_with_bedrock(validated)

        # Fall back to rule-based if Bedrock not available or returned None
        if architecture is None:
            project_type = profile.project_type or ProjectType.web_app
            services = self._select_services(project_type, requirements)
            connections = self._build_connections(project_type, services)
            region = self._determine_region(requirements)
            availability_zones = self._determine_availability_zones(region, requirements)

            architecture = AWSArchitecture(
                services=services,
                connections=connections,
                availability_zones=availability_zones,
                region=region,
            )

            better_solution = self._evaluate_proposed_solution(
                profile.user_proposed_solution, architecture, profile.project_type or ProjectType.web_app
            )
            data_flow = self._generate_data_flow(architecture, profile.project_type or ProjectType.web_app)

        services = architecture.services

        # 3. Delegate to sub-components (always uses existing generators)
        diagram_mermaid, diagram_ascii = generate_diagrams(architecture)

        traffic = self._build_traffic_profile(requirements)
        cost_estimate = estimate_costs(services, traffic)

        compliance = requirements.compliance or []
        security = generate_recommendations(architecture, compliance)

        scalability = generate_scalability_plan(architecture, cost_estimate)

        deployment = generate_deployment_plan(architecture)

        terraform = generate_template(architecture)

        # 4. Assemble complete solution
        return CompleteSolution(
            project_summary=project_summary,
            better_solution=better_solution,
            architecture=architecture,
            services=services,
            diagram_mermaid=diagram_mermaid,
            diagram_ascii=diagram_ascii,
            data_flow=data_flow or "",
            cost_estimate=cost_estimate,
            security=security,
            scalability=scalability,
            deployment=deployment,
            terraform=terraform,
        )

    def _generate_with_bedrock(
        self, validated: ValidatedRequirements
    ) -> tuple[AWSArchitecture | None, str | None, str | None]:
        """Attempt to generate architecture using Amazon Bedrock.

        Returns:
            Tuple of (architecture, better_solution, data_flow) or (None, None, None) on failure.
        """
        try:
            from cloud_pilot_ai.bedrock.prompt_builder import (
                SYSTEM_PROMPT,
                build_architecture_prompt,
            )
            from cloud_pilot_ai.bedrock.response_parser import parse_architecture_response

            prompt = build_architecture_prompt(validated)
            response_data = self._bedrock_service.invoke_json(prompt, SYSTEM_PROMPT)  # type: ignore[union-attr]
            architecture, better_solution, data_flow = parse_architecture_response(response_data)
            logger.info("Successfully generated architecture using Amazon Bedrock")
            return architecture, better_solution, data_flow
        except Exception as e:
            logger.warning(
                f"Bedrock architecture generation failed, falling back to rule-based: {e}"
            )
            return None, None, None

    def _build_project_summary(self, validated: ValidatedRequirements) -> str:
        """Build a human-readable project summary from validated requirements."""
        profile = validated.profile
        requirements = validated.requirements

        parts: list[str] = []

        if profile.project_name:
            parts.append(f"Project: {profile.project_name}")

        if profile.project_goal:
            parts.append(f"Goal: {profile.project_goal}")

        if profile.project_type:
            parts.append(f"Type: {profile.project_type.value.replace('_', ' ').title()}")

        if profile.target_users:
            parts.append(f"Target Users: {profile.target_users}")

        if profile.expected_traffic or requirements.expected_users:
            traffic_info = profile.expected_traffic or requirements.expected_users
            parts.append(f"Expected Scale: {traffic_info}")

        if profile.budget or requirements.monthly_budget:
            budget_info = profile.budget or requirements.monthly_budget
            parts.append(f"Budget: {budget_info}")

        if profile.timeline:
            parts.append(f"Timeline: {profile.timeline}")

        if requirements.region:
            parts.append(f"Region: {requirements.region}")

        if requirements.high_availability:
            parts.append("High Availability: Required")

        if not parts:
            parts.append("Cloud architecture solution for the described project")

        return " | ".join(parts)

    def _select_services(
        self, project_type: ProjectType, requirements: GatheredRequirements
    ) -> list[AWSServiceDetail]:
        """Select AWS services based on project type and requirements.

        Prefers managed services. Each service has non-empty why_selected
        and at least one alternative_considered.
        """
        catalog = _SERVICE_CATALOG.get(project_type, _SERVICE_CATALOG[ProjectType.web_app])

        services: list[AWSServiceDetail] = []
        for entry in catalog:
            service = AWSServiceDetail(
                name=entry["name"],
                purpose=entry["purpose"],
                why_selected=entry["why_selected"],
                alternatives_considered=entry["alternatives"],
                configuration=self._get_service_configuration(entry["name"], requirements),
            )
            services.append(service)

        # Add authentication service if needed and not already present
        if requirements.authentication and not any(
            s.name.lower() in ("cognito", "auth") for s in services
        ):
            if project_type != ProjectType.mobile_backend:  # mobile_backend already has Cognito
                services.append(
                    AWSServiceDetail(
                        name="Cognito",
                        purpose="User authentication and authorization",
                        why_selected="Managed user pools with MFA, social sign-in, and token management",
                        alternatives_considered=["Auth0", "Custom JWT"],
                        configuration={},
                    )
                )

        return services

    def _get_service_configuration(self, service_name: str, requirements: GatheredRequirements) -> dict:
        """Build service configuration based on requirements."""
        config: dict = {}
        name_lower = service_name.lower()

        if "rds" in name_lower or "aurora" in name_lower:
            config["engine"] = requirements.database_preference or "postgres"
            config["instance_class"] = "db.t3.micro"
            if requirements.high_availability:
                config["multi_az"] = True

        if "dynamodb" in name_lower:
            config["billing_mode"] = "PAY_PER_REQUEST"

        if "lambda" in name_lower:
            config["runtime"] = "python3.12"
            config["memory_size"] = 256

        return config

    def _build_connections(
        self, project_type: ProjectType, services: list[AWSServiceDetail]
    ) -> list[Connection]:
        """Build architecture connections based on project type and available services."""
        patterns = _CONNECTION_PATTERNS.get(
            project_type, _CONNECTION_PATTERNS[ProjectType.web_app]
        )
        service_names = {s.name for s in services}

        connections: list[Connection] = []
        for source, target, description in patterns:
            if source in service_names and target in service_names:
                connections.append(
                    Connection(source=source, target=target, description=description)
                )

        return connections

    def _determine_region(self, requirements: GatheredRequirements) -> str:
        """Determine the AWS region from requirements, defaulting to ap-south-1."""
        if requirements.region:
            region = requirements.region.lower().strip()
            # Map common region names to AWS region codes
            region_map = {
                "mumbai": "ap-south-1",
                "india": "ap-south-1",
                "us-east": "us-east-1",
                "us-west": "us-west-2",
                "europe": "eu-west-1",
                "singapore": "ap-southeast-1",
            }
            if region in region_map:
                return region_map[region]
            # If it looks like a valid AWS region code, use it directly
            if "-" in region and any(
                region.startswith(prefix) for prefix in ("us-", "eu-", "ap-", "sa-", "ca-", "me-", "af-")
            ):
                return region
        return "ap-south-1"

    def _determine_availability_zones(
        self, region: str, requirements: GatheredRequirements
    ) -> list[str]:
        """Determine availability zones based on region and HA requirements."""
        if requirements.high_availability:
            return [f"{region}a", f"{region}b", f"{region}c"]
        return [f"{region}a", f"{region}b"]

    def _evaluate_proposed_solution(
        self,
        user_proposed_solution: str | None,
        architecture: AWSArchitecture,
        project_type: ProjectType,
    ) -> str | None:
        """Evaluate the user's proposed solution and recommend better alternative if applicable.

        Returns None if no user proposal exists or if the proposal is already optimal.
        Returns explanation string if the generated solution offers improvements.
        """
        if not user_proposed_solution:
            return None

        proposed_lower = user_proposed_solution.lower()
        improvements: list[str] = []

        # Check for non-managed service choices
        if any(kw in proposed_lower for kw in ("ec2", "self-hosted", "self-managed", "on-premise")):
            improvements.append(
                "Consider using managed services (ECS Fargate, Lambda) instead of self-managed EC2 "
                "to reduce operational overhead and enable automatic scaling"
            )

        if "mongodb" in proposed_lower and "documentdb" not in proposed_lower:
            improvements.append(
                "Consider Amazon DocumentDB (MongoDB-compatible) or DynamoDB instead of self-managed "
                "MongoDB for automated backups, scaling, and reduced maintenance"
            )

        if any(kw in proposed_lower for kw in ("nginx", "apache", "reverse proxy")):
            improvements.append(
                "Consider ALB or CloudFront instead of self-managed reverse proxies "
                "for built-in health checks, SSL termination, and automatic scaling"
            )

        if "mysql" in proposed_lower or "postgres" in proposed_lower:
            if "rds" not in proposed_lower and "aurora" not in proposed_lower:
                improvements.append(
                    "Consider Amazon RDS or Aurora instead of self-managed databases "
                    "for automated backups, patching, and Multi-AZ failover"
                )

        if "kubernetes" in proposed_lower and "eks" not in proposed_lower:
            improvements.append(
                "Consider Amazon EKS for managed Kubernetes instead of self-managed clusters "
                "to reduce control plane overhead"
            )

        if "redis" in proposed_lower and "elasticache" not in proposed_lower:
            improvements.append(
                "Consider Amazon ElastiCache instead of self-managed Redis "
                "for automatic failover, patching, and backup management"
            )

        if not improvements:
            return None

        generated_services = ", ".join(s.name for s in architecture.services)
        header = (
            f"Your proposed solution can be improved. Our recommended architecture uses: "
            f"{generated_services}. Key improvements:"
        )
        improvement_text = " ".join(f"({i+1}) {imp}" for i, imp in enumerate(improvements))
        return f"{header} {improvement_text}"

    def _generate_data_flow(self, architecture: AWSArchitecture, project_type: ProjectType) -> str:
        """Generate a text description of how data flows through the architecture."""
        if not architecture.connections:
            service_names = [s.name for s in architecture.services]
            return f"Data flows through the following services: {', '.join(service_names)}"

        flow_parts: list[str] = []
        flow_parts.append(f"Data flow for {project_type.value.replace('_', ' ')} architecture:")

        for i, conn in enumerate(architecture.connections, 1):
            flow_parts.append(f"  {i}. {conn.source} → {conn.target}: {conn.description}")

        return "\n".join(flow_parts)

    def _build_traffic_profile(self, requirements: GatheredRequirements) -> dict:
        """Build a traffic profile dict from gathered requirements for cost estimation."""
        traffic: dict = {}

        if requirements.expected_users:
            # Try to extract a numeric value from the expected_users string
            users_str = requirements.expected_users.lower()
            traffic["monthly_users"] = self._extract_numeric(users_str, default=1000)

        if requirements.performance_requirements:
            perf = requirements.performance_requirements.lower()
            traffic["requests_per_day"] = self._extract_numeric(perf, default=10000)

        # Set reasonable defaults if nothing provided
        if "monthly_users" not in traffic:
            traffic["monthly_users"] = 1000
        if "requests_per_day" not in traffic:
            traffic["requests_per_day"] = 5000
        if "storage_gb" not in traffic:
            traffic["storage_gb"] = 10
        if "data_transfer_gb" not in traffic:
            traffic["data_transfer_gb"] = 50

        return traffic

    @staticmethod
    def _extract_numeric(text: str, default: int = 0) -> int:
        """Extract a numeric value from text, returning default if not found."""
        import re

        # Look for numbers with optional k/m suffixes
        match = re.search(r"(\d+(?:,\d{3})*(?:\.\d+)?)\s*([km])?", text)
        if match:
            num_str = match.group(1).replace(",", "")
            num = float(num_str)
            suffix = match.group(2)
            if suffix == "k":
                num *= 1000
            elif suffix == "m":
                num *= 1_000_000
            return int(num)
        return default

