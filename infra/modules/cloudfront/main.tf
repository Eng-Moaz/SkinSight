# AWS built-in policy that turns caching off, so every request reaches the app
data "aws_cloudfront_cache_policy" "no_cache" {
  name = "Managed-CachingDisabled"
}

resource "aws_cloudfront_distribution" "this" {
  enabled = true

  # The origin is the server CloudFront forwards to (our frontend)
  origin {
    origin_id   = "frontend"
    domain_name = var.origin_domain

    custom_origin_config {
      http_port  = 80
      https_port = 443
      # users get https from CloudFront; CloudFront talks plain http to the frontend
      origin_protocol_policy = "http-only"
      origin_ssl_protocols   = ["TLSv1.2"]
    }
  }

  default_cache_behavior {
    target_origin_id = "frontend"
    # http requests from users are redirected to https
    viewer_protocol_policy = "redirect-to-https"
    # POST is needed to upload photos
    allowed_methods = ["GET", "HEAD", "OPTIONS", "PUT", "POST", "PATCH", "DELETE"]
    cached_methods  = ["GET", "HEAD"]
    cache_policy_id = data.aws_cloudfront_cache_policy.no_cache.id
  }

  # no country is blocked
  restrictions {
    geo_restriction {
      restriction_type = "none"
    }
  }

  # use the free *.cloudfront.net certificate
  viewer_certificate {
    cloudfront_default_certificate = true
  }
}
