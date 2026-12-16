# Website: a private S3 bucket behind CloudFront. CloudFront also forwards /api/* to the load
# balancer, so the browser sees one HTTPS origin for both the site and the API (no CORS needed).
#
#   https://<distribution>/                 -> S3: the React build
#   https://<distribution>/previews/pr-12/  -> S3: the build from pull request #12
#   https://<distribution>/api/*            -> ALB -> ECS API tasks (never cached)

resource "aws_s3_bucket" "site" {
  # checkov:skip=CKV_AWS_144:Cross-region replication isn't needed; the site is rebuilt from git on every deploy.
  # checkov:skip=CKV_AWS_18:Access logs would need a second bucket; CloudFront metrics cover traffic.
  # checkov:skip=CKV2_AWS_62:No event notifications are needed.
  # checkov:skip=CKV_AWS_145:SSE-S3 encryption; a customer KMS key would also need CloudFront key grants and costs extra.
  bucket        = "${var.name}-site-${var.account_id}"
  force_destroy = true # contents are build output, safe to delete with the stack
}

resource "aws_s3_bucket_ownership_controls" "site" {
  bucket = aws_s3_bucket.site.id
  rule {
    object_ownership = "BucketOwnerEnforced"
  }
}

resource "aws_s3_bucket_public_access_block" "site" {
  bucket                  = aws_s3_bucket.site.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_versioning" "site" {
  bucket = aws_s3_bucket.site.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "site" {
  bucket = aws_s3_bucket.site.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "site" {
  bucket = aws_s3_bucket.site.id

  rule {
    id     = "expire-replaced-files"
    status = "Enabled"
    filter {}
    noncurrent_version_expiration {
      noncurrent_days = 14
    }
    abort_incomplete_multipart_upload {
      days_after_initiation = 1
    }
  }

  # Safety net: previews are deleted when their PR closes, and in any case after 30 days.
  rule {
    id     = "expire-old-previews"
    status = "Enabled"
    filter {
      prefix = "previews/"
    }
    expiration {
      days = 30
    }
  }
}

resource "aws_cloudfront_origin_access_control" "site" {
  name                              = "${var.name}-site"
  description                       = "CloudFront reads the private site bucket"
  origin_access_control_origin_type = "s3"
  signing_behavior                  = "always"
  signing_protocol                  = "sigv4"
}

data "aws_iam_policy_document" "site" {
  statement {
    sid       = "CloudFrontReadOnly"
    actions   = ["s3:GetObject"]
    resources = ["${aws_s3_bucket.site.arn}/*"]
    principals {
      type        = "Service"
      identifiers = ["cloudfront.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "AWS:SourceArn"
      values   = [aws_cloudfront_distribution.this.arn]
    }
  }
  statement {
    sid       = "DenyInsecureTransport"
    effect    = "Deny"
    actions   = ["s3:*"]
    resources = [aws_s3_bucket.site.arn, "${aws_s3_bucket.site.arn}/*"]
    principals {
      type        = "*"
      identifiers = ["*"]
    }
    condition {
      test     = "Bool"
      variable = "aws:SecureTransport"
      values   = ["false"]
    }
  }
}

resource "aws_s3_bucket_policy" "site" {
  bucket     = aws_s3_bucket.site.id
  policy     = data.aws_iam_policy_document.site.json
  depends_on = [aws_s3_bucket_public_access_block.site]
}

# Serves index.html for "/" and for preview folders, since S3 has no directory index of its own.
resource "aws_cloudfront_function" "index_rewrite" {
  name    = "${var.name}-index-rewrite"
  runtime = "cloudfront-js-2.0"
  comment = "Map folder URLs to index.html (site root and PR previews)"
  publish = true
  code    = file("${path.module}/index-rewrite.js")
}

# AWS-managed policies, looked up by name.
data "aws_cloudfront_cache_policy" "optimized" {
  name = "Managed-CachingOptimized"
}

data "aws_cloudfront_cache_policy" "disabled" {
  name = "Managed-CachingDisabled"
}

# Forward everything the API needs, plus the viewer's real IP for the login rate limiter.
resource "aws_cloudfront_origin_request_policy" "api" {
  name    = "${var.name}-api"
  comment = "All query strings and cookies, plus the headers the API reads"

  cookies_config {
    cookie_behavior = "all"
  }
  query_strings_config {
    query_string_behavior = "all"
  }
  headers_config {
    header_behavior = "allViewerAndWhitelistCloudFront"
    headers {
      items = ["CloudFront-Viewer-Address"]
    }
  }
}

resource "aws_cloudfront_response_headers_policy" "security" {
  # checkov:skip=CKV_AWS_259:HSTS is set for one year; the preload flag only makes sense for a custom domain submitted to the preload list.
  name    = "${var.name}-security-headers"
  comment = "HSTS, CSP and friends for the website"

  security_headers_config {
    strict_transport_security {
      access_control_max_age_sec = 31536000
      include_subdomains         = true
      preload                    = false
      override                   = true
    }
    content_type_options {
      override = true
    }
    frame_options {
      frame_option = "DENY"
      override     = true
    }
    referrer_policy {
      referrer_policy = "strict-origin-when-cross-origin"
      override        = true
    }
    content_security_policy {
      override = true
      content_security_policy = join("; ", [
        "default-src 'self'",
        "script-src 'self'",
        "style-src 'self' 'unsafe-inline'",
        "img-src 'self' data: blob: ${join(" ", var.map_hosts)}",
        "connect-src 'self' ${join(" ", var.map_hosts)}",
        "font-src 'self' data:",
        "worker-src 'self' blob:",
        "child-src blob:",
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
        "frame-ancestors 'none'",
      ])
    }
  }
}

resource "aws_cloudfront_distribution" "this" {
  # checkov:skip=CKV_AWS_68:WAF costs $5+/month; the API has its own rate limiting and input limits.
  # checkov:skip=CKV_AWS_86:Standard logging needs a log bucket; CloudFront's built-in reports are enough here.
  # checkov:skip=CKV_AWS_174:The default *.cloudfront.net certificate already negotiates TLS 1.2+ with modern browsers; a custom TLS policy needs a custom domain.
  # checkov:skip=CKV_AWS_310:Origin failover needs a second origin; not worth it for one region.
  # checkov:skip=CKV_AWS_374:Geo restriction isn't wanted for a public portfolio site.
  # checkov:skip=CKV2_AWS_42:A custom certificate needs a custom domain; see ADR 0004.
  # checkov:skip=CKV2_AWS_47:WAF, see CKV_AWS_68.
  # checkov:skip=CKV2_AWS_32:The security headers policy is attached to the default behavior; the API behavior returns JSON only.
  enabled             = true
  is_ipv6_enabled     = true
  comment             = "${var.name} website and API"
  default_root_object = "index.html"
  price_class         = "PriceClass_100" # North America and Europe edges only: cheapest
  http_version        = "http2and3"

  origin {
    origin_id                = "site"
    domain_name              = aws_s3_bucket.site.bucket_regional_domain_name
    origin_access_control_id = aws_cloudfront_origin_access_control.site.id
  }

  origin {
    origin_id   = "api"
    domain_name = var.alb_dns_name

    custom_origin_config {
      http_port              = 80
      https_port             = 443
      origin_protocol_policy = "http-only"
      origin_ssl_protocols   = ["TLSv1.2"]
      origin_read_timeout    = 30
    }

    custom_header {
      name  = "X-Origin-Verify"
      value = var.origin_verify_secret
    }
  }

  default_cache_behavior {
    target_origin_id           = "site"
    viewer_protocol_policy     = "redirect-to-https"
    allowed_methods            = ["GET", "HEAD", "OPTIONS"]
    cached_methods             = ["GET", "HEAD"]
    compress                   = true
    cache_policy_id            = data.aws_cloudfront_cache_policy.optimized.id
    response_headers_policy_id = aws_cloudfront_response_headers_policy.security.id

    function_association {
      event_type   = "viewer-request"
      function_arn = aws_cloudfront_function.index_rewrite.arn
    }
  }

  ordered_cache_behavior {
    path_pattern             = "/api/*"
    target_origin_id         = "api"
    viewer_protocol_policy   = "https-only"
    allowed_methods          = ["GET", "HEAD", "OPTIONS", "PUT", "POST", "PATCH", "DELETE"]
    cached_methods           = ["GET", "HEAD"]
    compress                 = true
    cache_policy_id          = data.aws_cloudfront_cache_policy.disabled.id
    origin_request_policy_id = aws_cloudfront_origin_request_policy.api.id
  }

  restrictions {
    geo_restriction {
      restriction_type = "none"
    }
  }

  viewer_certificate {
    cloudfront_default_certificate = true
  }
}
