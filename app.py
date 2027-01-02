import os
import re
import secrets
import sqlite3
from datetime import date, datetime
from itertools import groupby

from flask import Flask, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from database.db import (
    CATEGORIES,
    create_expense,
    create_user,
    get_category_totals,
    get_db,
    get_expense_summary,
    get_recent_expenses,
    get_user_by_email,
    get_user_by_id,
    init_db,
    seed_db,
)

app = Flask(__name__)
# Without SECRET_KEY set, a restart signs everyone out.
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)

with app.app_context():
    init_db()
    seed_db()


@app.template_filter("rupees")
def rupees(value):
    return f"₹{value:,.2f}"


# ------------------------------------------------------------------ #
# Routes                                                              #
# ------------------------------------------------------------------ #

@app.route("/")
def landing():
    return render_template("landing.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(url_for("profile"))

    if request.method == "GET":
        return render_template("register.html")

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    local, _, domain = email.partition("@")
    if not (name and email and password):
        error = "All fields are required."
    elif not (local and domain):
        error = "Enter a valid email address."
    elif len(password) < 8:
        error = "Password must be at least 8 characters."
    else:
        try:
            create_user(name, email, password)
        except sqlite3.IntegrityError:
            error = "An account with that email already exists."
        else:
            return redirect(url_for("login"))

    return render_template("register.html", error=error, name=name, email=email)


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("profile"))

    if request.method == "GET":
        return render_template("login.html")

    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    if not (email and password):
        error = "All fields are required."
    else:
        user = get_user_by_email(email)
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            return redirect(url_for("profile"))
        error = "Invalid email or password."

    return render_template("login.html", error=error, email=email)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("landing"))


def parse_date(value):
    """Return the date for an exact YYYY-MM-DD string, or None."""
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.isoformat() == value else None


def format_date(day):
    return day.strftime("%d %b %Y")


def read_date_filter(args):
    """Return the template values and query bounds for ?from= and ?to=."""
    raw_from = args.get("from", "").strip()
    raw_to = args.get("to", "").strip()
    start = parse_date(raw_from)
    end = parse_date(raw_to)

    error = None
    if (raw_from and not start) or (raw_to and not end):
        error = "Enter valid dates."
    elif start and end and start > end:
        error = "The From date must be on or before the To date."

    if error:
        bounds = (None, None)
        range_text = None
    else:
        bounds = (raw_from or None, raw_to or None)
        if start and end:
            range_text = f"{format_date(start)} to {format_date(end)}"
        elif start:
            range_text = f"From {format_date(start)}"
        elif end:
            range_text = f"Up to {format_date(end)}"
        else:
            range_text = None

    filters = {
        "from_value": raw_from if start else "",
        "to_value": raw_to if end else "",
        "filter_error": error,
        "range_text": range_text,
        "submitted": bool(raw_from or raw_to),
        "retry_url": url_for(
            "profile", **{"from": raw_from or None, "to": raw_to or None}
        ),
    }
    return filters, bounds


@app.route("/profile")
def profile():
    user_id = session.get("user_id")
    if not user_id:
        return redirect(url_for("login"))

    filters, (date_from, date_to) = read_date_filter(request.args)

    try:
        user = get_user_by_id(user_id)
        if user is None:
            session.clear()
            return redirect(url_for("login"))
        summary = get_expense_summary(user_id, date_from, date_to)
        category_rows = get_category_totals(user_id, date_from, date_to)
        recent = get_recent_expenses(user_id, date_from=date_from, date_to=date_to)
    except sqlite3.Error:
        app.logger.exception("Could not load the profile page")
        return render_template("profile.html", load_error=True, **filters), 500

    total = summary["total"]
    categories = [
        {
            "name": row["category"],
            "total": row["total"],
            "percent": row["total"] / total * 100 if total else 0,
        }
        for row in category_rows
    ]
    days = [
        {
            "date": format_date(date.fromisoformat(day)),
            "expenses": [
                {
                    "category": row["category"],
                    "description": row["description"] or "—",
                    "amount": row["amount"],
                }
                for row in rows
            ],
        }
        for day, rows in groupby(recent, key=lambda row: row["date"])
    ]

    return render_template(
        "profile.html",
        user=user,
        member_since=datetime.fromisoformat(user["created_at"]).strftime("%B %Y"),
        total=total,
        count=summary["count"],
        categories=categories,
        days=days,
        **filters,
    )


MAX_AMOUNT = 10_000_000
MAX_DESCRIPTION = 200


def expense_error(amount, category, day, description):
    """Return the message for the first invalid field, or None."""
    if not (amount and category and day):
        return "Amount, category and date are required."
    # float() alone would also accept "nan", "inf", "1e3" and "1_000".
    plain = re.fullmatch(r"\d+(\.\d{1,2})?", amount, re.ASCII)
    if not (plain and 0 < float(amount) <= MAX_AMOUNT):
        return "Enter an amount between ₹0.01 and ₹10,000,000 with up to 2 decimal places."
    if category not in CATEGORIES:
        return "Choose a valid category."
    if not parse_date(day):
        return "Enter a valid date."
    if len(description) > MAX_DESCRIPTION:
        return "Description must be 200 characters or fewer."
    return None


@app.route("/expenses/add", methods=["GET", "POST"])
def add_expense():
    user_id = session.get("user_id")
    if not user_id:
        return redirect(url_for("login"))

    values = {
        field: request.form.get(field, "").strip()
        for field in ("amount", "category", "date", "description")
    }

    def show_form(error=None, status=200):
        page = render_template(
            "add_expense.html", categories=CATEGORIES, error=error, **values
        )
        return page, status

    try:
        if get_user_by_id(user_id) is None:
            session.clear()
            return redirect(url_for("login"))

        if request.method == "GET":
            values["date"] = date.today().isoformat()
            return show_form()

        error = expense_error(
            values["amount"],
            values["category"],
            values["date"],
            values["description"],
        )
        if error:
            return show_form(error)

        create_expense(
            user_id,
            float(values["amount"]),
            values["category"],
            values["date"],
            values["description"] or None,
        )
    except sqlite3.Error:
        app.logger.exception("Could not save the expense")
        return show_form("Could not save the expense. Please try again.", 500)

    return redirect(url_for("profile"))


# ------------------------------------------------------------------ #
# Placeholder routes — students will implement these                  #
# ------------------------------------------------------------------ #


@app.route("/expenses/<int:id>/edit")
def edit_expense(id):
    return "Edit expense — coming in Step 8"


@app.route("/expenses/<int:id>/delete")
def delete_expense(id):
    return "Delete expense — coming in Step 9"


if __name__ == "__main__":
    app.run(debug=True, port=5001)
