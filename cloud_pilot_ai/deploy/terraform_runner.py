"""TerraformRunner — executes Terraform CLI commands for deployment.

Handles writing Terraform files, running init/validate/plan/apply,
capturing outputs, and returning structured deployment results.

Never hardcodes credentials — relies on the standard AWS SDK credential chain
available in the shell environment where Terraform runs.
"""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Callable

logger = logging.getLogger(__name__)


class DeploymentStatus(str, Enum):
    """Status of a Terraform deployment."""

    NOT_STARTED = "not_started"
    INITIALIZED = "initialized"
    VALIDATED = "validated"
    PLANNED = "planned"
    APPLIED = "applied"
    FAILED = "failed"


@dataclass
class TerraformCommandResult:
    """Result of a single Terraform CLI command execution.

    Attributes:
        command: The command that was executed (e.g., "init", "plan").
        exit_code: Process exit code (0 = success).
        stdout: Standard output captured from the command.
        stderr: Standard error captured from the command.
        success: Whether the command succeeded (exit_code == 0).
    """

    command: str
    exit_code: int
    stdout: str
    stderr: str

    @property
    def success(self) -> bool:
        return self.exit_code == 0


@dataclass
class DeploymentResult:
    """Structured result of a Terraform deployment operation.

    Attributes:
        status: Current deployment status.
        working_directory: Path where Terraform files are stored.
        init_result: Result of terraform init.
        validate_result: Result of terraform validate.
        plan_result: Result of terraform plan.
        apply_result: Result of terraform apply (None if not applied).
        outputs: Terraform outputs after apply (empty dict if not applied).
        error_message: Human-readable error message if deployment failed.
    """

    status: DeploymentStatus = DeploymentStatus.NOT_STARTED
    working_directory: str = ""
    init_result: TerraformCommandResult | None = None
    validate_result: TerraformCommandResult | None = None
    plan_result: TerraformCommandResult | None = None
    apply_result: TerraformCommandResult | None = None
    outputs: dict[str, str] = field(default_factory=dict)
    error_message: str | None = None


