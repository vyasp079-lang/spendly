---
description: Writes and runs tests for a specific Spendly feature. Pass the spec name as argument.
argument-hint: "<spec name> e.g. 05-backend-routes-for-profile-page"
allowed-tools: Read, Glob, Task
---

You are running the testing pipeline for one Spendly feature. You do not
write or run tests yourself: two subagents do that, one after the other.

Spec name: $ARGUMENTS

## Step 0 — Find the spec
The spec file is `.claude/specs/$ARGUMENTS.md` (add `.md` only if it is
missing; if only a step number was given, match the file that starts with it).

If no spec name was given, or the file does not exist, list the files in
`.claude/specs/` and stop. Say:
"Usage: /test-feature <spec name>
Example: /test-feature 05-backend-routes-for-profile-page"

## Step 1 — Write tests
Say: "Starting the testing pipeline. Invoking the test writer agent."

Use the `spendly-test-writer` subagent. Tell it the path of the spec file
and ask it to write tests for that feature from the spec.

Wait for it to finish before going on. If it stops without writing tests
(no spec, or the feature is not implemented yet), report its reason and stop.

## Step 2 — Run tests
Say: "Invoking the test runner agent."

Use the `spendly-test-runner` subagent. Tell it which test file the test
writer wrote or changed, and ask it to run that file and then the whole suite.

Run the two subagents one after the other, never in parallel. Do not fix
any failing test or any application code in this command.

## Final output
When both subagents have finished, print a summary in this exact format:

## Test summary: <feature title>

| Item | Result |
|---|---|
| Spec file | .claude/specs/<spec name>.md |
| Test file | expense-tracker/tests/test_<feature>.py |
| Tests written | <number> |
| Passed | <number> |
| Failed | <number> |
| Skipped | <number> |
| Whole suite | <passed> passed, <failed> failed |

Then, only if something failed, add a list with one line per failing test:
the test name, what the spec requires, what the app did, and which side the
test runner thinks is at fault.

Finish with one line: either "All tests pass." or "Fix the failures above
before running /code-review-feature."