# The landing page and claude.js at the bucket root. Each published repository
# has one folder beside them, which Terraform does not manage.
module "site" {
  source         = "git::https://github.com/chris-arsenault/ahara-tf-patterns.git//modules/website"
  prefix         = local.prefix
  hostname       = local.hostname
  site_directory = "${path.module}/../../site"
  encrypt        = false
}

# Separate from the site files, which the module lets browsers keep for a year.
resource "aws_s3_object" "claude_js" {
  bucket        = module.site.bucket_name
  key           = "claude.js"
  content_type  = "application/javascript"
  cache_control = "no-cache"
  content = join("\n", [
    "const FRONTIER_ARCANA_CONFIG = ${jsonencode({
      region         = local.region
      identityPoolId = aws_cognito_identity_pool.guests.id
      apiUrl         = aws_lambda_function_url.claude.function_url
    })};",
    file("${path.module}/../../client/claude.js"),
    file("${path.module}/../../client/footer.js"),
  ])
}
