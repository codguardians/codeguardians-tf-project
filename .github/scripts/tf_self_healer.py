#!/usr/bin/env python3
"""
Terraform Self-Healer
Adapted from self_healer.py — handles Terraform plan/validate failures.
Reads error from /tmp/tf_error_<run_id>.txt, asks Claude to fix the root cause,
commits the fix to a new branch, and raises a PR.
"""

import os
import re
import glob
import json
import anthropic
from pathlib import Path
from git_manager import GitManager
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

api_key = os.environ.get("ANTHROPIC_API_KEY")
if not api_key:
    logger.error("ANTHROPIC_API_KEY is not set.")
    exit(1)

client = anthropic.Anthropic(api_key=api_key)
MODEL = "claude-sonnet-4-20250514"


# ── helpers ──────────────────────────────────────────────────────────────────

def load_error_log() -> str:
    """Read the Terraform error written by the workflow."""
    run_id = os.environ.get("GITHUB_RUN_ID", "*")
    pattern = f"/tmp/tf_error_{run_id}.txt"
    matches = glob.glob(pattern)
    if matches:
        with open(matches[0]) as f:
            content = f.read().strip()
        if content:
            logger.info(f"Loaded error log from {matches[0]}")
            return content

    # Fallback: collect all /tmp/tf_error_*.txt files
    for path in glob.glob("/tmp/tf_error_*.txt"):
        with open(path) as f:
            content = f.read().strip()
        if content:
            logger.info(f"Loaded fallback error log from {path}")
            return content

    logger.error("No Terraform error log found in /tmp/tf_error_*.txt")
    return ""


def collect_tf_files() -> dict[str, str]:
    """Return {relative_path: content} for every .tf file in the workspace."""
    tf_files = {}
    for p in Path(".").rglob("*.tf"):
        # Skip .terraform internals
        if ".terraform" in p.parts:
            continue
        try:
            tf_files[str(p)] = p.read_text()
        except Exception as e:
            logger.warning(f"Could not read {p}: {e}")
    return tf_files


def identify_broken_files(error_log: str, tf_files: dict) -> list[str]:
    """Ask Claude which .tf files need to be changed to fix the error."""
    file_list = "\n".join(tf_files.keys())
    prompt = f"""You are a Terraform expert. A `terraform plan` or `terraform validate` run failed.

Error output:
{error_log}

Available Terraform files in the repo:
{file_list}

Return ONLY an XML block listing the files that need to be edited to fix this error.
<files>
["path/to/file.tf"]
</files>
"""
    message = client.messages.create(
        model=MODEL,
        max_tokens=300,
        messages=[{"role": "user", "content": prompt}]
    )
    raw = message.content[0].text.strip()
    logger.info(f"AI file identification response:\n{raw}")

    match = re.search(r"<files>\s*(.*?)\s*</files>", raw, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass

    # Fallback: return any .tf filename mentioned in the error
    mentioned = re.findall(r'[\w./\-]+\.tf', error_log)
    return list(set(mentioned))


def generate_fix(file_path: str, source: str, error_log: str) -> str | None:
    """Ask Claude to fix the Terraform file."""
    prompt = f"""You are a Senior DevOps / Terraform engineer fixing a CI/CD pipeline failure.

CRITICAL CONSTRAINTS:
1. Make the SMALLEST possible change to fix the error.
2. Do NOT rename resources, change provider config, or restructure the file.
3. Do NOT add resources that weren't there. Only fix the declaration error.
4. Preserve all comments.

Error output:
{error_log}

File to fix ({file_path}):
{source}

Return ONLY the corrected file content wrapped in <code> tags. No markdown, no explanation.
<code>
... fixed content ...
</code>
"""
    message = client.messages.create(
        model=MODEL,
        max_tokens=4000,
        messages=[{"role": "user", "content": prompt}]
    )
    raw = message.content[0].text
    match = re.search(r"<code>\s*(.*?)\s*</code>", raw, re.DOTALL)
    if match:
        return match.group(1).strip()

    # Fallback: strip markdown fences
    clean = re.sub(r"^```[a-zA-Z]*\n", "", raw)
    return clean.replace("```", "").strip()


# ── main ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    workspace = Path(os.getcwd())
    git_manager = GitManager(workspace)

    error_log = load_error_log()
    if not error_log:
        logger.error("No error log to process. Exiting.")
        exit(1)

    logger.info("Collecting Terraform source files...")
    tf_files = collect_tf_files()
    if not tf_files:
        logger.error("No .tf files found. Exiting.")
        exit(1)

    logger.info("Asking AI to identify broken files...")
    broken = identify_broken_files(error_log, tf_files)
    logger.info(f"Files to fix: {broken}")

    if not broken:
        logger.error("AI could not identify any files to fix.")
        exit(1)

    changed_files = []
    for file_path in broken:
        if file_path not in tf_files:
            # Try to match by basename
            matched = next((k for k in tf_files if Path(k).name == Path(file_path).name), None)
            if not matched:
                logger.warning(f"Cannot find '{file_path}' in workspace. Skipping.")
                continue
            file_path = matched

        logger.info(f"Generating fix for {file_path}...")
        fixed = generate_fix(file_path, tf_files[file_path], error_log)
        if not fixed:
            logger.warning(f"No fix generated for {file_path}. Skipping.")
            continue

        Path(file_path).write_text(fixed)
        logger.info(f"Fix applied to {file_path}")
        changed_files.append(file_path)

    if not changed_files:
        logger.error("No files were fixed. Exiting without creating PR.")
        exit(1)

    if not git_manager.has_uncommitted_changes(changed_files):
        logger.info("Files on disk match HEAD — no actual changes. Exiting.")
        exit(0)

    source_branch = (
        os.environ.get("GITHUB_HEAD_REF")
        or os.environ.get("GITHUB_REF_NAME")
        or "main"
    )

    branch_name, created_now = git_manager.create_branch(prefix="tf-ai-fix")
    git_manager.commit_changes(
        files=changed_files,
        message="fix: AI self-healer auto-fix for Terraform plan failure"
    )
    git_manager.push_branch(branch_name)

    if created_now:
        pr_url = git_manager.create_pr(
            branch_name=branch_name,
            files_changed=changed_files,
            base_branch=source_branch
        )
        if pr_url:
            print(f"🎉 PR Created: {pr_url}")
        else:
            logger.warning("PR creation failed — branch is pushed, create PR manually.")
    else:
        logger.info(f"Pushed fix to existing branch '{branch_name}'.")
