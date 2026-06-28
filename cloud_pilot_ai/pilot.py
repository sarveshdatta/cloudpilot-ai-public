"""CloudPilot AI main workflow orchestrator.

Implements the full pipeline: analyze → gather → validate → generate → deploy.
Handles feedback loops (re-gathering, re-validation with corrections) and
wires all components together in a stateful session.

Phase 3: Adds optional Terraform deployment after solution generation.
"""

from __future__ import annotations

from enum import Enum
from typing import TYPE_CHECKING

from cloud_pilot_ai.components.project_analyzer import ProjectAnalyzer
from cloud_pilot_ai.components.requirements_gatherer import RequirementsGatherer
from cloud_pilot_ai.components.solution_generator import SolutionGenerator
from cloud_pilot_ai.components.validator import Validator
from cloud_pilot_ai.models.models import (
    CompleteSolution,
    GatheredRequirements,
    ProjectProfile,
    ProjectType,
    Question,
    ValidatedRequirements,
    ValidationSummary,
)

if TYPE_CHECKING:
    from cloud_pilot_ai.deploy.terraform_runner import DeploymentResult


class WorkflowPhase(str, Enum):
    """Tracks the current phase of the CloudPilot AI workflow."""

    ANALYZING = "analyzing"
    GATHERING = "gathering"
    VALIDATING = "validating"
    GENERATING = "generating"
    COMPLETED = "completed"


