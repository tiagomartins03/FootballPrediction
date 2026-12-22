# Environments and deployment

## Local (Docker)

`FP_ENV` in `.env` picks the dbt target and the DuckDB file (`data/warehouse/fp_<env>.duckdb`).
Use `dev` day to day; switch to `qa` to test a change against a clean warehouse.

## AWS (Terraform)

Each environment is a separate root module with its own state:

```
infra/terraform/
├── modules/        data_lake · ecr · iam · budget   (written once)
└── envs/
    ├── dev/        terraform.tfvars: small budget, short retention, creates GitHub OIDC provider
    ├── qa/
    └── prd/        longer retention, no force-destroy on data
```

### First-time setup

1. Install the AWS CLI and Terraform, then `aws configure` with an admin profile **for bootstrap only**.
2. Edit `terraform.tfvars` in each env (`github_repository`, `budget_alert_emails`).
3. Optional but recommended: create an S3 bucket + DynamoDB table for remote state and uncomment
   the `backend "s3"` block in each `main.tf`.
4. Apply dev first (it creates the account-wide GitHub OIDC provider):

   ```bash
   cd infra/terraform/envs/dev
   terraform init
   terraform plan
   terraform apply
   ```

5. In GitHub: *Settings > Environments*, create `dev`, `qa`, `prd`; add required reviewers to
   `qa` and `prd`; add secrets `AWS_ROLE_ARN` (output `ci_role_arn`) and `AWS_TERRAFORM_ROLE_ARN`.
6. When you're not using it: `terraform destroy` in dev/qa to avoid costs.

### Promotion flow

```
PR ──► CI: ruff, pytest, end-to-end on synthetic data, terraform fmt/validate
merge to main ──► CD: dev (automatic) ──► qa (approval) ──► prd (approval)
```

The same commit SHA (image tag) moves through the environments; only configuration changes.

## Moving the pipeline to AWS (roadmap)

| Local | AWS |
|---|---|
| `data/lake` | S3 bucket `fp-<env>-lake-<account>` (`LAKE_PATH=s3a://...`) |
| Spark local mode | EMR Serverless (same PySpark code) |
| dbt-duckdb | dbt-athena on the Glue database `fp_<env>` |
| Airflow in Docker | MWAA, or Airflow on a small EC2 instance (cheaper for a personal project) |
| `fp` tasks | ECS Fargate tasks using the image in ECR |
