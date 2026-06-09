# AI Self-Healing Terraform Pipeline · Demo Repo

This repository demonstrates the **AI Self-Healing pipeline** for Terraform / infrastructure-as-code.

## What the demo proves

| Step | What happens |
|------|-------------|
| 1 | You push code — `main.tf` references `var.environment_tag`, which is **not declared** in `variables.tf` |
| 2 | `terraform validate` fails with `Error: Reference to undeclared input variable` |
| 3 | The **AI Self-Heal** job activates, feeds the error to Claude |
| 4 | Claude identifies `variables.tf` as the file to fix and adds the missing variable declaration |
| 5 | A PR is automatically raised against your branch with the fix |

## Repo structure

```
.
├── main.tf                          # S3 bucket config (contains deliberate bug)
├── variables.tf                     # Intentionally missing var.environment_tag
├── outputs.tf
├── terraform.tfvars
└── .github/
    ├── workflows/
    │   └── terraform-ci.yml         # CI pipeline (Plan → Self-Heal)
    └── scripts/
        ├── git_manager.py           # Standard — do not modify
        └── tf_self_healer.py        # Terraform-specific healer
```

## Quick start

### 1. Create a new GitHub repo and push this code

```bash
git init
git remote add origin https://github.com/<your-org>/<your-repo>.git
git add .
git commit -m "chore: initial demo commit"
git push -u origin main
```

### 2. Add the required secret

In your repo: **Settings → Secrets and variables → Actions → New repository secret**

| Secret name | Value |
|-------------|-------|
| `ANTHROPIC_API_KEY` | Your Anthropic API key |

`GITHUB_TOKEN` is provided automatically by GitHub Actions.

### 3. Watch the demo

Push to `main` (or any branch). The workflow will:
1. Run `terraform validate` — it **will fail** (undeclared variable)
2. Trigger the Self-Heal job
3. Claude fixes `variables.tf` and opens a PR

### 4. The fix Claude generates

Claude will add this block to `variables.tf`:

```hcl
variable "environment_tag" {
  description = "Tag value for the Environment tag on resources"
  type        = string
  default     = "dev"
}
```

---

## No AWS credentials needed

The pipeline runs `terraform init -backend=false` and `terraform validate`, which work entirely
offline — no AWS account or credentials are required for the demo.

---

## Customising for real pipelines

- Replace the `local backend` init with your real S3/Terraform Cloud backend.
- Add `aws-actions/configure-aws-credentials` for a real `terraform plan`.
- Swap `tf_self_healer.py` with `self_healer.py` for Java/Spring Boot projects.
- Edit `.github/scripts/ai-skills.json` and `coding-standards.md` to tune AI behaviour.
