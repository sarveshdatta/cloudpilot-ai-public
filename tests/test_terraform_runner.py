"""Comprehensive tests for TerraformRunner using mocked subprocess calls.

No real AWS resources are created. All terraform CLI invocations are mocked.
"""

import json
import os
import subprocess
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, call

import pytest

from cloud_pilot_ai.deploy.terraform_runner import (
    DeploymentResult,
    DeploymentStatus,
    TerraformCommandResult,
    TerraformRunner,
)


SAMPLE_HCL = '''terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = "ap-south-1"
}

resource "aws_s3_bucket" "main" {
  bucket = "my-test-bucket"
  tags = {
    Name        = "Test Bucket"
    Environment = "production"
    ManagedBy   = "terraform"
  }
}
'''


def _make_success_result(stdout: str = "") -> subprocess.CompletedProcess:
    """Create a successful CompletedProcess mock."""
    return subprocess.CompletedProcess(
        args=["terraform", "cmd"],
        returncode=0,
        stdout=stdout,
        stderr="",
    )


def _make_failure_result(stderr: str = "Error occurred") -> subprocess.CompletedProcess:
    """Create a failed CompletedProcess mock."""
    return subprocess.CompletedProcess(
        args=["terraform", "cmd"],
        returncode=1,
        stdout="",
        stderr=stderr,
    )


def _make_mock_runner(side_effects: list | None = None) -> tuple[TerraformRunner, MagicMock]:
    """Create a TerraformRunner with a mocked run_command.

    Args:
        side_effects: List of CompletedProcess results for sequential calls.

    Returns:
        Tuple of (runner, mock_run_command).
    """
    mock_run = MagicMock()
    if side_effects:
        mock_run.side_effect = side_effects
    else:
        mock_run.return_value = _make_success_result()

    tmp_dir = tempfile.mkdtemp(prefix="test_tf_")
    runner = TerraformRunner(working_dir=tmp_dir, run_command=mock_run)
    return runner, mock_run


# --- Tests: TerraformCommandResult ---


class TestTerraformCommandResult:
    """Tests for the TerraformCommandResult dataclass."""

    def test_success_when_exit_code_zero(self):
        result = TerraformCommandResult(command="init", exit_code=0, stdout="ok", stderr="")
        assert result.success is True

    def test_failure_when_exit_code_nonzero(self):
        result = TerraformCommandResult(command="init", exit_code=1, stdout="", stderr="err")
        assert result.success is False

    def test_stores_command_name(self):
        result = TerraformCommandResult(command="plan", exit_code=0, stdout="", stderr="")
        assert result.command == "plan"

    def test_stores_stdout_stderr(self):
        result = TerraformCommandResult(
            command="apply", exit_code=0, stdout="Applied!", stderr="Warning: something"
        )
        assert result.stdout == "Applied!"
        assert result.stderr == "Warning: something"


# --- Tests: write_terraform ---


class TestWriteTerraform:
    """Tests for writing Terraform files."""

    def test_writes_file_to_working_dir(self):
        runner, _ = _make_mock_runner()
        filepath = runner.write_terraform(SAMPLE_HCL)
        assert os.path.exists(filepath)
        content = Path(filepath).read_text()
        assert 'provider "aws"' in content
        assert "aws_s3_bucket" in content
        runner.cleanup()

    def test_writes_with_custom_filename(self):
        runner, _ = _make_mock_runner()
        filepath = runner.write_terraform(SAMPLE_HCL, filename="infra.tf")
        assert filepath.endswith("infra.tf")
        assert os.path.exists(filepath)
        runner.cleanup()

    def test_creates_directory_if_not_exists(self):
        tmp = tempfile.mkdtemp()
        nested_dir = os.path.join(tmp, "sub", "dir")
        runner = TerraformRunner(working_dir=nested_dir, run_command=MagicMock())
        filepath = runner.write_terraform(SAMPLE_HCL)
        assert os.path.exists(filepath)
        runner.cleanup()

    def test_overwrites_existing_file(self):
        runner, _ = _make_mock_runner()
        runner.write_terraform("old content")
        filepath = runner.write_terraform("new content")
        content = Path(filepath).read_text()
        assert content == "new content"
        runner.cleanup()


# --- Tests: init ---


