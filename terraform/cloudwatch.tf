# CloudWatch Log Groups with configurable retention.

# Log group for the Lambda function. Naming matches the AWS convention
# (/aws/lambda/<function-name>) so the function writes here automatically.
resource "aws_cloudwatch_log_group" "lambda" {
  name              = local.lambda_log_group
  retention_in_days = var.log_retention_days
}

# Log group for API Gateway access logs.
resource "aws_cloudwatch_log_group" "api" {
  name              = local.api_log_group
  retention_in_days = var.log_retention_days
}
