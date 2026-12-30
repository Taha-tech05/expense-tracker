# Spec: Login and Logout

## 1. Overview

Make the existing sign-in form work and replace the `/logout` placeholder. `login.html` already POSTs to `/login`, but the route accepts only GET, so submitting it returns 405.

This step introduces sessions, which every later per-user feature depends on.

---

## 2. Depends on

- Step 1 (database setup): implemented. Uses `get_db()` and the `users` table.
- Step 2 (registration): implemented. Accounts are created with a hashed password and a lowercased, trimmed email.

---

## 3. Routes

| Method | Path | Access | Behaviour |
| --- | --- | --- | --- |
| GET | `/login` | Public | Render the form |
| POST | `/login` | Public | Check the credentials, start a session, redirect (302) to `url_for('profile')` |
| GET | `/logout` | Public | Clear the session, redirect (302) to `url_for('landing')` |

- A failed POST re-renders `login.html` with status 200 and an `error`. No session is started.
- A logged-in visitor to `/login` or `/register` (GET or POST) is redirected to `url_for('profile')`.
- `/logout` without a session still redirects, without an error.
- `/profile` stays the Step 4 placeholder.

---

## 4. Database changes

No schema changes.

New function in `database/db.py`:

- `get_user_by_email(email)`
    - Returns a row with `id` and `password_hash`, or `None`
    - Uses a parameterized query
    - Closes its connection in all cases

---

## 5. Templates

No new templates.

Modify `templates/login.html`:

- Change `action="/login"` to `action="{{ url_for('login') }}"`
- After an error, refill `email`. Never refill `password`.
- The field names stay `email` and `password`. The existing `.auth-error` block is reused.

Modify `templates/base.html`:

- When `session.get('user_id')` is set, the navbar shows only "Sign out", linking to `url_for('logout')`, with the `nav-cta` class so it stays visible on small screens
- Otherwise the navbar is unchanged

No CSS changes.

---

## 6. Changes to `app.py`

- Set `app.secret_key` from the `SECRET_KEY` environment variable, falling back to a random value from `secrets.token_hex`
- Import `session` from `flask`, `check_password_hash` from `werkzeug.security`, and `get_user_by_email`
- Let `/login` accept `GET` and `POST`
- In the POST branch:
    1. Strip and lowercase `email`. Do not strip `password`.
    2. Validate and check the password, as in section 12
    3. Call `session.clear()`, then set `session["user_id"]`
    4. Redirect to the profile page
- Implement `/logout` and move it out of the placeholder block

No SQL goes in `app.py`.

---

## 7. Files to change

- `app.py`
- `database/db.py`
- `templates/login.html`
- `templates/base.html`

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
- Check passwords with `werkzeug.security`; never store or log plain text
- Login applies no minimum password length (the demo password `demo123` has 7 characters)
- Store only the user id in the session
- Templates extend `base.html` and use `url_for` for internal links
- Colors, fonts and radii come from the CSS variables in `style.css`
- Later steps stay as placeholders

---

## 11. Expected behavior

- `demo@spendly.com` / `demo123` signs in and lands on `/profile`
- The email is matched regardless of letter case and surrounding spaces
- The session survives page loads until sign-out
- With `SECRET_KEY` unset, restarting the server signs everyone out

---

## 12. Error handling expectations

| Case | Message |
| --- | --- |
| Email (after stripping) or password empty | All fields are required. |
| Unknown email | Invalid email or password. |
| Wrong password | Invalid email or password. |

The last two are identical so the login form does not reveal which emails are registered. Database errors are not caught.

---

## 13. Assumptions

- Logout stays a GET link, matching the existing route. It has no CSRF protection, and neither does the login form.
- No "remember me", login rate limiting, flash messages or password reset.
- There is no `login_required` helper yet; the first protected page adds its own check.

---

## 14. Definition of done

- [ ] The demo account signs in and is redirected to `/profile`
- [ ] A newly registered account can sign in
- [ ] `  DEMO@spendly.com ` with the right password signs in
- [ ] A wrong password and an unknown email show the same message and start no session
- [ ] Empty fields are rejected (test with a direct POST)
- [ ] After an error, email is refilled and password is empty
- [ ] While signed in, the navbar shows only "Sign out", and `/login` and `/register` redirect to `/profile`
- [ ] `/logout` ends the session and returns to `/`
- [ ] The other placeholder routes return the same strings as before
