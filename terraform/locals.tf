# Computed local values for consistent naming and tagging.

# Stable random suffix appended to resource names to avoid collisions
# across re-deploys or parallel environments. Generated once and kept
# stable for the lifetime of the state.
resource "random_id" "suffix" {
  byte_length = 3
}

locals {
  # Common prefix: <project>-<environment>-<random>
  name_suffix = random_id.suffix.hex
  name_prefix = "${var.project_name}-${var.environment}-${local.name_suffix}"

  # Resource-specific names derived from the prefix.
  lambda_name        = "${local.name_prefix}-lambda"
  api_name           = "${local.name_prefix}-api"
  dynamodb_name      = "${local.name_prefix}-dynamodb"
  sqs_name           = "${local.name_prefix}-sqs"
  sqs_dlq_name       = "${local.name_prefix}-sqs-dlq"
  lambda_role_name   = "${local.name_prefix}-lambda-role"
  lambda_policy_name = "${local.name_prefix}-lambda-policy"

  # Log group names (project-scoped to avoid collisions).
  lambda_log_group = "/aws/lambda/${local.lambda_name}"
  api_log_group    = "/aws/apigateway/${local.api_name}"

  # Tags applied to every resource via provider default_tags.
  common_tags = merge(
    {
      Project     = var.project_name
      Environment = var.environment
      ManagedBy   = "terraform"
    },
    var.tags
  )
}
