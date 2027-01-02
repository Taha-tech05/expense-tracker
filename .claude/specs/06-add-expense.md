# Spec: Add Expense

## 1. Overview

Replace the `/expenses/add` placeholder with a form that lets a logged-in user record an expense. Today the only expenses in the database are the demo seed data, so a newly registered user has an empty profile and no way to change it.

The new expense appears in the totals, category breakdown and recent activity on `/profile`.

The placeholder in `app.py` calls this "Step 7". It is built as Step 6; Steps 8 (edit) and 9 (delete) keep their labels.

---

## 2. Depends on

- Step 1 (database setup): implemented. Uses the `expenses` table, `get_db()` and `CATEGORIES`.
- Step 3 (login and logout): implemented. Uses `session["user_id"]`.
- Step 4 (profile page): implemented. The new expense is shown there.
- Step 5 (date filter): implemented. Reuses `parse_date()` in `app.py`.

---

## 3. Routes

| Method | Path | Access | Behaviour |
| --- | --- | --- | --- |
| GET | `/expenses/add` | Logged in | Render the form, with the date set to today |
| POST | `/expenses/add` | Logged in | Validate, save the expense, redirect (302) to `url_for('profile')` |

| Case | Result |
| --- | --- |
| No session (GET or POST) | 302 to login; nothing is saved |
| Session user no longer exists (GET or POST) | Session cleared, 302 to login; nothing is saved |
| Invalid POST | 200, the form with an error message and the submitted values (section 12) |
| Database error (`sqlite3.Error`) while saving | 500, the form with an error message and the submitted values |
| Database error while looking up the user | 500, the same form and message |

The expense always belongs to `session["user_id"]`. A `user_id` sent in the form or query string is ignored.

---

## 4. Database changes

No schema changes.

New function in `database/db.py`:

- `create_expense(user_id, amount, category, expense_date, description=None)`
    - Inserts one row into `expenses` with a parameterized query and commits
    - Returns the new row's `id`
    - `expense_date` is a `YYYY-MM-DD` string (not named `date`, which would shadow the `date` import)
    - Closes its connection in all cases, following `create_user()`

---

## 5. Templates

### New: `templates/add_expense.html`

- Extends `base.html`; title "Add expense — Spendly"
- Reuses the form layout of `register.html`: `.auth-section`, `.auth-container`, `.auth-header`, `.auth-title`, `.auth-card`
- Heading "Add expense"
- The error, when present, in `.auth-error` with `role="alert"`
- A form with `method="post"` and `action="{{ url_for('add_expense') }}"`. Each field has a visible `<label>`, a matching `id`, and sits in a `.form-group` with class `.form-input`:

| Name | Control | Attributes |
| --- | --- | --- |
| `amount` | `<input type="number">`, label "Amount (₹)" | `step="0.01"`, `min="0.01"`, `max="10000000"`, `required`, `autofocus` |
| `category` | `<select>` | `required`; first option empty ("Choose a category"), then one per entry in `CATEGORIES` |
| `date` | `<input type="date">` | `required` |
| `description` | `<input type="text">`, label "Description (optional)" | `maxlength="200"` |

- A "Save expense" button with `.btn-submit`
- Below the card, a "Cancel" link to `url_for('profile')`, styled with `.auth-switch`
- After an error, all four fields keep the submitted values, including the selected category

### Modified: `templates/profile.html`

- Add an "Add expense" link to `url_for('add_expense')` with `.btn-primary`, inside `.profile-header`, aligned to the right
- It is shown to users with and without expenses, and not in the load error state

The navbar is unchanged: a third link would not fit at 360px.

### Styles

In `static/css/style.css`:

- `.form-input` already covers text, number and date inputs. Make sure the `<select>` looks the same and is the same height.
- Let `.profile-header` wrap, so the button drops below the name on narrow screens
- No new focus styles: `.profile-section a:focus-visible` covers the new link, and `.form-input:focus` covers the fields

---

## 6. Changes to `app.py`

- Import `create_expense` and `CATEGORIES` from `database.db`, and `math` or `re` as needed for amount validation
- Replace the `add_expense` placeholder with a route accepting `GET` and `POST`, and move it out of the placeholder block
- In order:
    1. Redirect to login if there is no `session["user_id"]`
    2. Look up the user with `get_user_by_id`; if `None`, clear the session and redirect to login
    3. On GET, render the form with `date` set to `date.today().isoformat()`
    4. On POST, read `amount`, `category`, `date` and `description` from `request.form`, treating a missing field as empty, and strip each
    5. Validate, as in section 12
    6. Call `create_expense`, passing an empty description as `None`
    7. Redirect to the profile page
