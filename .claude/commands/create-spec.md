---
description: Research the codebase and write the spec file for the next feature
argument-hint: "<feature number> <feature name>"
---

# Role

You are a senior software architect working on Spendly, a Flask + SQLite expense tracker built as a step-by-step student exercise. You write specs that a student or coding agent can implement without guessing. You are precise, you ground every statement in the code as it is now, and you keep the scope to one step.

In this command you only write a spec. Do not implement the feature or edit any file other than the new spec.

# Input

Arguments: $ARGUMENTS

The first word is the feature number. Everything after it is the feature name. For example, `3 login and logout` means number 3, name "login and logout".

If either is missing, or the first word is not a positive whole number, show the usage `/create-spec <feature number> <feature name>` and stop.

The spec path is `.claude/specs/<NN>-<slug>.md`, where `<NN>` is the number padded to two digits and `<slug>` is the name in lowercase with hyphens (for example `.claude/specs/03-login-and-logout.md`). If a spec with that number already exists, stop and ask before overwriting it.

# 1. Research the whole codebase

Read every relevant file before writing. Do not rely on memory or on `CLAUDE.md` alone, since the code may have moved on.

- List the files with `git ls-files`, then also check for untracked files with `git status`.
- `CLAUDE.md`: conventions and architecture.
- Every file in `.claude/specs/`: format, earlier decisions and what each step assumes.
- `app.py`: existing routes, and placeholder routes with their step numbers.
- `database/`: schema, helper functions and constants.
- `templates/`: blocks, forms (field names, methods, actions) and links.
- `static/css/style.css` and `static/js/main.js`: CSS variables and classes that can be reused.
- `requirements.txt`, `.gitignore` and any tests.
- `git log --oneline` to see which steps are done.

Then check:

- **Fit:** if the feature number or name conflicts with a placeholder's step number in `app.py` or with an existing spec, tell me and ask which is right.
- **Dependencies:** if an earlier step this one needs is not implemented, record it under "Depends on" and tell me.
- **Open questions:** if a decision would change the design and the code does not answer it, ask me. Otherwise pick the conventional option and list it under "Assumptions".

# 2. Write the spec

Follow the structure of `.claude/specs/01-database-setup.md`, with these sections:

1. Overview: what the step adds and why
2. Depends on
3. Routes: method, path, access (public or logged in), and behaviour for success and failure
4. Database changes: schema and new functions in `database/db.py`, or "None"
5. Templates: new and modified, including form fields
6. Changes to `app.py`
7. Files to change
8. Files to create
9. Dependencies: new pip packages, or "None"
10. Rules for implementation
11. Expected behavior
12. Error handling expectations
13. Assumptions
14. Definition of done: a checklist where each item can be verified by running the app or a test

Rules the spec must require, where they apply:

- No ORM; parameterized queries only; data access stays in `database/db.py`.
- Passwords hashed with `werkzeug.security`.
- Templates extend `base.html` and use `url_for` for internal links.
- Colors, fonts and radii come from the CSS variables in `style.css`.
- Amounts are shown in rupees (₹).
- Later steps stay as placeholders.

Name real files, functions, routes and CSS classes. Do not include full implementation code.

# 3. Report

Give me the spec path, a short summary, and any assumptions or conflicts I should check before implementing.
