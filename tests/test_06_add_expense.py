"""Tests for .claude/specs/06-add-expense.md (Step 6)."""

import logging
import sqlite3
from datetime import date
from urllib.parse import urlsplit

import pytest

import database.db
from database.db import create_expense, get_db
from test_05_date_filter_for_profile_page import (
    breakdown_text,
    new_user,
    one,
    parse,
    recent_text,
    sign_in,
    total_text,
)

URL = "/expenses/add"
CATEGORIES = ("Food", "Transport", "Bills", "Health", "Entertainment",
              "Shopping", "Other")

REQUIRED = "Amount, category and date are required."
BAD_AMOUNT = ("Enter an amount between ₹0.01 and ₹10,000,000 with up to "
              "2 decimal places.")
BAD_CATEGORY = "Choose a valid category."
BAD_DATE = "Enter a valid date."
LONG_DESCRIPTION = "Description must be 200 characters or fewer."
SAVE_FAILED = "Could not save the expense. Please try again."


# ------------------------------------------------------------------ #
# Helpers and fixtures                                                #
# ------------------------------------------------------------------ #

def form_data(**overrides):
    data = {"amount": "250.50", "category": "Food",
            "date": "2026-12-15", "description": "Lunch"}
    data.update(overrides)
    return data


def rows():
    conn = get_db()
    try:
        return [dict(r) for r in conn.execute(
            "SELECT id, user_id, amount, category, date, description,"
            " typeof(amount) AS amount_type, typeof(date) AS date_type"
            " FROM expenses ORDER BY id")]
    finally:
        conn.close()


def run_sql(statement):
    conn = get_db()
    try:
        with conn:
            conn.execute(statement)
    finally:
        conn.close()


def break_insert_with_missing_table():
    run_sql("DROP TABLE expenses")


def break_insert_with_trigger():
    run_sql("CREATE TRIGGER reject_insert BEFORE INSERT ON expenses"
            " BEGIN SELECT RAISE(ABORT, 'rejected'); END")


def add_form(page):
    return one([f for f in page.by_tag("form")
                if f.attrs.get("action") == URL])


def control(page, name):
    return one([n for n in add_form(page).iter()
                if n.tag in ("input", "select")
                and n.attrs.get("name") == name])


def selected_category(page):
    chosen = [o for o in control(page, "category").by_tag("option")
              if "selected" in o.attrs]
    return one(chosen).attrs.get("value")


def submitted_values(page):
    return {
        "amount": control(page, "amount").attrs.get("value") or "",
        "category": selected_category(page),
        "date": control(page, "date").attrs.get("value") or "",
        "description": control(page, "description").attrs.get("value") or "",
    }


def assert_error(response, message, status=200):
    assert response.status_code == status
    page = parse(response)
    error = one(page.by_class("auth-error"))
    assert error.text() == message
    assert error.attrs.get("role") == "alert"
    add_form(page)
    return page


def assert_redirect(response, path):
    assert response.status_code == 302
    assert urlsplit(response.headers["Location"]).path == path


def profile_page(client):
    response = client.get("/profile")
    assert response.status_code == 200
    return parse(response)


def add_links(node):
    return [a for a in node.by_tag("a") if a.attrs.get("href") == URL]


@pytest.fixture
def user_id(client):
    """A signed-in user with no expenses."""
    uid = new_user()
    sign_in(client, uid)
    return uid


# ------------------------------------------------------------------ #
# Access                                                              #
# ------------------------------------------------------------------ #

@pytest.mark.parametrize("method", ["get", "post"])
def test_signed_out_request_is_redirected_to_login_and_saves_nothing(
        client, method):
    new_user()
    kwargs = {"data": form_data()} if method == "post" else {}

    response = getattr(client, method)(URL, **kwargs)

    assert_redirect(response, "/login")
    assert rows() == []


@pytest.mark.parametrize("method", ["get", "post"])
def test_missing_session_user_is_redirected_and_session_cleared(client, method):
    sign_in(client, 9999)
    kwargs = {"data": form_data()} if method == "post" else {}

    response = getattr(client, method)(URL, **kwargs)

    assert_redirect(response, "/login")
    with client.session_transaction() as session:
        assert "user_id" not in session
    assert rows() == []


# ------------------------------------------------------------------ #
# The form                                                            #
# ------------------------------------------------------------------ #

def test_form_page_has_title_and_heading(client, user_id):
    response = client.get(URL)

    assert response.status_code == 200
    page = parse(response)
    assert one(page.by_tag("title")).text() == "Add expense — Spendly"
    assert "Add expense" in [h.text() for tag in ("h1", "h2")
                             for h in page.by_tag(tag)]


