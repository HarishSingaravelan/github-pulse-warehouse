output "bucket" {
  value       = aws_s3_bucket.raw.bucket
  description = "Where ingestion should upload the hourly Parquet files."
}
