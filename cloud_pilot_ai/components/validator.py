"""Validator component for CloudPilot AI.

Presents collected information for user confirmation before solution generation.
"""

from cloud_pilot_ai.models.models import (
    Correction,
    GatheredRequirements,
    ProjectProfile,
    SummarySection,
    ValidationSummary,
)


class Validator:
    """Validates and summarizes collected project information for user confirmation.

    The Validator merges ProjectProfile and GatheredRequirements into a structured
    summary grouped by logical sections. It supports corrections and blocks solution
    generation until the user explicitly confirms.
    """

    # Field-to-section mapping for ProjectProfile
    _PROFILE_SECTION_MAP: dict[str, dict[str, str]] = {
        "Project Overview": {
            "project_name": "Project Name",
            "project_goal": "Project Goal",
            "project_type": "Project Type",
            "target_users": "Target Users",
            "user_proposed_solution": "Proposed Solution",
        },
    }

    # Field-to-section mapping for GatheredRequirements
    _REQUIREMENTS_SECTION_MAP: dict[str, dict[str, str]] = {
        "Technical Requirements": {
            "database_preference": "Database Preference",
            "processing_mode": "Processing Mode",
            "authentication": "Authentication",
            "payment_integration": "Payment Integration",
            "file_uploads": "File Uploads",
            "notifications": "Notifications",
            "existing_technology": "Existing Technology",
        },
        "Non-Functional Requirements": {
            "performance_requirements": "Performance Requirements",
            "data_sensitivity": "Data Sensitivity",
            "compliance": "Compliance",
            "high_availability": "High Availability",
            "disaster_recovery": "Disaster Recovery",
            "region": "Region",
        },
        "Budget & Timeline": {
            "budget": "Budget",
            "monthly_budget": "Monthly Budget",
            "timeline": "Timeline",
            "expected_users": "Expected Users",
            "expected_traffic": "Expected Traffic",
        },
    }

    def create_summary(
        self, profile: ProjectProfile, requirements: GatheredRequirements
    ) -> ValidationSummary:
        """Create a structured validation summary from profile and requirements.

        Groups all non-null fields into four logical sections:
        - Project Overview
        - Technical Requirements
        - Non-Functional Requirements
        - Budget & Timeline

        Args:
            profile: The extracted project profile.
            requirements: The gathered requirements from follow-up questions.

        Returns:
            A ValidationSummary with confirmed=False, ready for user review.
        """
        sections: list[SummarySection] = []

        # Build Project Overview section from profile fields
        overview_items = self._extract_profile_items(profile, "Project Overview")

        # Add profile fields that belong to Budget & Timeline
        budget_timeline_profile_fields = {
            "budget": "Budget",
            "timeline": "Timeline",
            "expected_traffic": "Expected Traffic",
        }
        budget_timeline_from_profile: dict[str, str] = {}
        for field_name, display_name in budget_timeline_profile_fields.items():
            value = getattr(profile, field_name, None)
            if value is not None:
                budget_timeline_from_profile[display_name] = self._format_value(value)

        if overview_items:
            sections.append(SummarySection(title="Project Overview", items=overview_items))

        # Build Technical Requirements section
        tech_items = self._extract_requirements_items(
            profile, requirements, "Technical Requirements"
        )
        if tech_items:
            sections.append(SummarySection(title="Technical Requirements", items=tech_items))

        # Build Non-Functional Requirements section
        nfr_items = self._extract_requirements_items(
            profile, requirements, "Non-Functional Requirements"
        )
        if nfr_items:
            sections.append(
                SummarySection(title="Non-Functional Requirements", items=nfr_items)
            )

        # Build Budget & Timeline section
        bt_items = self._extract_requirements_items(
            profile, requirements, "Budget & Timeline"
        )
        # Merge profile-sourced budget/timeline fields
        bt_items.update(budget_timeline_from_profile)
        if bt_items:
            sections.append(SummarySection(title="Budget & Timeline", items=bt_items))

        return ValidationSummary(sections=sections, confirmed=False, corrections=None)

    def apply_corrections(
        self, summary: ValidationSummary, corrections: dict[str, str]
    ) -> ValidationSummary:
        """Apply user corrections to the validation summary.

        Updates the appropriate section items with new values and tracks
        all corrections as Correction objects.

        Args:
            summary: The current validation summary.
            corrections: A dict of {field_name: new_value} to apply.

        Returns:
            Updated ValidationSummary with corrections applied (still confirmed=False).
        """
        correction_records: list[Correction] = list(summary.corrections or [])
        updated_sections = [
            SummarySection(title=s.title, items=dict(s.items)) for s in summary.sections
        ]

        for field_name, new_value in corrections.items():
            display_name = self._get_display_name(field_name)
            applied = False

            for section in updated_sections:
                if display_name in section.items:
                    old_value = section.items[display_name]
                    section.items[display_name] = str(new_value)
                    correction_records.append(
                        Correction(
                            field=field_name,
                            old_value=old_value,
                            new_value=str(new_value),
                        )
                    )
                    applied = True
                    break

            if not applied:
                # Field not found in existing sections — add to most appropriate section
                target_section = self._find_target_section(field_name, updated_sections)
                if target_section is not None:
                    target_section.items[display_name] = str(new_value)
                    correction_records.append(
                        Correction(
                            field=field_name,
                            old_value="",
                            new_value=str(new_value),
                        )
                    )

        return ValidationSummary(
            sections=updated_sections,
            confirmed=False,
            corrections=correction_records,
        )

    @staticmethod
    def confirm(summary: ValidationSummary) -> ValidationSummary:
        """Confirm a validation summary, marking it ready for solution generation.

        Args:
            summary: The validated summary to confirm.

        Returns:
            A new ValidationSummary with confirmed=True.
        """
        return ValidationSummary(
            sections=summary.sections,
            confirmed=True,
            corrections=summary.corrections,
        )

    @classmethod
    def validate_for_generation(cls, summary: ValidationSummary) -> None:
        """Validate that a summary is confirmed and ready for solution generation.

        Args:
            summary: The validation summary to check.

        Raises:
            ValueError: If the summary is not confirmed.
        """
        if not summary.confirmed:
            raise ValueError(
                "Cannot proceed to solution generation: summary has not been confirmed. "
                "User must explicitly confirm the validation summary before generating a solution."
            )

    def _extract_profile_items(
        self, profile: ProjectProfile, section_name: str
    ) -> dict[str, str]:
        """Extract non-null profile fields for a given section."""
        items: dict[str, str] = {}
        field_map = self._PROFILE_SECTION_MAP.get(section_name, {})

        for field_name, display_name in field_map.items():
            value = getattr(profile, field_name, None)
            if value is not None:
                items[display_name] = self._format_value(value)

        return items

    def _extract_requirements_items(
        self,
        profile: ProjectProfile,
        requirements: GatheredRequirements,
        section_name: str,
    ) -> dict[str, str]:
        """Extract non-null requirement fields for a given section."""
        items: dict[str, str] = {}
        field_map = self._REQUIREMENTS_SECTION_MAP.get(section_name, {})

        for field_name, display_name in field_map.items():
            # Check requirements first, then profile for shared fields
            value = getattr(requirements, field_name, None)
            if value is None:
                value = getattr(profile, field_name, None)
            if value is not None:
                items[display_name] = self._format_value(value)

        return items

    @staticmethod
    def _format_value(value: object) -> str:
        """Format a field value as a human-readable string."""
        if isinstance(value, list):
            return ", ".join(str(v) for v in value)
        if isinstance(value, bool):
            return "Yes" if value else "No"
        if hasattr(value, "value"):
            # Handle enums
            return str(value.value)
        return str(value)

    def _get_display_name(self, field_name: str) -> str:
        """Get the display name for a given field name."""
        for section_map in [self._PROFILE_SECTION_MAP, self._REQUIREMENTS_SECTION_MAP]:
            for fields in section_map.values():
                if field_name in fields:
                    return fields[field_name]
        # Fallback: convert field_name to title case
        return field_name.replace("_", " ").title()

    def _find_target_section(
        self, field_name: str, sections: list[SummarySection]
    ) -> SummarySection | None:
        """Find the appropriate section for a field name."""
        # Check profile section map
        for section_name, fields in self._PROFILE_SECTION_MAP.items():
            if field_name in fields:
                for section in sections:
                    if section.title == section_name:
                        return section
                break

        # Check requirements section map
        for section_name, fields in self._REQUIREMENTS_SECTION_MAP.items():
            if field_name in fields:
                for section in sections:
                    if section.title == section_name:
                        return section
                break

        # Default to first section if available
        return sections[0] if sections else None