@pytest.mark.parametrize("class_name", [
    "auth-section", "auth-container", "auth-header", "auth-title", "auth-card",
])
def test_form_page_reuses_the_register_layout(client, user_id, class_name):
    page = parse(client.get(URL))

    assert page.by_class(class_name)


def test_form_posts_to_the_add_expense_route(client, user_id):
    form = add_form(parse(client.get(URL)))

    assert form.attrs.get("method", "").lower() == "post"


def test_form_offers_all_categories_after_an_empty_first_option(client, user_id):
    select = control(parse(client.get(URL)), "category")

    options = select.by_tag("option")
    assert options[0].attrs.get("value") == ""
    assert options[0].text() == "Choose a category"
    assert [o.attrs.get("value", o.text()) for o in options[1:]] == list(
        CATEGORIES)
    assert [o.text() for o in options[1:]] == list(CATEGORIES)


def test_form_date_defaults_to_today_and_other_fields_are_empty(client, user_id):
    before = date.today().isoformat()
    page = parse(client.get(URL))
    after = date.today().isoformat()

    assert control(page, "date").attrs.get("value") in {before, after}
    assert not control(page, "amount").attrs.get("value")
    assert not control(page, "description").attrs.get("value")
    chosen = [o.attrs.get("value")
              for o in control(page, "category").by_tag("option")
              if "selected" in o.attrs]
    assert chosen in ([], [""])
    assert page.by_class("auth-error") == []


@pytest.mark.parametrize("name,tag,attributes", [
    ("amount", "input", {"type": "number", "step": "0.01", "min": "0.01",
                         "max": "10000000"}),
    ("category", "select", {}),
    ("date", "input", {"type": "date"}),
    ("description", "input", {"type": "text", "maxlength": "200"}),
])
def test_form_control_has_the_specified_type_and_attributes(
        client, user_id, name, tag, attributes):
    field = control(parse(client.get(URL)), name)

    assert field.tag == tag
    assert field.has_class("form-input")
    for key, value in attributes.items():
        assert field.attrs.get(key) == value, key


@pytest.mark.parametrize("name,required", [
    ("amount", True),
    ("category", True),
    ("date", True),
    ("description", False),
])
def test_form_marks_required_fields(client, user_id, name, required):
    field = control(parse(client.get(URL)), name)

    assert ("required" in field.attrs) is required


def test_amount_field_has_autofocus(client, user_id):
    assert "autofocus" in control(parse(client.get(URL)), "amount").attrs


@pytest.mark.parametrize("name", ["amount", "category", "date", "description"])
def test_form_field_has_a_label_inside_a_form_group(client, user_id, name):
    page = parse(client.get(URL))
    field = control(page, name)

    assert field.attrs.get("id")
    label = one([n for n in add_form(page).by_tag("label")
                 if n.attrs.get("for") == field.attrs["id"]])
    assert label.text()
    assert any(field in group.iter() for group in page.by_class("form-group"))


@pytest.mark.parametrize("name,text", [
    ("amount", "Amount (₹)"),
    ("description", "Description (optional)"),
])
def test_form_label_text(client, user_id, name, text):
    page = parse(client.get(URL))
    field_id = control(page, name).attrs["id"]

    label = one([n for n in page.by_tag("label")
                 if n.attrs.get("for") == field_id])

    assert label.text() == text


def test_form_has_a_save_expense_button(client, user_id):
    form = add_form(parse(client.get(URL)))

    button = one(form.by_class("btn-submit"))

    assert "Save expense" in (button.text(), button.attrs.get("value"))


def test_cancel_link_below_the_card_goes_to_profile(client, user_id):
    page = parse(client.get(URL))

    cancel = one([a for a in page.by_tag("a") if a.text() == "Cancel"])
    card = one(page.by_class("auth-card"))
    nodes = list(page.iter())
    assert cancel.attrs.get("href") == "/profile"
    assert cancel not in list(card.iter())
    assert nodes.index(cancel) > nodes.index(card)
    assert any(cancel in n.iter() for n in page.by_class("auth-switch"))


# ------------------------------------------------------------------ #
# Saving                                                              #
# ------------------------------------------------------------------ #

def test_valid_submission_redirects_to_unfiltered_profile(client, user_id):
    response = client.post(URL, data=form_data())

    assert_redirect(response, "/profile")
    assert urlsplit(response.headers["Location"]).query == ""


