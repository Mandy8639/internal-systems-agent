# Starter Terraform module for the internal-systems automation demo.
#
# This is a STARTER module: it declares the three pieces of
# infrastructure the automation workflows need — an object store for
# the knowledge corpus, a queue for automation jobs, and a schedule
# that triggers a nightly re-index — and it passes `terraform validate`
# in CI. It has never been applied to a real account, manages no real
# resources, and is not production infrastructure. See README.md in
# this directory for the honest scope.

terraform {
  required_version = ">= 1.5"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

# Object storage for the internal knowledge corpus the RAG workflow
# retrieves over.
resource "aws_s3_bucket" "knowledge_corpus" {
  bucket = "${var.project_name}-knowledge-corpus"

  tags = {
    Project   = var.project_name
    ManagedBy = "terraform-starter"
  }
}

resource "aws_s3_bucket_versioning" "knowledge_corpus" {
  bucket = aws_s3_bucket.knowledge_corpus.id

  versioning_configuration {
    status = "Enabled"
  }
}

# Queue for automation jobs produced by the workflows (draft actions
# waiting on a human approver land here in the demo architecture).
resource "aws_sqs_queue" "automation_jobs" {
  name                       = "${var.project_name}-automation-jobs"
  visibility_timeout_seconds = 300
  message_retention_seconds  = 1209600 # 14 days

  tags = {
    Project   = var.project_name
    ManagedBy = "terraform-starter"
  }
}

# Nightly schedule that would trigger a corpus re-index.
resource "aws_cloudwatch_event_rule" "nightly_reindex" {
  name                = "${var.project_name}-nightly-reindex"
  description         = "Nightly trigger for knowledge corpus re-indexing"
  schedule_expression = var.reindex_schedule

  tags = {
    Project   = var.project_name
    ManagedBy = "terraform-starter"
  }
}

resource "aws_cloudwatch_event_target" "reindex_queue" {
  rule = aws_cloudwatch_event_rule.nightly_reindex.name
  arn  = aws_sqs_queue.automation_jobs.arn
}