class TestInit:
    """Tests for terraform init."""

    def test_init_success(self):
        runner, mock_run = _make_mock_runner([
            _make_success_result("Terraform has been successfully initialized!")
        ])
        result = runner.init()
        assert result.success
        assert result.command == "init"
        assert "initialized" in result.stdout.lower() or result.stdout != ""

    def test_init_passes_correct_args(self):
        runner, mock_run = _make_mock_runner()
        runner.init()
        cmd_args = mock_run.call_args[0][0]
        assert cmd_args[0] == "terraform"
        assert cmd_args[1] == "init"
        assert "-input=false" in cmd_args
        assert "-no-color" in cmd_args

    def test_init_failure(self):
        runner, _ = _make_mock_runner([
            _make_failure_result("Error: Failed to install provider")
        ])
        result = runner.init()
        assert not result.success
        assert "Failed to install provider" in result.stderr

    def test_init_runs_in_working_dir(self):
        runner, mock_run = _make_mock_runner()
        runner.init()
        assert mock_run.call_args[1]["cwd"] == runner.working_dir


# --- Tests: validate ---


class TestValidate:
    """Tests for terraform validate."""

    def test_validate_success(self):
        runner, _ = _make_mock_runner([
            _make_success_result("Success! The configuration is valid.")
        ])
        result = runner.validate()
        assert result.success
        assert result.command == "validate"

    def test_validate_failure(self):
        runner, _ = _make_mock_runner([
            _make_failure_result("Error: Invalid resource type")
        ])
        result = runner.validate()
        assert not result.success
        assert "Invalid resource type" in result.stderr

    def test_validate_passes_no_color(self):
        runner, mock_run = _make_mock_runner()
        runner.validate()
        cmd_args = mock_run.call_args[0][0]
        assert "-no-color" in cmd_args


# --- Tests: plan ---


class TestPlan:
    """Tests for terraform plan."""

    def test_plan_success(self):
        plan_output = "Plan: 3 to add, 0 to change, 0 to destroy."
        runner, _ = _make_mock_runner([_make_success_result(plan_output)])
        result = runner.plan()
        assert result.success
        assert result.command == "plan"
        assert "3 to add" in result.stdout

    def test_plan_failure(self):
        runner, _ = _make_mock_runner([
            _make_failure_result("Error: Insufficient permissions")
        ])
        result = runner.plan()
        assert not result.success
        assert "permissions" in result.stderr.lower()

    def test_plan_passes_input_false(self):
        runner, mock_run = _make_mock_runner()
        runner.plan()
        cmd_args = mock_run.call_args[0][0]
        assert "-input=false" in cmd_args


# --- Tests: apply ---


class TestApply:
    """Tests for terraform apply."""

    def test_apply_with_auto_approve(self):
        runner, mock_run = _make_mock_runner([
            _make_success_result("Apply complete! Resources: 3 added.")
        ])
        result = runner.apply(auto_approve=True)
        assert result.success
        cmd_args = mock_run.call_args[0][0]
        assert "-auto-approve" in cmd_args

    def test_apply_without_auto_approve(self):
        runner, mock_run = _make_mock_runner([_make_success_result()])
        runner.apply(auto_approve=False)
        cmd_args = mock_run.call_args[0][0]
        assert "-auto-approve" not in cmd_args

    def test_apply_failure(self):
        runner, _ = _make_mock_runner([
            _make_failure_result("Error: error creating S3 Bucket")
        ])
        result = runner.apply(auto_approve=True)
        assert not result.success
        assert "S3 Bucket" in result.stderr


# --- Tests: output ---


class TestOutput:
    """Tests for terraform output."""

    def test_output_success_with_json(self):
        outputs = json.dumps({
            "bucket_arn": {"value": "arn:aws:s3:::my-bucket", "type": "string"},
            "api_url": {"value": "https://api.example.com", "type": "string"},
        })
        runner, _ = _make_mock_runner([_make_success_result(outputs)])
        result = runner.output()
        assert result.success
        assert "bucket_arn" in result.stdout

    def test_output_empty_when_no_outputs(self):
        runner, _ = _make_mock_runner([_make_success_result("{}")])
        result = runner.output()
        assert result.success
        assert result.stdout == "{}"


# --- Tests: prepare ---