def test_valid_submission_adds_one_row_with_the_submitted_data(client, user_id):
    client.post(URL, data=form_data())

    row = one(rows())
    assert row["user_id"] == user_id
    assert row["amount"] == pytest.approx(250.50)
    assert row["amount_type"] in ("real", "integer")
    assert row["category"] == "Food"
    assert row["date"] == "2026-12-15"
    assert row["date_type"] == "text"
    assert row["description"] == "Lunch"


@pytest.mark.parametrize("category", CATEGORIES)
def test_every_listed_category_is_accepted(client, user_id, category):
    response = client.post(URL, data=form_data(category=category))

    assert_redirect(response, "/profile")
    assert one(rows())["category"] == category


def test_saved_expense_raises_profile_total_and_count(client, user_id):
    create_expense(user_id, 100, "Bills", "2026-12-01", "earlier")
    before = total_text(profile_page(client))
    assert "₹100.00" in before and "1 expense" in before

    client.post(URL, data=form_data(date=date.today().isoformat()))

    after = total_text(profile_page(client))
    assert "₹350.50" in after
    assert "2 expenses" in after


def test_saved_expense_appears_in_breakdown_and_recent_activity(client, user_id):
    client.post(URL, data=form_data())

    page = profile_page(client)

    assert "Food" in breakdown_text(page)
    assert "₹250.50" in breakdown_text(page)
    assert "Lunch" in recent_text(page)
    assert "₹250.50" in recent_text(page)


@pytest.mark.parametrize("description", [None, "", "   "])
def test_missing_description_is_stored_as_null(client, user_id, description):
    data = form_data(description=description)
    if description is None:
        del data["description"]

    response = client.post(URL, data=data)

    assert_redirect(response, "/profile")
    assert one(rows())["description"] is None


def test_missing_description_shows_a_dash_on_profile(client, user_id):
    client.post(URL, data=form_data(description=""))

    assert "—" in recent_text(profile_page(client))


def test_submitted_values_are_stripped_before_saving(client, user_id):
    response = client.post(URL, data={
        "amount": "  250.50  ", "category": " Food ",
        "date": " 2026-12-15 ", "description": "  Lunch  "})

    assert_redirect(response, "/profile")
    row = one(rows())
    assert row["amount"] == pytest.approx(250.50)
    assert (row["category"], row["date"], row["description"]) == (
        "Food", "2026-12-15", "Lunch")


def test_reloading_the_profile_after_saving_does_not_add_again(client, user_id):
    response = client.post(URL, data=form_data(), follow_redirects=True)
    assert response.request.path == "/profile"

    client.get("/profile")
    client.get("/profile")

    assert len(rows()) == 1


def test_future_dates_are_allowed(client, user_id):
    response = client.post(URL, data=form_data(date="2099-01-01"))

    assert_redirect(response, "/profile")
    assert one(rows())["date"] == "2099-01-01"


@pytest.mark.parametrize("amount", [
    "0.01", "250", "250.5", "250.50", "10000000", "10000000.00",
])
def test_valid_amount_is_accepted(client, user_id, amount):
    response = client.post(URL, data=form_data(amount=amount))

    assert_redirect(response, "/profile")
    assert one(rows())["amount"] == pytest.approx(float(amount))


def test_200_character_description_is_accepted(client, user_id):
    response = client.post(URL, data=form_data(description="x" * 200))

    assert_redirect(response, "/profile")
    assert one(rows())["description"] == "x" * 200


def test_description_length_is_measured_after_stripping(client, user_id):
    response = client.post(
        URL, data=form_data(description="  " + "x" * 200 + "  "))

    assert_redirect(response, "/profile")
    assert one(rows())["description"] == "x" * 200


# ------------------------------------------------------------------ #
# Ownership                                                           #
# ------------------------------------------------------------------ #

@pytest.mark.parametrize("where", ["form", "query"])
def test_forged_user_id_does_not_change_the_owner(client, user_id, where):
    other = new_user("Ben", "ben@example.com")
    data = form_data()
    url = URL
    if where == "form":
        data["user_id"] = str(other)
    else:
        url = f"{URL}?user_id={other}"

    client.post(url, data=data)

    assert one(rows())["user_id"] == user_id


def test_a_second_user_does_not_see_the_new_expense(client, user_id):
    client.post(URL, data=form_data(description="private-lunch"))
    sign_in(client, new_user("Ben", "ben@example.com"))

    page = profile_page(client)

    assert "private-lunch" not in page.text()
    assert "₹0.00" in total_text(page)
    assert "0 expenses" in total_text(page)


