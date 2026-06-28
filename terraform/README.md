# CloudPilot Terraform Project

A complete, production-ready Terraform project that deploys a serverless API stack on AWS:

- **IAM Role + least-privilege policies** for Lambda
- **Lambda Function** (Python 3.12), auto-packaged via `archive_file` (no manual ZIP)
- **API Gateway HTTP API** integrated with Lambda (default route + invoke permission)
- **DynamoDB table** (PAY_PER_REQUEST, SSE, point-in-time recovery)
- **SQS queue** with a **dead-letter queue** and server-side encryption
- **CloudWatch Log Groups** with configurable retention
- **Outputs** for all key ARNs and endpoints

All resource names are derived from `project_name`, `environment`, and a stable
random suffix to avoid naming conflicts. No placeholders, no fake ARNs.

## File Layout

```
terraform/
├── versions.tf      # Terraform + provider version constraints
├── provider.tf      # AWS provider (region from variable, default_tags)
├── variables.tf     # Input variables with validation
├── locals.tf        # Naming + tagging + random suffix
├── iam.tf           # Lambda IAM role, policies, attachments
├── lambda.tf        # Lambda function + archive_file packaging
├── apigateway.tf    # HTTP API, integration, route, stage, permission
├── dynamodb.tf      # DynamoDB table
├── sqs.tf           # SQS main queue + DLQ + redrive policies
├── cloudwatch.tf    # Log groups
├── outputs.tf       # Outputs
├── README.md        # This file
└── lambda/
    └── index.py     # Python 3.12 handler (returns "Hello from CloudPilot")
```

## Prerequisites

- Terraform >= 1.5.0
- AWS credentials configured via the standard credential chain
  (`aws configure`, environment variables, or an IAM role). **No credentials are
  hardcoded.**

## Configuration

Override any variable via `-var`, a `*.tfvars` file, or environment variables.

| Variable | Default | Description |
|----------|---------|-------------|
| `project_name` | `cloudpilot` | Resource name prefix |
| `environment` | `dev` | One of `dev`, `staging`, `prod` |
| `aws_region` | `ap-south-1` | Deployment region |
| `tags` | `{}` | Extra tags on every resource |
| `lambda_memory` | `256` | Lambda memory (MB) |
| `lambda_timeout` | `30` | Lambda timeout (seconds) |
| `log_retention_days` | `14` | CloudWatch log retention |

## Deploy

```bash
cd terraform

terraform init
terraform fmt
terraform validate
terraform plan
terraform apply -auto-approve
```

### Example with overrides

```bash
terraform apply -auto-approve \
  -var="project_name=shopeasy" \
  -var="environment=prod" \
  -var="aws_region=ap-south-1"
```

## Test the API

After apply, Terraform prints `api_endpoint`. Call it:

```bash
curl "$(terraform output -raw api_endpoint)"
# {"message": "Hello from CloudPilot"}
```

## Destroy

```bash
terraform destroy -auto-approve
```

## Notes

- The Lambda ZIP is built automatically from `lambda/` at plan/apply time into
  `.build/lambda.zip`.
- DynamoDB uses on-demand billing with encryption and point-in-time recovery.
- The SQS main queue redrives failed messages to the DLQ after 5 attempts.
- IAM permissions are scoped to the specific DynamoDB table and SQS queue
  created by this project (least privilege).
