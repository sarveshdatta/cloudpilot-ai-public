"""Pydantic data models for CloudPilot AI."""

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


# --- Enums ---


class ProjectType(str, Enum):
    """Supported project types for cloud architecture recommendations."""

    web_app = "web_app"
    mobile_backend = "mobile_backend"
    data_pipeline = "data_pipeline"
    iot_platform = "iot_platform"
    ml_platform = "ml_platform"
    static_site = "static_site"
    api_service = "api_service"


# --- Project Understanding Models ---


class ProjectProfile(BaseModel):
    """Extracted project attributes from user description."""

    project_name: str | None = None
    project_goal: str | None = None
    project_type: ProjectType | None = None
    target_users: str | None = None
    expected_traffic: str | None = None
    budget: str | None = None
    timeline: str | None = None
    existing_technology: list[str] | None = None
    user_proposed_solution: str | None = None


class GatheredRequirements(BaseModel):
    """Requirements collected through follow-up questions."""

    expected_users: str | None = None
    monthly_budget: str | None = None
    region: str | None = None
    performance_requirements: str | None = None
    processing_mode: Literal["real-time", "batch", "both"] | None = None
    authentication: str | None = None
    payment_integration: bool | None = None
    file_uploads: bool | None = None
    notifications: list[str] | None = None
    database_preference: str | None = None
    data_sensitivity: Literal["low", "medium", "high"] | None = None
    compliance: list[str] | None = None
    high_availability: bool | None = None
    disaster_recovery: str | None = None


class ValidatedRequirements(BaseModel):
    """Requirements confirmed by the user, ready for solution generation."""

    profile: ProjectProfile
    requirements: GatheredRequirements
    confirmed: Literal[True] = True


# --- Architecture Models ---


class AWSServiceDetail(BaseModel):
    """Details of a selected AWS service with justification."""

    name: str
    purpose: str
    why_selected: str
    alternatives_considered: list[str]
    configuration: dict[str, Any] = Field(default_factory=dict)


class Connection(BaseModel):
    """A connection between two AWS services in the architecture."""

    source: str
    target: str
    description: str


class AWSArchitecture(BaseModel):
    """Complete AWS architecture specification."""

    services: list[AWSServiceDetail]
    connections: list[Connection]
    availability_zones: list[str]
    region: str


# --- Cost Models ---


class ServiceCost(BaseModel):
    """Cost breakdown for a single AWS service."""

    service_name: str
    monthly_cost: float
    calculation_basis: str


class CostEstimate(BaseModel):
    """Total cost estimate in Indian Rupees."""

    currency: Literal["INR"] = "INR"
    monthly_total: float
    breakdown: list[ServiceCost]


# --- Security Models ---


class SecurityRecommendations(BaseModel):
    """Security recommendations across all domains."""

    iam: list[str]
    encryption: list[str]
    vpc: list[str]
    security_groups: list[str]
    secrets_management: list[str]
    auditing: list[str]
    monitoring: list[str]
    dpdp_compliance: list[str] | None = None


# --- Scalability Models ---


class ScalabilityTier(BaseModel):
    """A single tier in the scalability plan."""

    name: Literal["Small Startup", "Growing Startup", "Enterprise"]
    services_changes: list[str]
    estimated_monthly_cost: float


class ScalabilityPlan(BaseModel):
    """Three-tier scalability plan."""

    tiers: list[ScalabilityTier] = Field(..., min_length=3, max_length=3)


# --- Deployment Models ---


class DeploymentStep(BaseModel):
    """A single step in the deployment plan."""

    order: int
    service: str
    action: str
    dependencies: list[str]


class DeploymentPlan(BaseModel):
    """Ordered deployment plan respecting service dependencies."""

    steps: list[DeploymentStep]


# --- Question & Validation Models ---


class Question(BaseModel):
    """A follow-up question to gather missing requirements."""

    category: str
    question_text: str
    priority: Literal["high", "medium", "low"]
    relevance_reason: str


class SummarySection(BaseModel):
    """A section in the validation summary."""

    title: str
    items: dict[str, str]


class Correction(BaseModel):
    """A user correction to a validated field."""

    field: str
    old_value: str
    new_value: str


class ValidationSummary(BaseModel):
    """Summary presented to user for confirmation."""

    sections: list[SummarySection]
    confirmed: bool = False
    corrections: list[Correction] | None = None


# --- Complete Solution Model ---


class CompleteSolution(BaseModel):
    """The complete cloud architecture solution output."""

    project_summary: str
    better_solution: str | None = None
    architecture: AWSArchitecture
    services: list[AWSServiceDetail]
    diagram_mermaid: str
    diagram_ascii: str
    data_flow: str
    cost_estimate: CostEstimate
    security: SecurityRecommendations
    scalability: ScalabilityPlan
    deployment: DeploymentPlan
    terraform: str
