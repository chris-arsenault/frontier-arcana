# The role publish-page.yml assumes. It can write page folders and the home page.
# "*/*" leaves the other files at the bucket root out of reach.

locals {
  # GitHub accounts whose repositories may publish from main.
  publishers = ["chris-arsenault", "BZedhub"]
}

data "aws_iam_openid_connect_provider" "github" {
  url = "https://token.actions.githubusercontent.com"
}

resource "aws_iam_role" "publish" {
  name = "${local.prefix}-publish"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Federated = data.aws_iam_openid_connect_provider.github.arn }
      Action    = "sts:AssumeRoleWithWebIdentity"
      Condition = {
        StringEquals = { "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com" }
        # Newer repositories put account and repository IDs after an "@", which
        # is not a legal character in either name.
        StringLike = {
          "token.actions.githubusercontent.com:sub" = flatten([
            for owner in local.publishers : [
              "repo:${owner}/*:ref:refs/heads/main",
              "repo:${owner}@*/*:ref:refs/heads/main",
            ]
          ])
        }
      }
    }]
  })
}

resource "aws_iam_role_policy" "publish" {
  name = "write-page-folders"
  role = aws_iam_role.publish.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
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
      {
        Effect   = "Allow"
        Action   = ["s3:PutObject", "s3:DeleteObject", "s3:AbortMultipartUpload"]
        Resource = "arn:aws:s3:::${module.site.bucket_name}/*/*"
      },
      {
        Effect   = "Allow"
        Action   = "s3:PutObject"
        Resource = "arn:aws:s3:::${module.site.bucket_name}/index.html"
      },
    ]
  })
}