class TerraformRunner:
    """Executes Terraform CLI operations for infrastructure deployment.

    Manages a working directory containing Terraform files, runs init/validate/plan/apply,
    and captures structured results. Requires the `terraform` CLI to be installed and
    available in PATH.

    Uses the standard AWS credential chain — no hardcoded credentials.
    """

    def __init__(
        self,
        working_dir: str | None = None,
        terraform_binary: str = "terraform",
        run_command: Callable[..., subprocess.CompletedProcess] | None = None,
    ) -> None:
        """Initialize TerraformRunner.

        Args:
            working_dir: Directory for Terraform files. Creates a temp dir if None.
            terraform_binary: Path to the terraform binary (default: "terraform").
            run_command: Optional callable for running subprocesses (for testing).
                         Defaults to subprocess.run.
        """
        self._working_dir = working_dir
        self._terraform_binary = terraform_binary
        self._run_command = run_command or subprocess.run
        self._owns_working_dir = working_dir is None

    @property
    def working_dir(self) -> str:
        """The working directory where Terraform files are stored."""
        if self._working_dir is None:
            self._working_dir = tempfile.mkdtemp(prefix="cloudpilot_tf_")
            self._owns_working_dir = True
        return self._working_dir

    def write_terraform(self, hcl_content: str, filename: str = "main.tf") -> str:
        """Write Terraform HCL content to the working directory.

        Args:
            hcl_content: The Terraform configuration to write.
            filename: Name of the file to create (default: main.tf).

        Returns:
            Full path to the written file.
        """
        work_dir = Path(self.working_dir)
        work_dir.mkdir(parents=True, exist_ok=True)

        filepath = work_dir / filename
        filepath.write_text(hcl_content, encoding="utf-8")
        logger.info(f"Wrote Terraform config to {filepath}")
        return str(filepath)

    def init(self) -> TerraformCommandResult:
        """Run terraform init in the working directory.

        Returns:
            TerraformCommandResult with stdout, stderr, and exit code.
        """
        return self._run_terraform("init", ["-input=false", "-no-color"])

    def validate(self) -> TerraformCommandResult:
        """Run terraform validate in the working directory.

        Returns:
            TerraformCommandResult with validation results.
        """
        return self._run_terraform("validate", ["-no-color"])

    def plan(self) -> TerraformCommandResult:
        """Run terraform plan in the working directory.

        Returns:
            TerraformCommandResult with the execution plan.
        """
        return self._run_terraform("plan", ["-input=false", "-no-color"])

    def apply(self, auto_approve: bool = False) -> TerraformCommandResult:
        """Run terraform apply in the working directory.

        Args:
            auto_approve: If True, passes -auto-approve flag (skips confirmation).
                          Should only be True after explicit user confirmation.

        Returns:
            TerraformCommandResult with apply results.
        """
        args = ["-input=false", "-no-color"]
        if auto_approve:
            args.append("-auto-approve")
        return self._run_terraform("apply", args)

    def output(self) -> TerraformCommandResult:
        """Run terraform output -json to retrieve deployment outputs.

        Returns:
            TerraformCommandResult with JSON-formatted outputs.
        """
        return self._run_terraform("output", ["-json", "-no-color"])

    def prepare(self, hcl_content: str) -> DeploymentResult:
        """Write Terraform, run init, validate, and plan.

        This is the safe pre-deployment step that does NOT create resources.

        Args:
            hcl_content: The Terraform HCL content to deploy.

        Returns:
            DeploymentResult with status up to PLANNED (or FAILED).
        """
        result = DeploymentResult(working_directory=self.working_dir)

        # Write Terraform file
        self.write_terraform(hcl_content)

        # Init
        result.init_result = self.init()
        if not result.init_result.success:
            result.status = DeploymentStatus.FAILED
            result.error_message = (
                f"terraform init failed: {result.init_result.stderr}"
            )
            return result
        result.status = DeploymentStatus.INITIALIZED

        # Validate
        result.validate_result = self.validate()
        if not result.validate_result.success:
            result.status = DeploymentStatus.FAILED
            result.error_message = (
                f"terraform validate failed: {result.validate_result.stderr}"
            )
            return result
        result.status = DeploymentStatus.VALIDATED

        # Plan
        result.plan_result = self.plan()
        if not result.plan_result.success:
            result.status = DeploymentStatus.FAILED
            result.error_message = (
                f"terraform plan failed: {result.plan_result.stderr}"
            )
            return result
        result.status = DeploymentStatus.PLANNED

        return result

    def deploy(self, hcl_content: str, confirmed: bool = False) -> DeploymentResult:
        """Full deployment: write, init, validate, plan, and optionally apply.

        Args:
            hcl_content: The Terraform HCL content to deploy.
            confirmed: If True, runs terraform apply with auto-approve.
                       If False, stops after plan (user must confirm separately).

        Returns:
            DeploymentResult with full deployment status and outputs.
        """
        result = self.prepare(hcl_content)

        if result.status == DeploymentStatus.FAILED:
            return result

        if not confirmed:
            # Stop here — user needs to confirm before apply
            return result

        # Apply
        result.apply_result = self.apply(auto_approve=True)
        if not result.apply_result.success:
            result.status = DeploymentStatus.FAILED
            result.error_message = (
                f"terraform apply failed: {result.apply_result.stderr}"
            )
            return result
        result.status = DeploymentStatus.APPLIED

        # Retrieve outputs
        output_result = self.output()
        if output_result.success and output_result.stdout.strip():
            try:
                import json
                raw_outputs = json.loads(output_result.stdout)
                result.outputs = {
                    k: v.get("value", "") if isinstance(v, dict) else str(v)
                    for k, v in raw_outputs.items()
                }
            except (json.JSONDecodeError, AttributeError):
                # Non-critical — outputs are informational
                logger.warning("Could not parse terraform output")

        return result

    def cleanup(self) -> None:
        """Remove the working directory if it was auto-created."""
        if self._owns_working_dir and self._working_dir and os.path.isdir(self._working_dir):
            shutil.rmtree(self._working_dir, ignore_errors=True)
            logger.info(f"Cleaned up working directory: {self._working_dir}")

    def _run_terraform(self, command: str, args: list[str]) -> TerraformCommandResult:
        """Execute a terraform command and capture results.

        Args:
            command: The terraform subcommand (init, validate, plan, apply, output).
            args: Additional arguments for the command.

        Returns:
            TerraformCommandResult with captured stdout, stderr, and exit code.
        """
        cmd = [self._terraform_binary, command] + args

        try:
            completed = self._run_command(
                cmd,
                cwd=self.working_dir,
                capture_output=True,
                text=True,
                timeout=300,  # 5 minute timeout
            )
            return TerraformCommandResult(
                command=command,
                exit_code=completed.returncode,
                stdout=completed.stdout,
                stderr=completed.stderr,
            )
        except subprocess.TimeoutExpired:
            return TerraformCommandResult(
                command=command,
                exit_code=1,
                stdout="",
                stderr=f"Command 'terraform {command}' timed out after 300 seconds",
            )
        except FileNotFoundError:
            return TerraformCommandResult(
                command=command,
                exit_code=127,
                stdout="",
                stderr=(
                    f"terraform binary not found at '{self._terraform_binary}'. "
                    "Ensure Terraform is installed and available in PATH."
                ),
            )
        except Exception as e:
            return TerraformCommandResult(
                command=command,
                exit_code=1,
                stdout="",
                stderr=f"Unexpected error running 'terraform {command}': {e}",
            )
