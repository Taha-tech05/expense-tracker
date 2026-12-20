# Spec: Registration

## 1. Overview

Make the existing registration form work. Today `GET /register` renders `register.html`, but the form POSTs to a route that only accepts GET, so submitting it returns 405.

This step lets a visitor create an account. Login, and every later per-user feature, depends on it.

---

## 2. Depends on

- Step 1 (database setup): implemented. Uses `get_db()` and the `users` table.

---

## 3. Routes

| Method | Path | Access | Behaviour |
| --- | --- | --- | --- |
| GET | `/register` | Public | Render the empty form (unchanged) |
| POST | `/register` | Public | Validate, create the user, then redirect (302) to `url_for('login')` |

On failure, POST re-renders `register.html` with status 200 and an `error` message. No user is created.

`/login` stays GET only. No session is started.

---

## 4. Database changes

No schema changes.

New function in `database/db.py`:

- `create_user(name, email, password)`
    - Hashes the password with `generate_password_hash`
    - Inserts one row into `users` with a parameterized query and commits
    - Returns the new user's `id`
    - Lets `sqlite3.IntegrityError` propagate when the email already exists
    - Closes its connection in all cases, following `init_db()` and `seed_db()`

---

## 5. Templates

No new templates.

Modify `templates/register.html`:

- Change `action="/register"` to `action="{{ url_for('register') }}"`
- After an error, refill `name` and `email` with the submitted values. Never refill `password`.
- Add `minlength="8"` to the password input

The field names stay `name`, `email` and `password`. The existing `error` block and `.auth-error` style are reused. `templates/login.html` is unchanged.

---

## 6. Changes to `app.py`

- Import `request`, `redirect` and `url_for` from `flask`
- Import `sqlite3` and `create_user`
- Let `/register` accept `GET` and `POST`
- In the POST branch:
    1. Read `name`, `email` and `password`, treating a missing field as empty
    2. Strip `name` and `email`, and lowercase `email`. Do not strip `password`.
    3. Validate, as in section 12
    4. Call `create_user`, catching `sqlite3.IntegrityError`
    5. Redirect to the login page
- Leave the placeholder routes unchanged

No SQL goes in `app.py`.

---

## 7. Files to change

- `app.py`
- `database/db.py`
- `templates/register.html`

---

## 8. Files to create

None.

---

## 9. Dependencies

No new pip packages.

---

## 10. Rules for implementation

- No ORM
- Parameterized queries only
- Data access stays in `database/db.py`
- Hash passwords with `werkzeug.security`; never store or log plain text
- Validate on the server, even where the browser also validates
- Templates extend `base.html` and use `url_for` for internal links
- Colors, fonts and radii come from the CSS variables in `style.css`
- Later steps stay as placeholders

---

## 11. Expected behavior

- A valid submission adds one row to `users` and lands on the login page
- The stored `password_hash` is not the password, and `check_password_hash` accepts the password against it
- The email is stored trimmed and lowercased

---

## 12. Error handling expectations

Checked in this order; the first failure is shown.

| Case | Message |
| --- | --- |
| Any field empty (name and email after stripping) | All fields are required. |
| Email without text on both sides of an `@` | Enter a valid email address. |
| Password shorter than 8 characters | Password must be at least 8 characters. |
| Email already registered, in any letter case | An account with that email already exists. |

Duplicates are detected through the `UNIQUE` constraint, not by querying first. Other database errors are not caught.

---

## 13. Assumptions

- Success redirects to `/login` with no success message. Flash messages need a `SECRET_KEY`, which is left to the login step.
- The user is not logged in automatically.
- The 8-character minimum comes from the form's "Min. 8 characters" placeholder.
- No password confirmation field and no CSRF protection in this step.

---

## 14. Definition of done

- [ ] `GET /register` shows the form
- [ ] A valid submission redirects to `/login`
- [ ] The new row has a hashed password and a lowercased email
- [ ] `demo@spendly.com` and `DEMO@spendly.com` are both rejected as duplicates
- [ ] An empty or whitespace-only name is rejected
- [ ] An invalid email is rejected (test with a direct POST, since the browser blocks it)
- [ ] A 7-character password is rejected; 8 characters is accepted
- [ ] After an error, name and email are refilled and password is empty
- [ ] No rejected submission adds a row
- [ ] Placeholder routes return the same strings as before
