# S3 landing bucket and the read-only role Snowflake uses to load from it.
#
# NEVER APPLIED. This has only been checked with `terraform validate`. Applying it
# creates billable S3 storage and needs a Snowflake account.

terraform {
  required_version = ">= 1.9"
  required_providers {
    aws       = { source = "hashicorp/aws", version = "~> 6.0" }
    snowflake = { source = "snowflakedb/snowflake", version = "~> 2.0" }
  }
}

provider "aws" {
  region = var.region
  default_tags { tags = { project = "github-pulse-warehouse" } }
}

# Reads its login from SNOWFLAKE_* environment variables.
provider "snowflake" {
  preview_features_enabled = ["snowflake_storage_integration_aws_resource"]
}

data "aws_caller_identity" "me" {}

locals {
  bucket    = "github-pulse-${data.aws_caller_identity.me.account_id}"
  role_name = "github-pulse-snowflake"
  # Built by hand: the integration needs the role ARN and the role needs the
  # integration's user, so referring to the resource here would be a cycle.
  role_arn = "arn:aws:iam::${data.aws_caller_identity.me.account_id}:role/${local.role_name}"
}

resource "aws_s3_bucket" "raw" {
  bucket        = local.bucket
  force_destroy = true # so `terraform destroy` always works; the data can be re-downloaded
}

resource "aws_s3_bucket_public_access_block" "raw" {
  bucket                  = aws_s3_bucket.raw.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# Raw files can be fetched again, so do not pay to keep them.
resource "aws_s3_bucket_lifecycle_configuration" "raw" {
  bucket = aws_s3_bucket.raw.id
  rule {
    id     = "expire-raw"
    status = "Enabled"
    filter { prefix = "events/" }
    expiration { days = 30 }
  }
}

resource "snowflake_storage_integration_aws" "s3" {
  name                      = "GITHUB_PULSE_S3"
  storage_provider          = "S3"
  storage_aws_role_arn      = local.role_arn
  storage_allowed_locations = ["s3://${local.bucket}/events/"]
  enabled                   = true
}

resource "snowflake_warehouse" "xs" {
  name                = "GITHUB_PULSE_WH"
  warehouse_size      = "XSMALL"
  auto_suspend        = 60 # seconds
  auto_resume         = "true"
  initially_suspended = true
}

data "aws_iam_policy_document" "trust" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "AWS"
      identifiers = [snowflake_storage_integration_aws.s3.describe_output[0].iam_user_arn]
    }
    # Stops another Snowflake customer from using this role.
    condition {
      test     = "StringEquals"
      variable = "sts:ExternalId"
      values   = [snowflake_storage_integration_aws.s3.describe_output[0].external_id]
    }
  }
}

data "aws_iam_policy_document" "read" {
  statement {
    actions   = ["s3:GetObject", "s3:GetObjectVersion"]
    resources = ["${aws_s3_bucket.raw.arn}/events/*"]
  }
  statement {
    actions   = ["s3:ListBucket", "s3:GetBucketLocation"]
    resources = [aws_s3_bucket.raw.arn]
  }
}

resource "aws_iam_role" "snowflake" {
  name               = local.role_name
  assume_role_policy = data.aws_iam_policy_document.trust.json
}

resource "aws_iam_role_policy" "read" {
  name   = "read-raw-events"
  role   = aws_iam_role.snowflake.id
  policy = data.aws_iam_policy_document.read.json
}
