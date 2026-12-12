data "archive_file" "samples" {
  type        = "zip"
  source_dir  = var.samples_dir
  output_path = "${path.root}/skinsight-samples.zip"
}

resource "aws_s3_bucket" "this" {
  bucket        = var.bucket_name
  force_destroy = true
}

resource "aws_s3_bucket_public_access_block" "this" {
  bucket                  = aws_s3_bucket.this.id
  block_public_acls       = true
  ignore_public_acls      = true
  block_public_policy     = false
  restrict_public_buckets = false
}

resource "aws_s3_bucket_policy" "public_download" {
  bucket = aws_s3_bucket.this.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = "*"
      Action    = "s3:GetObject"
      Resource  = "${aws_s3_bucket.this.arn}/skinsight-samples.zip"
    }]
  })

  depends_on = [aws_s3_bucket_public_access_block.this]
}

resource "aws_s3_object" "samples" {
  bucket              = aws_s3_bucket.this.id
  key                 = "skinsight-samples.zip"
  source              = data.archive_file.samples.output_path
  etag                = data.archive_file.samples.output_md5
  content_type        = "application/zip"
  content_disposition = "attachment; filename=\"skinsight-samples.zip\""
}
