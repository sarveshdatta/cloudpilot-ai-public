# SQS main queue with a dead-letter queue (DLQ).

# Dead-letter queue for messages that fail processing.
resource "aws_sqs_queue" "dlq" {
  name                      = local.sqs_dlq_name
  message_retention_seconds = 1209600 # 14 days (max)
  sqs_managed_sse_enabled   = true    # Server-side encryption (SSE-SQS)
}

# Main application queue.
resource "aws_sqs_queue" "main" {
  name                       = local.sqs_name
  visibility_timeout_seconds = 60
  message_retention_seconds  = 345600 # 4 days
  receive_wait_time_seconds  = 10     # Long polling
  sqs_managed_sse_enabled    = true   # Server-side encryption (SSE-SQS)

  # Route failed messages to the DLQ after 5 receive attempts.
  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.dlq.arn
    maxReceiveCount     = 5
  })
}

# Restrict the DLQ to only receive redriven messages from the main queue.
resource "aws_sqs_queue_redrive_allow_policy" "dlq" {
  queue_url = aws_sqs_queue.dlq.id

  redrive_allow_policy = jsonencode({
    redrivePermission = "byQueue"
    sourceQueueArns   = [aws_sqs_queue.main.arn]
  })
}
