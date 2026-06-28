"""BedrockService — responsible only for model invocation via boto3.

This service is injectable and mockable. It handles:
- boto3 client creation
- Message formatting for the Converse API
- Error handling with meaningful error messages (never crashes)
"""

from __future__ import annotations

import json
import logging
from typing import Any

from cloud_pilot_ai.bedrock.config import BedrockConfig

logger = logging.getLogger(__name__)


class BedrockInvocationError(Exception):
    """Raised when a Bedrock model invocation fails."""

    def __init__(self, message: str, original_error: Exception | None = None):
        super().__init__(message)
        self.original_error = original_error


class BedrockService:
    """Handles communication with Amazon Bedrock Runtime.

    Designed to be injectable — accepts an optional boto3 client for testing.
    Uses the Converse API for model invocation.
    """

    def __init__(
        self,
        config: BedrockConfig | None = None,
        client: Any | None = None,
    ) -> None:
        """Initialize BedrockService.

        Args:
            config: Bedrock configuration. Loaded from env if None.
            client: Optional pre-configured boto3 bedrock-runtime client.
                    If None, one is created using the config region.
        """
        self._config = config or BedrockConfig.from_env()
        self._client = client

    @property
    def config(self) -> BedrockConfig:
        """The active Bedrock configuration."""
        return self._config

    def _get_client(self) -> Any:
        """Lazily create or return the boto3 bedrock-runtime client."""
        if self._client is None:
            try:
                import boto3

                self._client = boto3.client(
                    "bedrock-runtime",
                    region_name=self._config.region,
                )
            except Exception as e:
                raise BedrockInvocationError(
                    f"Failed to create Bedrock client: {e}. "
                    "Ensure boto3 is installed and AWS credentials are configured.",
                    original_error=e,
                )
        return self._client

    def invoke(self, prompt: str, system_prompt: str | None = None) -> str:
        """Invoke the Bedrock model with a prompt and return the text response.

        Args:
            prompt: The user prompt to send to the model.
            system_prompt: Optional system-level instruction.

        Returns:
            The model's text response.

        Raises:
            BedrockInvocationError: If invocation fails for any reason.
        """
        client = self._get_client()

        messages = [
            {
                "role": "user",
                "content": [{"text": prompt}],
            }
        ]

        kwargs: dict[str, Any] = {
            "modelId": self._config.model_id,
            "messages": messages,
            "inferenceConfig": {
                "maxTokens": self._config.max_tokens,
                "temperature": self._config.temperature,
                "topP": self._config.top_p,
            },
        }

        if system_prompt:
            kwargs["system"] = [{"text": system_prompt}]

        try:
            response = client.converse(**kwargs)
        except Exception as e:
            error_msg = (
                f"Bedrock invocation failed for model '{self._config.model_id}': {e}"
            )
            logger.error(error_msg)
            raise BedrockInvocationError(error_msg, original_error=e)

        # Extract text from response
        try:
            output = response["output"]["message"]["content"]
            text_parts = [block["text"] for block in output if "text" in block]
            return "\n".join(text_parts)
        except (KeyError, IndexError, TypeError) as e:
            raise BedrockInvocationError(
                f"Unexpected response structure from Bedrock: {e}",
                original_error=e,
            )

    def invoke_json(self, prompt: str, system_prompt: str | None = None) -> dict:
        """Invoke the model and parse the response as JSON.

        Args:
            prompt: The user prompt (should request JSON output).
            system_prompt: Optional system-level instruction.

        Returns:
            Parsed JSON dict from the model response.

        Raises:
            BedrockInvocationError: If invocation or JSON parsing fails.
        """
        raw = self.invoke(prompt, system_prompt)

        # Try to extract JSON from the response (model may wrap in ```json blocks)
        json_str = raw.strip()
        if json_str.startswith("```"):
            # Strip markdown code fences
            lines = json_str.split("\n")
            # Remove first and last lines if they're fences
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            json_str = "\n".join(lines)

        try:
            return json.loads(json_str)
        except json.JSONDecodeError as e:
            raise BedrockInvocationError(
                f"Failed to parse model response as JSON: {e}. Raw response: {raw[:200]}",
                original_error=e,
            )
