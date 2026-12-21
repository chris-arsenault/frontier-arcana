# The function behind every page: asks Claude and lists the pages.

resource "aws_dynamodb_table" "limits" {
  name         = "${local.prefix}-limits"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "id"

  attribute {
    name = "id"
    type = "S"
  }

  ttl {
    attribute_name = "expires_at"
    enabled        = true
  }
}

resource "aws_iam_role" "claude" {
  name = "${local.prefix}-claude"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy_attachment" "claude_logs" {
  role       = aws_iam_role.claude.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

resource "aws_iam_role_policy" "claude" {
  name = "ask-claude-and-list-pages"
  role = aws_iam_role.claude.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = "bedrock:InvokeModel"
        # The global inference profile, and the model it routes to here and in
        # other regions.
        Resource = [
          "arn:aws:bedrock:${local.region}:${data.aws_caller_identity.current.account_id}:inference-profile/global.anthropic.claude-haiku-5-5",
          "arn:aws:bedrock:${local.region}::foundation-model/anthropic.claude-haiku-5-5",
          "arn:aws:bedrock:::foundation-model/anthropic.claude-haiku-5-5",
        ]
      },
      {
        Effect   = "Allow"
        Action   = "dynamodb:UpdateItem"
        Resource = aws_dynamodb_table.limits.arn
      },
      {
        Effect   = "Allow"
        Action   = "s3:ListBucket"
        Resource = "arn:aws:s3:::${module.site.bucket_name}"
      },
      {
        Effect   = "Allow"
        Action   = "s3:GetObject"
        Resource = "arn:aws:s3:::${module.site.bucket_name}/*/app.json"
      },
    ]
  })
}

data "archive_file" "claude" {
  type        = "zip"
  source_file = "${path.module}/../../backend/target/lambda/frontier-arcana-claude/bootstrap"
  output_path = "${path.module}/../../backend/target/lambda/frontier-arcana-claude/bootstrap.zip"
}

resource "aws_cloudwatch_log_group" "claude" {
  name              = "/aws/lambda/${local.prefix}-claude"
  retention_in_days = 14
}

resource "aws_lambda_function" "claude" {
  function_name    = "${local.prefix}-claude"
  role             = aws_iam_role.claude.arn
  handler          = "bootstrap"
  runtime          = "provided.al2023"
  architectures    = ["x86_64"]
  timeout          = 120
  memory_size      = 256
  filename         = data.archive_file.claude.output_path
  source_code_hash = data.archive_file.claude.output_base64sha256

  environment {
    variables = {
      LIMITS_TABLE = aws_dynamodb_table.limits.name
      SITE_BUCKET  = module.site.bucket_name
    }
  }

  depends_on = [aws_cloudwatch_log_group.claude]
}

resource "aws_lambda_function_url" "claude" {
  function_name      = aws_lambda_function.claude.function_name
  authorization_type = "AWS_IAM"

  cors {
    allow_origins = ["https://${local.hostname}"]
    allow_methods = ["GET", "POST"]
    allow_headers = ["authorization", "content-type", "x-amz-date", "x-amz-security-token"]
    max_age       = 86400
  }
}
