---
name: code-review-feature
description: Run a code quality review and a security review of one Spendly feature in parallel.
argument-hint: <spec name>
disable-model-invocation: true
---

# Review a feature

Spec requested: `$ARGUMENTS`

## 1. Find the spec

Match the argument against the files in `.claude/specs/`. It may be a full file name (`03-login-and-logout.md`), the name without `.md`, just the slug (`login-and-logout`) or just the number (`3` or `03`).

If the argument is empty, matches nothing or matches more than one file, show the usage `/code-review-feature <spec name>` with the list of specs, and stop. If the feature is not implemented yet, say so and stop.

## 2. Run both reviews in parallel

Make both Agent calls in the same message, so they run at the same time:

- `quality-reviewer`
- `security-reviewer`

Give each the spec path. Wait for both to finish before reporting.

## 3. Report

Combine the two results into one report:

- The spec and files reviewed
- Findings ordered by severity, each marked quality or security, with `file:line`, the problem and the suggested fix. Merge findings that both agents reported.
- For security findings, keep the confirmed, suspected and accepted-by-spec labels
- What was checked and held up, briefly

If one agent failed, say which, and do not present that review as done. Change no code. Offer to fix the findings and wait for the user to ask.
