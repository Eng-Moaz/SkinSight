output "samples_url" {
  value = "https://${aws_s3_bucket.this.bucket_regional_domain_name}/${aws_s3_object.samples.key}"
}
