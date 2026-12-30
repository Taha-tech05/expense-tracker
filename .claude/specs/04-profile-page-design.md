# Spec: Profile Page Design

## 1. Overview

Replace the `/profile` placeholder with a read-only page showing the logged-in user's account and spending. The page's main job is to answer "how much have I spent, and where did it go?".

The visual design follows `.claude/skills/frontend-design/SKILL.md`.

## 2. Depends on

Steps 1 to 3: the database, registration, and login with `session["user_id"]`.

## 3. Route

`GET /profile`

| Case | Result |
| --- | --- |
| No session | 302 to login |
| Session user no longer exists | Session cleared, 302 to login |
| Database error (`sqlite3.Error`) | Status 500, the page with an error message and a "Try again" link |
| Otherwise | 200, `profile.html` |

The user is identified only by the session.

## 4. Data

No schema changes. Functions in `database/db.py`, parameterized, each closing its connection, every expense query filtered on `user_id`:

| Function | Returns |
| --- | --- |
| `get_user_by_id(user_id)` | `id`, `name`, `email`, `created_at`, or `None`. Never `password_hash`. |
| `get_expense_summary(user_id)` | `total` (0 if none) and `count` |
| `get_category_totals(user_id)` | `category`, `total`, largest first, ties by name |
| `get_recent_expenses(user_id, limit=10)` | Newest first by `date`, then `id` |

Totals cover all time. No SQL in `app.py`.

## 5. Design

### Colors

Existing variables: `--ink`, `--paper`, `--accent` (forest), `--accent-2` (marigold). New in `:root`: `--slate` and `--plum`. Color only supports category identity; every category also has an icon and a name.

### Type

`--font-display` for the name, total and section headings, `--font-body` elsewhere. Tabular numbers. No all-caps labels.

### Layout

```
(initial)  Name
           email · Member since Month YYYY

Total spent
₹5,790.00                     8 expenses
                              Top category: Shopping

Where it went            |  Recent activity
[icon] Shopping  ₹ · %   |  18 Dec 2026
███████████░░░░          |  [icon] New shoes      ₹
[icon] Bills     ₹ · %   |         Shopping
███████░░░░░░░░          |
```

- Spacing on an 8px scale: 24-32px within sections, 48-64px between them
- One card only, the total. The other sections are separated by space and hairlines, not identical cards
- Recent activity is a list grouped by day, not a table. A missing description shows `—`
- Amounts right-aligned, `₹1,500.00`. Dates `DD Mon YYYY`
- At 900px and below: one column
- No horizontal page scroll at 360px; Profile and Sign out stay in the navbar

### Icons

Lucide only, stroke width 2, inline SVG in `templates/_icons.html`. No package or CDN. Icons are decorative (`aria-hidden`) because text always accompanies them.

| Category | Icon |
| --- | --- |
| Food | `utensils` |
| Transport | `car` |
| Bills | `receipt-text` |
| Health | `heart-pulse` |
| Entertainment | `clapperboard` |
| Shopping | `shopping-bag` |
| Other, and any unknown category | `shapes` |

### Motion

- One page entrance, under 600ms in total (opacity and transform)
- Signature: the total counts up from zero while the category bars fill
- With `prefers-reduced-motion: reduce`, nothing moves
- Without JavaScript the final total is already in the HTML

### States

- **Empty:** `₹0.00`, `0 expenses`, top category `—`, and an icon with "No expenses yet." replacing both lists. No link to `/expenses/add`
- **Error:** see section 3
- **Loading:** none, the page is server-rendered
- **Overspent:** none, there are no budgets yet

## 6. Files

- Change: `app.py`, `database/db.py`, `templates/base.html`, `static/css/style.css`, `CLAUDE.md`
- Create: `templates/profile.html`, `templates/_icons.html`, `static/js/profile.js`

No new pip packages. `static/js/main.js` is unchanged.

## 7. Rules

- Templates extend `base.html`, use `url_for`, and keep autoescaping on
- Colors, fonts and radii come from `:root`
- No editing, filtering or pagination; later steps stay as placeholders

## 8. Definition of done

- [ ] Signed out, or with a missing user, `/profile` redirects to login with no loop
- [ ] Demo user: `₹5,790.00`, 8 expenses; order Shopping, Bills, Food, Health, Entertainment, Other, Transport
- [ ] New user sees the empty state and none of the demo data
- [ ] More than 10 expenses: 10 listed, totals cover all
- [ ] No password hash in the page source
- [ ] Database error shows the error state
- [ ] No horizontal scroll at 360px
- [ ] Reduced motion shows the final page immediately
- [ ] Other placeholder routes are unchanged
