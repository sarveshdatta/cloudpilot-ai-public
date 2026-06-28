"""Prompt Builder for Amazon Bedrock integration.

Converts validated project requirements into structured prompts that ask
Bedrock to return JSON-formatted architecture recommendations.
"""

from cloud_pilot_ai.models.models import ValidatedRequirements


SYSTEM_PROMPT = """You are an expert AWS Solutions Architect. Given project requirements,
you recommend a complete AWS architecture. You MUST respond with valid JSON only.
No markdown, no explanations outside the JSON structure. Follow AWS Well-Architected
Framework best practices. Prefer managed services over self-managed alternatives."""


def build_architecture_prompt(validated: ValidatedRequirements) -> str:
    """Build a prompt asking Bedrock to recommend an AWS architecture.

    Args:
        validated: Confirmed project requirements.

    Returns:
        A prompt string requesting structured JSON architecture output.
    """
    profile = validated.profile
    requirements = validated.requirements

    sections: list[str] = []
    sections.append("# Project Requirements\n")

    if profile.project_name:
        sections.append(f"Project Name: {profile.project_name}")
    if profile.project_goal:
        sections.append(f"Goal: {profile.project_goal}")
    if profile.project_type:
        sections.append(f"Project Type: {profile.project_type.value}")
    if profile.target_users:
        sections.append(f"Target Users: {profile.target_users}")
    if profile.expected_traffic:
        sections.append(f"Expected Traffic: {profile.expected_traffic}")
    if profile.budget:
        sections.append(f"Budget: {profile.budget}")
    if profile.timeline:
        sections.append(f"Timeline: {profile.timeline}")
    if profile.existing_technology:
        sections.append(f"Existing Technology: {', '.join(profile.existing_technology)}")
    if profile.user_proposed_solution:
        sections.append(f"User's Proposed Solution: {profile.user_proposed_solution}")

    sections.append("")

    if requirements.expected_users:
        sections.append(f"Expected Users: {requirements.expected_users}")
    if requirements.monthly_budget:
        sections.append(f"Monthly Budget: {requirements.monthly_budget}")
    if requirements.region:
        sections.append(f"Preferred Region: {requirements.region}")
    if requirements.performance_requirements:
        sections.append(f"Performance: {requirements.performance_requirements}")
    if requirements.processing_mode:
        sections.append(f"Processing Mode: {requirements.processing_mode}")
    if requirements.authentication:
        sections.append(f"Authentication: {requirements.authentication}")
    if requirements.payment_integration is not None:
        sections.append(f"Payment Integration: {'Yes' if requirements.payment_integration else 'No'}")
    if requirements.file_uploads is not None:
        sections.append(f"File Uploads: {'Yes' if requirements.file_uploads else 'No'}")
    if requirements.notifications:
        sections.append(f"Notifications: {', '.join(requirements.notifications)}")
    if requirements.database_preference:
        sections.append(f"Database Preference: {requirements.database_preference}")
    if requirements.data_sensitivity:
        sections.append(f"Data Sensitivity: {requirements.data_sensitivity}")
    if requirements.compliance:
        sections.append(f"Compliance: {', '.join(requirements.compliance)}")
    if requirements.high_availability is not None:
        sections.append(f"High Availability: {'Required' if requirements.high_availability else 'Not required'}")
    if requirements.disaster_recovery:
        sections.append(f"Disaster Recovery: {requirements.disaster_recovery}")

    sections.append("")
    sections.append("# Instructions")
    sections.append("")
    sections.append("Based on the requirements above, recommend a complete AWS architecture.")
    sections.append("Respond with ONLY valid JSON in this exact structure:")
    sections.append("")
    sections.append("""{
  "services": [
    {
      "name": "AWS service name",
      "purpose": "what this service does in the architecture",
      "why_selected": "why this service was chosen over alternatives",
      "alternatives_considered": ["alternative1", "alternative2"]
    }
  ],
  "connections": [
    {
      "source": "service name",
      "target": "service name",
      "description": "how data flows between them"
    }
  ],
  "region": "aws-region-code",
  "availability_zones": ["az1", "az2"],
  "architecture_explanation": "Brief explanation of the overall architecture",
  "data_flow_description": "How data moves through the system end to end",
  "better_solution": "If the user proposed a solution, explain why yours is better. null if no user proposal or if their solution is optimal."
}""")

    return "\n".join(sections)