class TestPrepare:
    """Tests for the prepare() method (init + validate + plan)."""

    def test_prepare_success(self):
        runner, _ = _make_mock_runner([
            _make_success_result("Initialized"),   # init
            _make_success_result("Valid"),          # validate
            _make_success_result("Plan: 2 to add"),  # plan
        ])
        runner.write_terraform(SAMPLE_HCL)
        result = runner.prepare(SAMPLE_HCL)
        assert result.status == DeploymentStatus.PLANNED
        assert result.init_result is not None and result.init_result.success
        assert result.validate_result is not None and result.validate_result.success
        assert result.plan_result is not None and result.plan_result.success
        assert result.error_message is None

    def test_prepare_fails_on_init(self):
        runner, _ = _make_mock_runner([
            _make_failure_result("Provider not found"),
        ])
        result = runner.prepare(SAMPLE_HCL)
        assert result.status == DeploymentStatus.FAILED
        assert "init failed" in result.error_message
        assert result.validate_result is None
        assert result.plan_result is None

    def test_prepare_fails_on_validate(self):
        runner, _ = _make_mock_runner([
            _make_success_result("Initialized"),
            _make_failure_result("Invalid configuration"),
        ])
        result = runner.prepare(SAMPLE_HCL)
        assert result.status == DeploymentStatus.FAILED
        assert "validate failed" in result.error_message
        assert result.plan_result is None

    def test_prepare_fails_on_plan(self):
        runner, _ = _make_mock_runner([
            _make_success_result("Initialized"),
            _make_success_result("Valid"),
            _make_failure_result("Insufficient permissions"),
        ])
        result = runner.prepare(SAMPLE_HCL)
        assert result.status == DeploymentStatus.FAILED
        assert "plan failed" in result.error_message

    def test_prepare_sets_working_directory(self):
        runner, _ = _make_mock_runner([
            _make_success_result(), _make_success_result(), _make_success_result()
        ])
        result = runner.prepare(SAMPLE_HCL)
        assert result.working_directory == runner.working_dir


# --- Tests: deploy ---


class TestDeploy:
    """Tests for the deploy() method (full lifecycle)."""

    def test_deploy_without_confirmation_stops_at_plan(self):
        runner, mock_run = _make_mock_runner([
            _make_success_result("Initialized"),
            _make_success_result("Valid"),
            _make_success_result("Plan: 2 to add"),
        ])
        result = runner.deploy(SAMPLE_HCL, confirmed=False)
        assert result.status == DeploymentStatus.PLANNED
        assert result.apply_result is None
        # Verify apply was never called (only 3 calls: init, validate, plan)
        assert mock_run.call_count == 3

    def test_deploy_with_confirmation_applies(self):
        outputs_json = json.dumps({
            "bucket_arn": {"value": "arn:aws:s3:::deployed-bucket"},
        })
        runner, mock_run = _make_mock_runner([
            _make_success_result("Initialized"),   # init
            _make_success_result("Valid"),          # validate
            _make_success_result("Plan: 1 to add"),  # plan
            _make_success_result("Apply complete!"),  # apply
            _make_success_result(outputs_json),      # output
        ])
        result = runner.deploy(SAMPLE_HCL, confirmed=True)
        assert result.status == DeploymentStatus.APPLIED
        assert result.apply_result is not None and result.apply_result.success
        assert result.outputs == {"bucket_arn": "arn:aws:s3:::deployed-bucket"}

    def test_deploy_apply_failure(self):
        runner, _ = _make_mock_runner([
            _make_success_result("Initialized"),
            _make_success_result("Valid"),
            _make_success_result("Plan: 1 to add"),
            _make_failure_result("Error creating resource"),
        ])
        result = runner.deploy(SAMPLE_HCL, confirmed=True)
        assert result.status == DeploymentStatus.FAILED
        assert "apply failed" in result.error_message
        assert result.outputs == {}

    def test_deploy_init_failure_stops_early(self):
        runner, mock_run = _make_mock_runner([
            _make_failure_result("Cannot init"),
        ])
        result = runner.deploy(SAMPLE_HCL, confirmed=True)
        assert result.status == DeploymentStatus.FAILED
        assert result.apply_result is None
        # Only init was called
        assert mock_run.call_count == 1

    def test_deploy_returns_empty_outputs_when_output_fails(self):
        runner, _ = _make_mock_runner([
            _make_success_result(),  # init
            _make_success_result(),  # validate
            _make_success_result(),  # plan
            _make_success_result(),  # apply
            _make_failure_result("No outputs defined"),  # output
        ])
        result = runner.deploy(SAMPLE_HCL, confirmed=True)
        assert result.status == DeploymentStatus.APPLIED
        assert result.outputs == {}

    def test_deploy_parses_complex_outputs(self):
        outputs_json = json.dumps({
            "vpc_id": {"value": "vpc-12345", "type": "string"},
            "subnet_ids": {"value": ["subnet-a", "subnet-b"], "type": "list"},
            "api_endpoint": {"value": "https://api.example.com", "type": "string"},
        })
        runner, _ = _make_mock_runner([
            _make_success_result(),   # init
            _make_success_result(),   # validate
            _make_success_result(),   # plan
            _make_success_result(),   # apply
            _make_success_result(outputs_json),  # output
        ])
        result = runner.deploy(SAMPLE_HCL, confirmed=True)
        assert result.outputs["vpc_id"] == "vpc-12345"
        assert result.outputs["api_endpoint"] == "https://api.example.com"


