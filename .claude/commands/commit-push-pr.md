---
description: Commit all changes on the current branch, push it, and open a pull request
argument-hint: "[base branch] [optional commit message or PR notes]"
---

Commit all changes, push the branch and open a pull request.

Arguments (may be empty): $ARGUMENTS

If the first word names a branch that exists on `origin` (check with `git ls-remote --heads origin <word>`), it is the base branch for the pull request; the rest is notes. If the user names a base branch that does not exist, stop and ask. With no base branch given, use `main`.

1. Run `git status`, `git diff HEAD` and `git branch --show-current`.
2. If the current branch is `main`, `develop` or the base branch, create a descriptively named feature branch first.
3. Stage all changes, including new files. Do not commit secrets such as `.env` or the SQLite database; tell me if you find any.
4. Commit with a concise message that describes the change. Skip this step if there is nothing to commit.
5. Push with `git push -u origin <branch>`. Never force push.
6. If the branch already has an open pull request into the base branch, report its link. Otherwise run `gh pr create --base <base branch>` with a title and a short summary of all commits on the branch.
7. Give me the pull request link.

If `gh` is missing or not logged in, stop after pushing and give me the GitHub link for creating the pull request by hand.
