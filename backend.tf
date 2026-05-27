terraform {

  backend "s3" {

    bucket         = "oa-prod-terraform-state-bucket"

    key            = "gitlab-testing/terraform.tfstate"

    region         = "ap-south-1"

    dynamodb_table = "terraform-lock-table"

    encrypt        = true
  }
}