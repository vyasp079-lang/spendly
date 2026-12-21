---
description: Runs parallel security and quality code review for a specific Spendly feature. Pass the spec name as argument e.g. /code-review-feature 03-login-and-logout
argument-hint: "<spec name> e.g. 05-backend-routes-for-profile-page"
allowed-tools: Read, Glob, Task, Bash(git diff:*), Bash(git status:*)
---

Run the code review pipeline for the feature named in $ARGUMENTS.

If no argument is given, stop and say:
"Please provide a spec name. Usage: /code-review-feature <spec-name>
e.g. /code-review-feature 03-login-and-logout"

If `.claude/specs/$ARGUMENTS.md` does not exist, list the files in
`.claude/specs/` and stop.

## Pre-flight check

Before invoking any subagent, collect the changes:

- `git diff` for unstaged changes
- `git diff --staged` for staged changes
- `git status --short` for new files that git does not track yet

If there are no changes at all, stop and say:
"No changes detected. Implement the feature before running code review."

## Step 1 — Parallel review

Say: "Launching both reviewers in parallel now."

Invoke both subagents at the same time, in one message, with the same context:

**spendly-security-reviewer** gets:
- the combined diff and the list of new untracked files
- the spec file: `.claude/specs/$ARGUMENTS.md`
- the instruction: review only the changed code for security problems; do
  not comment on quality or style

**spendly-quality-reviewer** gets:
- the combined diff and the list of new untracked files
- the spec file: `.claude/specs/$ARGUMENTS.md`
- the instruction: review only the changed code for quality, Flask good
  practice and maintainability; do not comment on security

Do not wait for one to finish before starting the other.

## Step 2 — Unified report

When both have finished, combine their findings into one report. If both
flagged the same line, merge them into one finding that gives both views.

Use this structure:

## Code Review Report — $ARGUMENTS

### Security findings
<from spendly-security-reviewer>

### Quality findings
<from spendly-quality-reviewer>

### Combined action plan
An ordered checklist of what to fix, most important first:
1. security findings marked CHANGES REQUESTED
2. quality findings marked CHANGES REQUESTED
3. remaining security suggestions
4. remaining quality suggestions

### Overall verdict
One of:
- APPROVED — ready to commit
- APPROVED WITH SUGGESTIONS — can commit; address the suggestions later
- CHANGES REQUESTED — fix before committing; see the action plan

## Step 3 — Ask for approval

After the report, ask:
"Do you want me to implement the action plan now?"

Wait for a clear yes before changing anything.

## Rules

- Do not edit any file before the user approves.
- Do not run the reviewers one after the other; they run in parallel.
- Do not skip the pre-flight check.
- If either subagent fails or returns nothing, say so. Do not present a
  partial review as complete.
