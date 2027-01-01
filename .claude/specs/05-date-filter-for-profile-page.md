# Spec: Date Filter for Profile Page

## 1. Overview

Let a logged-in user limit `/profile` to a date range, to answer "how much did I spend in this period, and where did it go?". Today every figure on the page covers all time.

The user picks a From date, a To date, or both. The filter applies to the whole spending view: total, expense count, top category, category breakdown and recent activity. The range lives in the URL, so it survives a reload and can be bookmarked.

This replaces the "No filtering" rule in `04-profile-page-design.md` section 7.

---

## 2. Depends on

- Step 1 (database setup): implemented. `expenses.date` is `TEXT` in `YYYY-MM-DD` form, so string comparison orders dates correctly.
- Step 3 (login and logout): implemented. Uses `session["user_id"]`.
- Step 4 (profile page): implemented. This step extends its route, queries and template.

---

## 3. Routes

No new routes.

| Method | Path | Access | Behaviour |
| --- | --- | --- | --- |
| GET | `/profile` | Logged in | Show the profile, limited by the optional `from` and `to` query parameters |

| Case | Result |
| --- | --- |
| No session | 302 to login, with or without `from`/`to` |
| Session user no longer exists | Session cleared, 302 to login |
| Neither parameter, or both empty | 200, all-time view (as today) |
| Only `from` | 200, expenses on or after that date |
| Only `to` | 200, expenses on or before that date |
| Both | 200, expenses from `from` to `to`, both days included |
| Invalid date, or `from` after `to` | 200, all-time view with an error message (section 12) |
| Database error (`sqlite3.Error`) | Status 500, the existing error state; "Try again" keeps the range |

---

## 4. Database changes

No schema changes.

In `database/db.py`, add optional `date_from=None` and `date_to=None` arguments (`YYYY-MM-DD` strings) to:

- `get_expense_summary(user_id, date_from=None, date_to=None)`
- `get_category_totals(user_id, date_from=None, date_to=None)`
- `get_recent_expenses(user_id, limit=10, date_from=None, date_to=None)`

For all three:

- `None` means that side of the range is open
- Both bounds are inclusive
- The `user_id` filter stays on every query
- The SQL stays one fixed string with `?` placeholders, for example `AND (? IS NULL OR date >= ?)`. Do not build SQL by concatenation or formatting.
- Return values and ordering are unchanged
- Calls without the new arguments behave as before

`get_recent_expenses` applies the date range before the limit, so it returns the newest 10 inside the range.

---

## 5. Templates

No new templates.

Modify `templates/profile.html`:

- Add a filter form between `.profile-header` and `.profile-total`, shown whenever the page is not in the load error state
    - `method="get"`, `action="{{ url_for('profile') }}"`, class `profile-filter`
    - Two `<input type="date">` fields named `from` and `to`, with ids and visible `<label>`s "From" and "To", using the `.form-input` class
    - Both are refilled with the submitted values when they are valid dates
    - An "Apply" button with `.btn-primary`
    - A "Clear" link to `url_for('profile')` with `.btn-ghost`, shown only when `from` or `to` was submitted non-empty
    - Neither field is `required`
- Show the filter error above the form, reusing `.auth-error`, with `role="alert"`
- When a filter is applied, show the range next to "Total spent", with dates as `DD Mon YYYY`:

| Applied | Text |
| --- | --- |
| Both | 01 Dec 2026 to 15 Dec 2026 |
| `from` only | From 01 Dec 2026 |
| `to` only | Up to 15 Dec 2026 |

- Empty state: when a filter is applied and the count is 0, show "No expenses in this date range." in place of "No expenses yet." Without a filter, the text is unchanged.
- The "Try again" link in the error state points to `retry_url`

---

## 6. Changes to `app.py`

In `profile()`, after the session check:

