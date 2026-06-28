# Lambda function with automatic source packaging.

# Package the Lambda source directory into a ZIP at plan/apply time.
# No manually created ZIP is required.
data "archive_file" "lambda" {
  type        = "zip"
  source_dir  = "${path.module}/lambda"
  output_path = "${path.module}/.build/lambda.zip"
}

resource "aws_lambda_function" "main" {
  function_name = local.lambda_name
  role          = aws_iam_role.lambda.arn
  handler       = "index.handler"
  runtime       = "python3.12"
  memory_size   = var.lambda_memory
  timeout       = var.lambda_timeout

  filename         = data.archive_file.lambda.output_path
  source_code_hash = data.archive_file.lambda.output_base64sha256

  environment {
    variables = {
      DYNAMODB_TABLE = aws_dynamodb_table.main.name
      SQS_QUEUE_URL  = aws_sqs_queue.main.url
      ENVIRONMENT    = var.environment
    }
  }

  # Ensure the log group exists (with our retention) before the function
  # auto-creates one with default settings.
  depends_on = [
    aws_iam_role_policy_attachment.lambda_basic,
    aws_cloudwatch_log_group.lambda,
  ]
}
