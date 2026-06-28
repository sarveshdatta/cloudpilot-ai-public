# DynamoDB table with on-demand billing, encryption, and PITR.

resource "aws_dynamodb_table" "main" {
  name         = local.dynamodb_name
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "id"

  attribute {
    name = "id"
    type = "S"
  }

  # Server-side encryption (AWS-owned key by default).
  server_side_encryption {
    enabled = true
  }

  # Point-in-time recovery for backup/restore.
  point_in_time_recovery {
    enabled = true
  }
}