1. Read `from` and `to` from `request.args`, treating a missing value as empty, and strip them
2. Parse each non-empty value. Accept only the exact form `YYYY-MM-DD` of a real date: `date.fromisoformat` alone also accepts forms such as `20261201`, so require that `parsed.isoformat()` equals the input.
3. If a value is invalid, or `from` is after `to`, set the error message and apply **no** filter
4. Pass the bounds, as `YYYY-MM-DD` strings or `None`, to all three query functions
5. Pass to the template: the field values, the error, the range text, whether a filter is applied, and `retry_url` (built with `url_for`; `from` is a Python keyword, so pass it as `**{"from": ...}`)

Keep the existing `user` lookup, category percentages and day grouping. Percentages are of the filtered total.

No SQL goes in `app.py`.

---

## 7. Files to change

- `app.py`
- `database/db.py`
- `templates/profile.html`
- `static/css/style.css`: add `.profile-filter` styles to the profile page section. Fields and buttons sit in one row, aligned at the bottom, and stack without horizontal scroll at 360px.

---

## 8. Files to create

None. Tests are written after implementation by the `spec-test-writer` subagent.

---

## 9. Dependencies

No new pip packages.

---

## 10. Rules for implementation

- No ORM
- Parameterized queries only
- Data access stays in `database/db.py`
- Validate on the server, even where the date input also validates
- Keep Jinja autoescaping on; never mark a query parameter as `safe`
- Templates extend `base.html` and use `url_for` for internal links
- Colors, fonts and radii come from the CSS variables in `style.css`
- Amounts are shown in rupees (₹), through the `rupees` filter
- The filter works without JavaScript. `profile.js` and `main.js` are unchanged.
- Later steps stay as placeholders

---

## 11. Expected behavior

- Opening `/profile` with no parameters shows the same figures as before this step
- Applying a range updates every spending figure consistently: the category totals add up to the total
- The account header (name, email, member since) is not affected
- An expense dated exactly `from` or `to` is included
- One user's range never shows another user's expenses

---

## 12. Error handling expectations

Checked in this order; the first failure is shown.

| Case | Message |
| --- | --- |
| `from` or `to` is non-empty and not a real `YYYY-MM-DD` date | Enter valid dates. |
| `from` is after `to` | The From date must be on or before the To date. |

In both cases the page returns 200 with all-time figures and no range text. An invalid date leaves its field empty; in the reversed case both fields keep their values. Unknown query parameters are ignored.

---

## 13. Assumptions

- The filter covers all spending figures, not only recent activity
- Custom From and To dates only; no presets such as "This month" or "Last 30 days"
- The default view stays all time
- A one-sided range is allowed, and `from` equal to `to` shows a single day
- Future dates are allowed
- The range is not saved in the session
- Recent activity stays capped at 10, with no pagination

---

## 14. Definition of done

The demo figures below use `M` for the month in which the database was seeded.

- [ ] `/profile` with no parameters shows the all-time figures, and `?from=&to=` does the same
- [ ] `?from=M-01&to=M-07`: `₹2,070.00`, 3 expenses; order Bills, Food, Transport
- [ ] `?from=M-10&to=M-18`: `₹3,150.00`, 3 expenses (both end days included)
- [ ] Only `from`, and only `to`, each filter on that side
- [ ] A range with no expenses shows `₹0.00`, `0 expenses`, top category `—` and "No expenses in this date range."
- [ ] With more than 10 expenses in a range, 10 are listed and the totals cover all in the range
- [ ] `?from=abc`, `?from=2026-02-30` and `?from=20261201` show "Enter valid dates." with all-time figures
- [ ] `from` after `to` shows the order message with all-time figures
- [ ] The fields stay filled after applying, and "Clear" returns to the all-time view
- [ ] Signed out, `/profile?from=M-01` redirects to login
- [ ] A second user sees none of the demo data in any range
- [ ] A database error with a range shows the error state, and "Try again" keeps the range
- [ ] No horizontal scroll at 360px
- [ ] Placeholder routes return the same strings as before
