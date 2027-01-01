---
name: test-feature
description: Write and run pytest tests for one Spendly feature, named by its spec.
argument-hint: <spec name>
disable-model-invocation: true
---

# Test a feature

Spec requested: `$ARGUMENTS`

## 1. Find the spec

Match the argument against the files in `.claude/specs/`. It may be a full file name (`03-login-and-logout.md`), the name without `.md`, just the slug (`login-and-logout`) or just the number (`3` or `03`).

If the argument is empty, matches nothing or matches more than one file, show the usage `/test-feature <spec name>` with the list of specs, and stop.

## 2. Check the feature is implemented

Compare the spec's routes and files with the code. If the feature is not there yet (for example, its route is still a "coming in Step N" placeholder), say so and stop.

## 3. Write the tests

Start the `spec-test-writer` agent and wait for it to finish. Give it the spec path and nothing about how the feature is implemented, so the tests come from the spec. If tests for this spec already exist, tell it to extend them and not to duplicate them.

## 4. Run the tests

After the writer has finished, start the `test-runner` agent on the test file for this spec, and wait for it. Then have it run all tests as well, to catch anything the new tests or fixtures broke in other features.

## 5. Report

- The spec tested and the test files written or changed
- Pass, fail and error counts, for this feature and for the whole suite
- Each failure: what the spec says, what the app does, and whether the test or the code looks wrong
- Spec items left untested, and ambiguities in the spec

Do not change application code to make tests pass. Offer the fixes and wait for the user to ask.