class CloudPilotAI:
    """Main workflow orchestrator for CloudPilot AI.

    Manages a stateful session that tracks the current phase and coordinates
    all pipeline components through the analyze → gather → validate → generate
    workflow.
    """

    def __init__(self, solution_generator: "SolutionGenerator | None" = None) -> None:
        self._analyzer = ProjectAnalyzer()
        self._gatherer = RequirementsGatherer()
        self._validator = Validator()
        self._solution_generator = solution_generator or SolutionGenerator()

        self._phase: WorkflowPhase = WorkflowPhase.ANALYZING
        self._profile: ProjectProfile | None = None
        self._requirements: GatheredRequirements | None = None
        self._questions: list[Question] | None = None
        self._summary: ValidationSummary | None = None
        self._solution: CompleteSolution | None = None

    @property
    def phase(self) -> WorkflowPhase:
        """Current workflow phase."""
        return self._phase

    @property
    def profile(self) -> ProjectProfile | None:
        """The extracted project profile, available after analyze()."""
        return self._profile

    @property
    def questions(self) -> list[Question] | None:
        """Follow-up questions, available after get_questions()."""
        return self._questions

    @property
    def requirements(self) -> GatheredRequirements | None:
        """Gathered requirements, available after provide_answers()."""
        return self._requirements

    @property
    def summary(self) -> ValidationSummary | None:
        """Validation summary, available after get_summary()."""
        return self._summary

    @property
    def solution(self) -> CompleteSolution | None:
        """The complete solution, available after generate_solution()."""
        return self._solution

    def analyze(self, description: str) -> ProjectProfile:
        """Step 1: Analyze a project description and extract structured attributes.

        Args:
            description: Free-text project description from the user.

        Returns:
            ProjectProfile with extracted attributes.

        Raises:
            ValueError: If description is empty or blank.
        """
        if not description or not description.strip():
            raise ValueError("Project description cannot be empty.")

        self._profile = self._analyzer.analyze(description)
        self._phase = WorkflowPhase.GATHERING
        # Reset downstream state when re-analyzing
        self._questions = None
        self._requirements = None
        self._summary = None
        self._solution = None
        return self._profile

    def get_questions(self) -> list[Question]:
        """Step 2: Get follow-up questions for missing information.

        Generates targeted questions based on the project profile and type.
        Must be called after analyze().

        Returns:
            List of Question objects sorted by priority.

        Raises:
            ValueError: If analyze() has not been called yet.
        """
        if self._profile is None:
            raise ValueError(
                "Cannot get questions: project has not been analyzed yet. "
                "Call analyze() first."
            )

        project_type = self._profile.project_type or ProjectType.web_app
        self._questions = self._gatherer.gather(self._profile, project_type)
        return self._questions

    def provide_answers(self, answers: dict[str, str]) -> GatheredRequirements:
        """Step 2b: Provide answers to follow-up questions.

        Accepts user answers keyed by category name and builds GatheredRequirements.
        Must be called after get_questions().

        Args:
            answers: Dict mapping category names to user-provided answers.

        Returns:
            GatheredRequirements populated with the provided answers.

        Raises:
            ValueError: If get_questions() has not been called yet.
        """
        if self._questions is None:
            raise ValueError(
                "Cannot provide answers: questions have not been generated yet. "
                "Call get_questions() first."
            )

        self._requirements = self._build_requirements(answers)
        self._phase = WorkflowPhase.VALIDATING
        return self._requirements

    def get_summary(self) -> ValidationSummary:
        """Step 3: Get validation summary for user confirmation.

        Creates a structured summary of all collected project information.
        Must be called after provide_answers().

        Returns:
            ValidationSummary ready for user review (confirmed=False).

        Raises:
            ValueError: If answers have not been provided yet.
        """
        if self._profile is None:
            raise ValueError(
                "Cannot create summary: project has not been analyzed yet. "
                "Call analyze() first."
            )
        if self._requirements is None:
            raise ValueError(
                "Cannot create summary: requirements have not been gathered yet. "
                "Call provide_answers() first."
            )

        self._summary = self._validator.create_summary(
            self._profile, self._requirements
        )
        return self._summary

    def apply_corrections(self, corrections: dict[str, str]) -> ValidationSummary:
        """Step 3b: Apply corrections to the validation summary.

        Updates the summary with user-provided corrections. Can be called
        multiple times for iterative corrections.

        Args:
            corrections: Dict of {field_name: new_value} to apply.

        Returns:
            Updated ValidationSummary (still unconfirmed).

        Raises:
            ValueError: If get_summary() has not been called yet.
        """
        if self._summary is None:
            raise ValueError(
                "Cannot apply corrections: summary has not been created yet. "
                "Call get_summary() first."
            )

        self._summary = self._validator.apply_corrections(
            self._summary, corrections
        )
        return self._summary

    def confirm(self) -> ValidationSummary:
        """Step 3c: Confirm the validation summary.

        Marks the summary as confirmed, enabling solution generation.

        Returns:
            Confirmed ValidationSummary.

        Raises:
            ValueError: If get_summary() has not been called yet.
        """
        if self._summary is None:
            raise ValueError(
                "Cannot confirm: summary has not been created yet. "
                "Call get_summary() first."
            )

        self._summary = Validator.confirm(self._summary)
        self._phase = WorkflowPhase.GENERATING
        return self._summary

    def generate_solution(self) -> CompleteSolution:
        """Step 4: Generate the complete cloud architecture solution.

        Produces a comprehensive solution including architecture diagrams,
        cost estimates, security recommendations, scalability plan,
        deployment plan, and Terraform template.

        Must be called after confirm().

        Returns:
            CompleteSolution with all sections populated.

        Raises:
            ValueError: If the summary has not been confirmed yet.
        """
        if self._summary is None:
            raise ValueError(
                "Cannot generate solution: summary has not been created yet. "
                "Call get_summary() and confirm() first."
            )

        # Validate that summary is confirmed before generating
        Validator.validate_for_generation(self._summary)

        if self._profile is None or self._requirements is None:
            raise ValueError(
                "Cannot generate solution: profile or requirements are missing."
            )

        validated = ValidatedRequirements(
            profile=self._profile,
            requirements=self._requirements,
        )

        self._solution = self._solution_generator.generate(validated)
        self._phase = WorkflowPhase.COMPLETED
        return self._solution

    def deploy_solution(self, confirmed: bool = False) -> "DeploymentResult":
        """Step 5 (optional): Deploy the generated Terraform infrastructure.

        Writes the generated Terraform to a temporary directory, runs
        init/validate/plan, and optionally applies (only if confirmed=True).

        This step is backward-compatible — calling it is entirely optional.
        Existing solution generation continues to work without deployment.

        Args:
            confirmed: If True, runs terraform apply after successful plan.
                       If False, stops after plan (safe preview mode).

        Returns:
            DeploymentResult with structured deployment status and outputs.

        Raises:
            ValueError: If no solution has been generated yet.
        """
        if self._solution is None:
            raise ValueError(
                "Cannot deploy: no solution has been generated yet. "
                "Call generate_solution() first."
            )

        from cloud_pilot_ai.deploy.terraform_runner import TerraformRunner

        runner = TerraformRunner()
        try:
            return runner.deploy(self._solution.terraform, confirmed=confirmed)
        finally:
            if not confirmed:
                # Keep working dir for user to inspect plan
                pass

    def _build_requirements(self, answers: dict[str, str]) -> GatheredRequirements:
        """Build GatheredRequirements from user-provided answers.

        Maps category-keyed answers to the appropriate GatheredRequirements fields,
        handling type conversions for boolean and list fields.
        """
        # Boolean fields
        _BOOLEAN_FIELDS = {"payment_integration", "file_uploads", "high_availability"}
        # List fields
        _LIST_FIELDS = {"notifications", "compliance"}

        kwargs: dict = {}
        for key, value in answers.items():
            if not value or not value.strip():
                continue

            if key in _BOOLEAN_FIELDS:
                kwargs[key] = value.lower() in ("yes", "true", "1", "y")
            elif key in _LIST_FIELDS:
                kwargs[key] = [v.strip() for v in value.split(",") if v.strip()]
            elif key == "processing_mode":
                # Validate against accepted values
                mode = value.lower().strip()
                if mode in ("real-time", "batch", "both"):
                    kwargs[key] = mode
            elif key == "data_sensitivity":
                level = value.lower().strip()
                if level in ("low", "medium", "high"):
                    kwargs[key] = level
            else:
                kwargs[key] = value.strip()

        return GatheredRequirements(**kwargs)
