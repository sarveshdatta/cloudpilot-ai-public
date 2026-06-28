# AWS provider configuration.
# Region is driven by a variable; credentials come from the standard
# AWS credential chain (env vars, shared config, IAM role). Never hardcoded.
provider "aws" {
  region = var.aws_region

  default_tags {
    tags = local.common_tags
  }
}