# --- Tests: Error Handling ---


class TestErrorHandling:
    """Tests for error conditions and edge cases."""

    def test_terraform_binary_not_found(self):
        def raise_not_found(*args, **kwargs):
            raise FileNotFoundError("terraform not found")

        runner = TerraformRunner(
            working_dir=tempfile.mkdtemp(),
            run_command=raise_not_found,
        )
        result = runner.init()
        assert not result.success
        assert result.exit_code == 127
        assert "not found" in result.stderr

    def test_timeout_handling(self):
        def raise_timeout(*args, **kwargs):
            raise subprocess.TimeoutExpired(cmd="terraform plan", timeout=300)

        runner = TerraformRunner(
            working_dir=tempfile.mkdtemp(),
            run_command=raise_timeout,
        )
        result = runner.plan()
        assert not result.success
        assert "timed out" in result.stderr

    def test_unexpected_exception_handling(self):
        def raise_unexpected(*args, **kwargs):
            raise RuntimeError("Unexpected OS error")

        runner = TerraformRunner(
            working_dir=tempfile.mkdtemp(),
            run_command=raise_unexpected,
        )
        result = runner.validate()
        assert not result.success
        assert "Unexpected error" in result.stderr

    def test_invalid_json_in_output(self):
        runner, _ = _make_mock_runner([
            _make_success_result(),  # init
            _make_success_result(),  # validate
            _make_success_result(),  # plan
            _make_success_result(),  # apply
            _make_success_result("not-valid-json"),  # output
        ])
        result = runner.deploy(SAMPLE_HCL, confirmed=True)
        # Should still succeed — outputs are non-critical
        assert result.status == DeploymentStatus.APPLIED
        assert result.outputs == {}


# --- Tests: Cleanup ---


class TestCleanup:
    """Tests for working directory cleanup."""

    def test_cleanup_removes_temp_directory(self):
        runner = TerraformRunner(run_command=MagicMock(return_value=_make_success_result()))
        work_dir = runner.working_dir
        runner.write_terraform(SAMPLE_HCL)
        assert os.path.exists(work_dir)
        runner.cleanup()
        assert not os.path.exists(work_dir)

    def test_cleanup_does_not_remove_user_provided_directory(self):
        tmp = tempfile.mkdtemp()
        runner = TerraformRunner(working_dir=tmp, run_command=MagicMock())
        runner.write_terraform(SAMPLE_HCL)
        runner.cleanup()
        # Should NOT be removed since user provided it
        assert os.path.exists(tmp)
        # Manual cleanup
        import shutil
        shutil.rmtree(tmp)


# --- Tests: Integration with workflow ---


class TestWorkflowIntegration:
    """Tests verifying TerraformRunner integrates with the existing pipeline."""

    def test_terraform_from_generator_can_be_deployed(self):
        """Generated Terraform from SolutionGenerator can be passed to TerraformRunner."""
        from cloud_pilot_ai.components.solution_generator import SolutionGenerator
        from cloud_pilot_ai.models.models import (
            GatheredRequirements,
            ProjectProfile,
            ProjectType,
            ValidatedRequirements,
        )

        # Generate a solution
        generator = SolutionGenerator()
        validated = ValidatedRequirements(
            profile=ProjectProfile(
                project_name="TestDeploy",
                project_type=ProjectType.api_service,
            ),
            requirements=GatheredRequirements(region="ap-south-1"),
            confirmed=True,
        )
        solution = generator.generate(validated)
        assert solution.terraform  # Terraform was generated

        # Pass to runner (mocked — no real deployment)
        runner, _ = _make_mock_runner([
            _make_success_result("Initialized"),
            _make_success_result("Valid"),
            _make_success_result("Plan: 5 to add"),
        ])
        result = runner.deploy(solution.terraform, confirmed=False)
        assert result.status == DeploymentStatus.PLANNED
        # Verify the file was written
        main_tf = Path(runner.working_dir) / "main.tf"
        assert main_tf.exists()
        content = main_tf.read_text()
        assert 'provider "aws"' in content
        runner.cleanup()
