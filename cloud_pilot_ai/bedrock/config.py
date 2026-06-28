"""Configuration for Amazon Bedrock integration.

All settings are loaded from environment variables with sensible defaults.
No hardcoded credentials — uses AWS SDK credential chain (env vars, IAM roles,
AWS profiles, etc.).
"""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class BedrockConfig:
    """Configuration for Bedrock model invocation.

    Attributes:
        region: AWS region for Bedrock Runtime endpoint.
        model_id: The Bedrock model identifier to invoke.
        max_tokens: Maximum tokens in the model response.
        temperature: Sampling temperature (0.0 = deterministic, 1.0 = creative).
        top_p: Nucleus sampling parameter.
    """

    region: str
    model_id: str
    max_tokens: int
    temperature: float
    top_p: float

    @classmethod
    def from_env(cls) -> "BedrockConfig":
        """Load configuration from environment variables.

        Environment variables:
            BEDROCK_REGION: AWS region (default: us-east-1)
            BEDROCK_MODEL_ID: Model identifier (default: anthropic.claude-3-haiku-20240307-v1:0)
            BEDROCK_MAX_TOKENS: Max response tokens (default: 4096)
            BEDROCK_TEMPERATURE: Sampling temperature (default: 0.3)
            BEDROCK_TOP_P: Top-p sampling (default: 0.9)
        """
        return cls(
            region=os.environ.get("BEDROCK_REGION", "us-east-1"),
            model_id=os.environ.get(
                "BEDROCK_MODEL_ID",
                "anthropic.claude-3-haiku-20240307-v1:0",
            ),
            max_tokens=int(os.environ.get("BEDROCK_MAX_TOKENS", "4096")),
            temperature=float(os.environ.get("BEDROCK_TEMPERATURE", "0.3")),
            top_p=float(os.environ.get("BEDROCK_TOP_P", "0.9")),
        )
