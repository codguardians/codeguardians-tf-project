# codguardians: 🤖 AI Self-Healing Pipeline

Welcome to **codguardians**! This project implements a fully autonomous, language-agnostic AI agent powered by Anthropic's Claude. It monitors your CI/CD pipelines and production endpoints, automatically diagnosing failures, generating code fixes, and opening GitHub Pull Requests to resolve issues without human intervention.

### 🌟 Live Repository Examples
You can see this pipeline actively running in the following reference repositories:
* **Python (Pytest):** [arghya0696/sample-project](https://github.com/arghya0696/sample-project)
* **Java (Spring Boot / Maven):** [arghya0696/github-action-demo](https://github.com/arghya0696/github-action-demo)
* **Terraform (HCL):** [codguardians/codeguardians-tf-project](https://github.com/codguardians/codeguardians-tf-project)

---

## 🚀 Key Features

* **CI/CD Test Healing:** Automatically catches failing tests or compilation errors, extracts logs, and rewrites broken application logic.
* **Production Health Healing:** Monitors live application `/health` and `/logs` endpoints. If the app goes down, it diagnoses the stack trace and generates a hotfix.
* **SonarQube Healing:** Integrates with SonarCloud to automatically resolve code smells and security vulnerabilities.
* **Infrastructure (Terraform) Healing:** Detects `terraform validate` failures (undeclared variables, invalid references, missing arguments) and raises a fix PR automatically.
* **100% Language Agnostic:** The execution scripts contain zero language-specific logic. You can switch from Java to Python to Terraform simply by swapping out the JSON configuration file.
* **Automated GitOps:** Automatically creates feature branches (e.g., `ai-fix-...`), stages files, commits changes as `github-actions[bot]`, and opens a detailed PR using the GitHub CLI.

---

## 📂 Architecture & File Structure

All automation scripts and configurations live inside the `.github/scripts/` directory.

| Component | Description |
| :--- | :--- |
| `self_healer.py` | The core, language-agnostic agent that intercepts CI/CD failures, reads error logs, parses Claude's XML tags (`<files>` and `<code>`), and applies fixes locally. Works for Java, Python, and Terraform. |
| `health_healer.py` | Production monitor. Pings the health URL. If the status is not `"UP"`, it pulls recent logs, sends them to Claude, and generates a hotfix PR. |
| `sonar_healer.py` | Connects to the Sonar API to automatically resolve static analysis issues and security vulnerabilities. |
| `git_manager.py` | Git wrapper that handles dynamic branch creation, commits, and uses `gh pr create` to generate Pull Requests. |
| `ai-skills.json` | The "brain" configuration. Defines `test_command`, `test_reports_glob`, and language-specific rules (like Spring DI rules, Python exception handling, or Terraform variable rules). |
| `coding-standards.md` | Team standards strictly enforced by the AI, ensuring fixes use modern features and adhere to your architectural guidelines. |

---

## ⚙️ Configuration

### 1. The `ai-skills.json`
This file makes the pipeline language-agnostic. It controls how the AI reads reports and executes tests.
* **`model_version`**: The Anthropic model ID to use (e.g., `claude-sonnet-4-6`).
* **`test_command`**: The command the AI uses to validate its own fixes (e.g., `["mvn", "test"]`, `["pytest", "-v"]`, or `["terraform", "validate"]`).
* **`test_reports_glob`**: Where the AI should look for error logs (e.g., `target/surefire-reports/*.txt` or `reports/test-results.xml`).

### 2. The `coding-standards.md`
Define your strict human code review rules here. The AI is instructed to never violate these. For example, you can enforce the use of specific libraries, mandate immutability, forbid renaming classes, or restrict Terraform resource modifications.

---

## 🛠️ GitHub Actions Setup

To enable the Self-Healing pipeline in your repository, configure your GitHub Actions YAML files and add the necessary secrets.

### Required Secrets
Go to **Settings > Secrets and variables > Actions** and add:
* `ANTHROPIC_API_KEY`: Your Claude API key.
* `SONAR_TOKEN`: (Optional) Your SonarCloud token if using the Sonar healer script.

### Permissions Requirement
Your GitHub Actions workflow file must explicitly grant write permissions to allow the bot to create branches and PRs:
```yaml
permissions:
  contents: write
  pull-requests: write
```

---

### 💻 CI/CD Workflow Examples

**For Python (`python-build.yml`):**
Executes `pytest` and triggers the AI script if the step fails.

```yaml
      - name: Stage 2 - Run Tests
        run: |
          mkdir -p reports
          pytest --junitxml=reports/test-results.xml -v

      - name: Stage 3 - AI Self-Healing Agent (Test Failures)
        if: failure()
        env:
          ANTHROPIC_API_KEY: ${{ secrets.ANTHROPIC_API_KEY }}
        run: |
          echo "Tests failed. Invoking AI self-healing script..."
          python .github/scripts/self_healer.py
```

**For Java (`maven-build.yml`):**
Executes `mvn test` and triggers the AI script if the step fails.

```yaml
    - name: Stage 3 - Run Maven Test
      run: mvn test

    - name: Stage 5 - AI Self-Healing Agent (Test Failures)
      if: failure()
      env:
        ANTHROPIC_API_KEY: ${{ secrets.ANTHROPIC_API_KEY }}
      run: |
        echo "Tests failed. Invoking AI self-healing script..."
        python .github/scripts/self_healer.py
```

**For Terraform (`terraform-ci.yml`):**
Runs `terraform validate/ plan/ apply` and triggers the AI script if it fails.

```yaml
jobs:
  terraform-plan:
    name: "Stage 1 · Terraform Validate"
    runs-on: ubuntu-latest
    outputs:
      plan_output: ${{ steps.capture.outputs.plan_output }}

    steps:
      - uses: actions/checkout@v4

      - uses: hashicorp/setup-terraform@v3
        with:
          terraform_version: "1.7.0"

      - name: Terraform Init (local backend, no AWS creds needed)
        run: terraform init -input=false -backend=false

      # Run validate but don't fail yet — capture output first
      - name: Terraform Validate
        id: validate
        run: |
          set +e
          terraform validate 2>&1 | tee /tmp/validate_output.txt
          echo "exitcode=${PIPESTATUS[0]}" >> $GITHUB_OUTPUT

      # Always runs so the error text is available to the self-heal job
      - name: Capture error output
        id: capture
        if: always()
        run: |
          OUTPUT=$(cat /tmp/validate_output.txt | tail -80)
          echo "plan_output<<EOF" >> $GITHUB_OUTPUT
          echo "$OUTPUT"          >> $GITHUB_OUTPUT
          echo "EOF"              >> $GITHUB_OUTPUT

      - name: Fail if validate errored
        if: steps.validate.outputs.exitcode != '0'
        run: exit 1

  self-heal:
    name: "Stage 2 · AI Self-Heal"
    runs-on: ubuntu-latest
    needs: terraform-plan
    if: failure()

    steps:
      - uses: actions/checkout@v4
        with:
          token: ${{ secrets.GITHUB_TOKEN }}
          fetch-depth: 0

      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"

      # terraform binary is required for the healer's validate retry loop
      - uses: hashicorp/setup-terraform@v3
        with:
          terraform_version: "1.7.0"

      - name: Terraform Init (needed for validate retry)
        run: terraform init -input=false -backend=false

      - name: Install Python dependencies
        run: pip install anthropic requests

      # Bridge: write the captured error into the path self_healer.py already knows
      - name: Write Terraform error into surefire-reports path
        env:
          PLAN_OUTPUT: ${{ needs.terraform-plan.outputs.plan_output }}
        run: |
          mkdir -p target/surefire-reports
          echo "$PLAN_OUTPUT" > target/surefire-reports/terraform-validate.txt

      - name: Run AI Self-Healer
        env:
          ANTHROPIC_API_KEY: ${{ secrets.ANTHROPIC_API_KEY }}
          GITHUB_TOKEN:      ${{ secrets.GITHUB_TOKEN }}
        run: python .github/scripts/self_healer.py
```

The corresponding `ai-skills.json` for Terraform (drop this into `.github/scripts/`):

```json
{
  "model_version": "claude-sonnet-4-6",
  "test_reports_glob": "target/surefire-reports/*.txt",
  "test_command": ["terraform", "validate"],
  "cleanup_directories": ["target/surefire-reports"],
  "max_retries": 3,
  "compilation_error_identifier": "Terraform Configuration Error",
  "fallback_exception_regex": "(Error|Warning|failed|undeclared|Invalid)",

  "file_extraction_prompt": [
    "Analyze the following Terraform error log to identify which .tf source files need to be modified.",
    "",
    "CRITICAL EXTRACTION CONSTRAINTS:",
    "1. Identify ONLY the .tf file(s) that must be edited to fix the root cause.",
    "2. DO NOT return provider lock files (.terraform.lock.hcl) or state files.",
    "3. For 'undeclared variable' errors, the fix is always in variables.tf.",
    "4. For 'invalid reference' or 'unknown attribute' errors, look at the resource file containing the bad reference.",
    "",
    "{dynamic_knowledge_base}",
    "",
    "Error Log:",
    "{stack_trace}"
  ],

  "fix_generation_system_prompt": [
    "You are a Senior DevOps / Terraform engineer fixing a CI/CD pipeline failure.",
    "You must strictly adhere to the following constraints.",
    "",
    "CRITICAL CONSTRAINTS:",
    "1. Make the SMALLEST possible change to fix the error — do not restructure the file.",
    "2. NEVER rename resources, change provider configuration, or alter unrelated blocks.",
    "3. NEVER remove existing variables, outputs, or resources.",
    "4. Preserve all existing comments.",
    "",
    "### CODING STANDARDS ###",
    "{coding_standards}",
    "",
    "{dynamic_knowledge_base}"
  ],

  "fix_generation_user_prompt": [
    "The following Terraform configuration has a {exc_type}.",
    "",
    "Error Log:",
    "{stack_trace}",
    "",
    "File to fix ({file_path}):",
    "{code}",
    "",
    "Fix the {exc_type} in the file above by addressing the exact root cause shown in the error log."
  ],

  "target_exceptions": [],

  "terraform_rules": [
    "Undeclared variable: add the missing variable block to variables.tf with an appropriate type and default.",
    "Invalid reference / unknown attribute: fix the attribute name or resource reference at the line indicated.",
    "Missing required argument: add the required argument to the resource block.",
    "Cycle error: restructure the resource dependencies to break the cycle."
  ]
}
```