# ------------------------------------------------------------------ #
# Validation                                                          #
# ------------------------------------------------------------------ #

@pytest.mark.parametrize("name", ["amount", "category", "date"])
@pytest.mark.parametrize("value", [None, "", "   "])
def test_empty_required_field_is_rejected(client, user_id, name, value):
    data = form_data(**{name: value})
    if value is None:
        del data[name]

    response = client.post(URL, data=data)

    assert_error(response, REQUIRED)
    assert rows() == []


def test_completely_empty_post_is_rejected(client, user_id):
    response = client.post(URL, data={})

    assert_error(response, REQUIRED)
    assert rows() == []


@pytest.mark.parametrize("amount", [
    "0", "0.00", "-5", "abc", "nan", "inf", "1e3", "1_000", "1,000", "+5",
    ".5", "5.", "10.005", "10000000.01", "10000001",
])
def test_invalid_amount_is_rejected(client, user_id, amount):
    response = client.post(URL, data=form_data(amount=amount))

    assert_error(response, BAD_AMOUNT)
    assert rows() == []


@pytest.mark.parametrize("category", [
    "Travel", "food", "FOOD", "Choose a category",
])
def test_category_outside_the_list_is_rejected(client, user_id, category):
    response = client.post(URL, data=form_data(category=category))

    assert_error(response, BAD_CATEGORY)
    assert rows() == []


@pytest.mark.parametrize("value", [
    "2026-02-30", "20261201", "2026-13-01", "2026-12-1", "01-12-2026",
    "2026-12-01T00:00", "abc",
])
def test_invalid_date_is_rejected(client, user_id, value):
    response = client.post(URL, data=form_data(date=value))

    assert_error(response, BAD_DATE)
    assert rows() == []


def test_201_character_description_is_rejected(client, user_id):
    response = client.post(URL, data=form_data(description="x" * 201))

    assert_error(response, LONG_DESCRIPTION)
    assert rows() == []


@pytest.mark.parametrize("overrides,message", [
    ({"amount": "abc", "date": ""}, REQUIRED),
    ({"amount": "abc", "category": "Nope", "date": "abc",
      "description": "x" * 201}, BAD_AMOUNT),
    ({"category": "Nope", "date": "abc", "description": "x" * 201},
     BAD_CATEGORY),
    ({"date": "abc", "description": "x" * 201}, BAD_DATE),
], ids=["required-first", "amount-second", "category-third", "date-fourth"])
def test_only_the_first_failure_in_order_is_shown(
        client, user_id, overrides, message):
    response = client.post(URL, data=form_data(**overrides))

    assert_error(response, message)
    assert rows() == []


@pytest.mark.parametrize("overrides", [
    {"amount": "10.005"},
    {"amount": "abc"},
    {"date": "2026-02-30"},
    {"description": "x" * 201},
], ids=["amount-precision", "amount-text", "date", "description"])
def test_all_submitted_values_are_kept_after_an_error(
        client, user_id, overrides):
    data = form_data(category="Health", **overrides)

    page = parse(client.post(URL, data=data))

    assert page.by_class("auth-error")
    assert submitted_values(page) == data


def test_kept_values_include_an_empty_amount(client, user_id):
    data = form_data(amount="", category="Bills")

    page = assert_error(client.post(URL, data=data), REQUIRED)

    assert submitted_values(page) == data


# ------------------------------------------------------------------ #
# Escaping                                                            #
# ------------------------------------------------------------------ #

SCRIPT = "<script>alert(1)</script>"


def test_script_in_description_is_shown_as_text_on_profile(client, user_id):
    client.post(URL, data=form_data(description=SCRIPT))

    response = client.get("/profile")

    assert SCRIPT not in response.get_data(as_text=True)
    assert SCRIPT in recent_text(parse(response))


def test_script_in_description_is_escaped_when_refilled(client, user_id):
    breakout = '">' + SCRIPT

    response = client.post(
        URL, data=form_data(amount="abc", description=breakout))

    assert SCRIPT not in response.get_data(as_text=True)
    assert control(parse(response), "description").attrs["value"] == breakout


# ------------------------------------------------------------------ #
# Database errors                                                     #
# ------------------------------------------------------------------ #

