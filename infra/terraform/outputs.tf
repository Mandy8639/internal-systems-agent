output "knowledge_corpus_bucket" {
  description = "Name of the corpus bucket the module would create."
  value       = aws_s3_bucket.knowledge_corpus.bucket
}

output "automation_jobs_queue" {
  description = "Name of the automation jobs queue the module would create."
  value       = aws_sqs_queue.automation_jobs.name
}

output "reindex_schedule" {
  description = "Schedule expression for the nightly re-index rule."
  value       = aws_cloudwatch_event_rule.nightly_reindex.schedule_expression
}