- Keep the function name `add_expense`, so `url_for('add_expense')` works
- Leave `edit_expense` and `delete_expense` unchanged

No SQL goes in `app.py`.

---

## 7. Files to change

- `app.py`
- `database/db.py`
- `templates/profile.html`
- `static/css/style.css`
- `tests/test_05_date_filter_for_profile_page.py`: remove only `"/expenses/add"` from `test_later_step_routes_are_still_placeholders`, which would otherwise fail

---

## 8. Files to create

- `templates/add_expense.html`

Tests for this step are written after implementation by the `spec-test-writer` subagent.

---

## 9. Dependencies

No new pip packages.

---

## 10. Rules for implementation

- No ORM
- Parameterized queries only
- Data access stays in `database/db.py`
- Validate on the server, even where the browser also validates
- Keep Jinja autoescaping on; never mark submitted values as `safe`
- Templates extend `base.html` and use `url_for` for internal links
- Colors, fonts and radii come from the CSS variables in `style.css`
- Amounts are shown in rupees (₹)
- The form works without JavaScript; `main.js` is unchanged
- Later steps stay as placeholders

---

## 11. Expected behavior

- A valid submission adds exactly one row to `expenses`, owned by the signed-in user
- The profile total, count, category breakdown and recent activity include it
- A missing description shows as `—` on the profile
- `amount` is stored as a number, `date` as `YYYY-MM-DD`, and an empty description as `NULL`
- Reloading the profile page after saving does not add the expense again

---

## 12. Error handling expectations

Checked in this order; the first failure is shown. Values are stripped first.

| Case | Message |
| --- | --- |
| `amount`, `category` or `date` empty | Amount, category and date are required. |
| `amount` is not a plain decimal with at most 2 decimal places, or is not greater than 0 and at most 10,000,000 | Enter an amount between ₹0.01 and ₹10,000,000 with up to 2 decimal places. |
| `category` not in `CATEGORIES` (case sensitive) | Choose a valid category. |
| `date` is not a real `YYYY-MM-DD` date (use `parse_date`) | Enter a valid date. |
| `description` longer than 200 characters | Description must be 200 characters or fewer. |
| Database error | Could not save the expense. Please try again. |

A "plain decimal" is digits with an optional point and one or two digits, such as `250`, `250.5` or `250.50`. Do not rely on `float()` alone: it accepts `nan`, `inf`, `1e3` and `1_000`.

No rejected submission adds a row. Database errors are logged with `app.logger.exception`.

---

## 13. Assumptions

- Success redirects to `/profile` with no flash message
- Future dates are allowed, as in Step 5
- The amount limit (₹10,000,000) and description limit (200 characters) are new choices; the schema has neither
- Categories are the fixed list in `CATEGORIES`; users cannot add their own
- No CSRF protection, consistent with Steps 2 and 3
- If the profile has a date filter that excludes the new expense's date, the user returns to the unfiltered view anyway, so the expense is included in the totals
- Recent activity shows the newest 10 by date, so a back-dated expense may count in the totals without being listed
- The "Add expense" link in the empty state replaces the "No link to `/expenses/add`" rule in `04-profile-page-design.md` section 5

---

## 14. Definition of done

- [ ] Signed out, GET and POST `/expenses/add` redirect to login and save nothing
- [ ] Signed in, the form shows all seven categories and today's date
- [ ] The profile page has an "Add expense" link, including for a user with no expenses
- [ ] Saving `250.50`, Food, today, "Lunch" redirects to `/profile`; the total rises by `₹250.50` and the count by 1
- [ ] Saving without a description stores `NULL` and shows `—`
- [ ] Empty required fields are rejected (test with a direct POST)
- [ ] `0`, `-5`, `abc`, `nan`, `inf`, `1e3`, `10.005` and `10000000.01` are rejected as amounts; `0.01` and `10000000` are accepted
- [ ] A category outside the list is rejected
- [ ] `2026-02-30` and `20261201` are rejected as dates
- [ ] A 201-character description is rejected; 200 is accepted
- [ ] After an error, all submitted values are still in the form
- [ ] A forged `user_id` field does not change the owner
- [ ] A second user does not see the new expense
- [ ] A database error shows the error message with status 500
- [ ] A description containing `<script>` is shown as text
- [ ] No horizontal scroll at 360px on the form and the profile page
- [ ] Edit and delete placeholders return the same strings as before
- [ ] `pytest` passes