@pytest.mark.parametrize("break_insert", [
    break_insert_with_missing_table, break_insert_with_trigger,
])
def test_database_error_while_saving_shows_form_with_status_500(
        client, user_id, break_insert):
    break_insert()
    data = form_data()

    response = client.post(URL, data=data)

    page = assert_error(response, SAVE_FAILED, status=500)
    assert submitted_values(page) == data


def test_database_error_while_saving_is_logged_with_traceback(
        client, user_id, caplog):
    break_insert_with_trigger()

    with caplog.at_level(logging.ERROR):
        client.post(URL, data=form_data())

    assert any(r.levelno == logging.ERROR and r.exc_info
               and issubclass(r.exc_info[0], sqlite3.Error)
               for r in caplog.records)


def test_database_error_on_user_lookup_when_getting_the_form(
        client, user_id, tmp_path, monkeypatch):
    # A directory cannot be opened as a database.
    monkeypatch.setattr(database.db, "DB_PATH", str(tmp_path))

    response = client.get(URL)

    assert_error(response, SAVE_FAILED, status=500)


def test_database_error_on_user_lookup_when_posting_keeps_values(
        client, user_id, tmp_path, monkeypatch):
    data = form_data()
    monkeypatch.setattr(database.db, "DB_PATH", str(tmp_path))

    response = client.post(URL, data=data)

    page = assert_error(response, SAVE_FAILED, status=500)
    assert submitted_values(page) == data


def test_database_error_on_user_lookup_is_logged_with_traceback(
        client, user_id, tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(database.db, "DB_PATH", str(tmp_path))

    with caplog.at_level(logging.ERROR):
        client.get(URL)

    assert any(r.levelno == logging.ERROR and r.exc_info
               and issubclass(r.exc_info[0], sqlite3.Error)
               for r in caplog.records)


# ------------------------------------------------------------------ #
# Profile link                                                        #
# ------------------------------------------------------------------ #

@pytest.mark.parametrize("with_expense", [False, True])
def test_profile_header_has_an_add_expense_link(client, user_id, with_expense):
    if with_expense:
        create_expense(user_id, 10, "Food", "2026-12-01", "one")

    page = profile_page(client)

    link = one(add_links(one(page.by_class("profile-header"))))
    assert link.text() == "Add expense"
    assert link.has_class("btn-primary")


def test_profile_load_error_state_has_no_add_expense_link(client, user_id):
    run_sql("DROP TABLE expenses")

    response = client.get("/profile")

    assert response.status_code == 500
    assert add_links(parse(response)) == []


def test_navbar_has_no_add_expense_link(client, user_id):
    page = profile_page(client)

    for nav in page.by_tag("nav"):
        assert add_links(nav) == []


# ------------------------------------------------------------------ #
# Data layer                                                          #
# ------------------------------------------------------------------ #

def test_create_expense_commits_the_row_and_returns_its_id(user_id):
    new_id = create_expense(user_id, 99.5, "Bills", "2026-12-02", "power")

    row = one(rows())
    assert row["id"] == new_id
    assert (row["user_id"], row["amount"], row["category"], row["date"],
            row["description"]) == (
        user_id, 99.5, "Bills", "2026-12-02", "power")


def test_create_expense_description_defaults_to_null(user_id):
    create_expense(user_id, 5, "Other", "2026-12-02")

    assert one(rows())["description"] is None


@pytest.fixture
def opened_connections(monkeypatch):
    real_get_db = database.db.get_db
    opened = []

    def tracking_get_db():
        conn = real_get_db()
        opened.append(conn)
        return conn

    monkeypatch.setattr(database.db, "get_db", tracking_get_db)
    return opened


def assert_closed(connections):
    assert connections
    for conn in connections:
        with pytest.raises(sqlite3.ProgrammingError):
            conn.execute("SELECT 1")


def test_create_expense_closes_its_connection(user_id, opened_connections):
    create_expense(user_id, 5, "Other", "2026-12-02")

    assert_closed(opened_connections)


def test_create_expense_closes_its_connection_when_the_insert_fails(
        opened_connections):
    with pytest.raises(sqlite3.Error):
        create_expense(9999, 5, "Other", "2026-12-02")

    assert_closed(opened_connections)


# ------------------------------------------------------------------ #
# Later steps                                                         #
# ------------------------------------------------------------------ #

@pytest.mark.parametrize("url,step", [
    ("/expenses/1/edit", "Step 8"),
    ("/expenses/1/delete", "Step 9"),
])
def test_later_step_placeholder_keeps_its_label(client, url, step):
    response = client.get(url)

    assert response.status_code == 200
    assert f"coming in {step}" in response.get_data(as_text=True)
