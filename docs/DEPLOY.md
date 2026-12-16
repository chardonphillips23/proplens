# Deploying PropLens to AWS

About 45 minutes the first time, most of it waiting for AWS. Everything after that is a `git push`.

**Cost:** about $50–55/month while it's running (see ADR 0004). On a Free-plan account this comes out of your credits; AWS doesn't charge your card unless you upgrade to a paid plan. A budget alarm emails you at 50% and 80% of `monthly_budget_usd`.

## 0. One-time tools (Mac)
```bash
brew install awscli jq gh hashicorp/tap/terraform
terraform version   # 1.11 or newer
```

## 1. AWS account and CLI sign-in
1. Create the AWS account (Free plan), sign in as root, and **turn on MFA for root**.
2. In IAM, create a user for yourself (for example `cj-admin`) with the `AdministratorAccess` policy and MFA. Don't use root for day-to-day work.
3. Create an access key for that user (IAM → user → Security credentials → "Command Line Interface"), then on your Mac run `aws configure` and choose region `us-east-1`. You type the key into the AWS CLI yourself; it never goes in this repo.
4. Check: `aws sts get-caller-identity`

## 2. State bucket (once per AWS account)
```bash
cd infra/terraform/bootstrap
terraform init && terraform apply
# note the output: state_bucket = "proplens-tfstate-<account id>"
```

## 3. Create the production stack
```bash
cd ../envs/prod
cp terraform.tfvars.example terraform.tfvars   # set alert_email; keep api_desired_count = 0 for now
terraform init -backend-config="bucket=proplens-tfstate-<account id>"
terraform plan    # read it: ~60 resources, nothing destroyed
terraform apply   # 10–20 minutes; CloudFront is the slow part
```
Then **click the confirmation link** AWS emails to `alert_email`, or alarms won't reach you.

## 4. Connect GitHub to the stack
```bash
cd ~/Desktop/proplens
gh auth status                                  # signed in as chardonphillips23
infra/scripts/set-github-variables.sh           # copies Terraform outputs into repo variables
```

## 5. First release
1. GitHub → **Actions → Deploy → Run workflow** (branch `main`). It builds the ARM64 image, pushes it to ECR, runs database migrations, and rolls out the API.
2. Start the API: in `terraform.tfvars` set `api_desired_count = 1`, then `terraform apply`.
3. Load the sample data and demo account (once):
   ```bash
   eval "$(infra/scripts/env-from-terraform.sh)"
   infra/scripts/ecs.sh run python -m app.seed
   ```
4. Open the site: `terraform -chdir=infra/terraform/envs/prod output site_url`

From now on, every push to `main` that passes CI deploys itself, and every pull request gets a preview link in a comment.

## Everyday commands
| What | Command |
|---|---|
| Watch API logs | `aws logs tail /ecs/proplens-prod --follow --filter-pattern '-"GET /api/health"'` |
| Run a one-off command | `infra/scripts/ecs.sh run python -m app.seed --reset` |
| Roll back | Re-run an earlier successful **Deploy** run (it reuses that commit's image) |
| Rotate all passwords | bump `secrets_version` in tfvars, `terraform apply`, then re-run Deploy so tasks pick them up |

## Tear down (stop all charges) and rebuild
```bash
cd infra/terraform/envs/prod
# in terraform.tfvars: allow_teardown = true
terraform apply      # turns off deletion protection
terraform destroy
```
The state bucket stays (pennies). To rebuild, set `allow_teardown = false`, `api_desired_count = 0`, and repeat steps 3–5. CloudFront gets a new URL each rebuild.

## If something goes wrong
- **Deploy workflow skipped:** repository variables aren't set yet (step 4).
- **`Not authorized to perform sts:AssumeRoleWithWebIdentity`:** the job must run in the `production` environment, from this repository.
- **Migration task failed:** the error prints the CloudWatch log stream; `aws logs tail /ecs/proplens-prod --since 30m`.
- **Rollout rolled back:** ECS events are printed in the job log; the previous version kept serving.
- **`EntityAlreadyExists` for the GitHub OIDC provider:** set `create_github_oidc_provider = false`.
