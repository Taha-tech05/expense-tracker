"""Tests for .claude/specs/05-date-filter-for-profile-page.md (Step 5)."""

import re
from datetime import date
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlsplit

import pytest

from database.db import (
    create_user,
    get_category_totals,
    get_db,
    get_expense_summary,
    get_recent_expenses,
    get_user_by_email,
    seed_db,
)

INVALID_MESSAGE = "Enter valid dates."
ORDER_MESSAGE = "The From date must be on or before the To date."
EMPTY_RANGE_MESSAGE = "No expenses in this date range."
NO_EXPENSES_MESSAGE = "No expenses yet."
RANGE_TEXT = re.compile(r"\bFrom \d{2} |\bUp to \d{2} |\d{2} \w{3} \d{4} to ")

VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input",
             "link", "meta", "source", "track", "wbr"}


# ------------------------------------------------------------------ #
# HTML helpers                                                        #
# ------------------------------------------------------------------ #

class Node:
    def __init__(self, tag, attrs, parent=None):
        self.tag = tag
        self.attrs = dict(attrs)
        self.parent = parent
        self.children = []

    def iter(self):
        yield self
        for child in self.children:
            if isinstance(child, Node):
                yield from child.iter()

    def text(self):
        parts = []

        def walk(node):
            if node.tag in ("script", "style"):
                return
            for child in node.children:
                if isinstance(child, Node):
                    walk(child)
                else:
                    parts.append(child)

        walk(self)
        return " ".join(" ".join(parts).split())

    def has_class(self, name):
        return name in (self.attrs.get("class") or "").split()

    def by_class(self, name):
        return [n for n in self.iter() if n.has_class(name)]

    def by_tag(self, tag):
        return [n for n in self.iter() if n.tag == tag]


class TreeBuilder(HTMLParser):
    def __init__(self):
        super().__init__()
        self.root = Node("root", [])
        self.current = self.root

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs, self.current)
        self.current.children.append(node)
        if tag not in VOID_TAGS:
            self.current = node

    def handle_startendtag(self, tag, attrs):
        self.current.children.append(Node(tag, attrs, self.current))

    def handle_endtag(self, tag):
        node = self.current
        while node is not self.root and node.tag != tag:
            node = node.parent
        if node is not self.root:
            self.current = node.parent

    def handle_data(self, data):
        self.current.children.append(data)


def parse(response):
    builder = TreeBuilder()
    builder.feed(response.get_data(as_text=True))
    return builder.root


def one(nodes):
    assert len(nodes) == 1, f"expected exactly one element, found {len(nodes)}"
    return nodes[0]


def total_text(page):
    return one(page.by_class("profile-total")).text()


def field(page, name):
    return one([n for n in page.by_tag("input") if n.attrs.get("name") == name])


def field_value(page, name):
    return field(page, name).attrs.get("value") or ""


def links(page, label):
    return [a for a in page.by_tag("a") if a.text() == label]


def breakdown_text(page):
    text = page.text()
    assert "Where it went" in text and "Recent activity" in text
    return text.split("Where it went", 1)[1].split("Recent activity", 1)[0]


def recent_text(page):
    text = page.text()
    assert "Recent activity" in text
    return text.split("Recent activity", 1)[1]


def category_order(page):
    names = ("Food", "Transport", "Bills", "Health", "Entertainment",
             "Shopping", "Other")
    section = breakdown_text(page)
    found = [(m.start(), name) for name in names
             for m in [re.search(rf"\b{name}\b", section)] if m]
    return [name for _, name in sorted(found)]


def amounts(text):
    return [float(a.replace(",", ""))
            for a in re.findall(r"₹\s?([\d,]+\.\d{2})", text)]


def assert_figures(page, total, count):
    text = total_text(page)
    assert total in text
    assert re.search(rf"\b{count} expenses?\b", text), text


# ------------------------------------------------------------------ #
# Data helpers and fixtures                                           #
# ------------------------------------------------------------------ #

def user_id_for(email):
    return get_user_by_email(email)["id"]


def new_user(name="Asha Rao", email="asha@example.com"):
    create_user(name, email, "password123")
    return user_id_for(email)


def add_expense(user_id, amount, category, day, description):
    conn = get_db()
    try:
        with conn:
            conn.execute(
                "INSERT INTO expenses (user_id, amount, category, date, description)"
                " VALUES (?, ?, ?, ?, ?)",
                (user_id, amount, category, day, description),
            )
    finally:
        conn.close()


def sign_in(client, user_id):
    with client.session_transaction() as session:
        session["user_id"] = user_id


@pytest.fixture
def demo(client):
    """Signed-in demo user. Returns the seeding month as YYYY-MM."""
    month = date.today().strftime("%Y-%m")
    seed_db()
    sign_in(client, user_id_for("demo@spendly.com"))
    return month


@pytest.fixture
def user_id(client):
    """Signed-in user with four expenses. All time: ₹1,500.00, 4 expenses."""
    uid = new_user()
    add_expense(uid, 100, "Food", "2026-11-30", "alpha-november")
    add_expense(uid, 200, "Transport", "2026-12-01", "bravo-first")
    add_expense(uid, 400, "Bills", "2026-12-15", "charlie-fifteenth")
    add_expense(uid, 800, "Health", "2026-12-16", "delta-sixteenth")
    sign_in(client, uid)
    return uid


ALL_DESCRIPTIONS = {"alpha-november", "bravo-first", "charlie-fifteenth",
                    "delta-sixteenth"}


def listed(page):
    text = page.text()
    return {d for d in ALL_DESCRIPTIONS if d in text}


def get_profile(client, **params):
    response = client.get("/profile", query_string=params)
    assert response.status_code == 200
    return parse(response)


def assert_all_time(page):
    assert_figures(page, "₹1,500.00", 4)
    assert listed(page) == ALL_DESCRIPTIONS
    assert not RANGE_TEXT.search(total_text(page))


# ------------------------------------------------------------------ #
# Access                                                              #
# ------------------------------------------------------------------ #

@pytest.mark.parametrize("url", [
    "/profile",
    "/profile?from=2026-12-01",
    "/profile?to=2026-12-15",
    "/profile?from=2026-12-01&to=2026-12-15",
    "/profile?from=abc",
])
def test_signed_out_visitor_is_redirected_to_login(client, url):
    response = client.get(url)

    assert response.status_code == 302
    assert urlsplit(response.headers["Location"]).path == "/login"


def test_missing_session_user_is_redirected_to_login_and_session_cleared(client):
    sign_in(client, 9999)

    response = client.get("/profile?from=2026-12-01")

    assert response.status_code == 302
    assert urlsplit(response.headers["Location"]).path == "/login"
    with client.session_transaction() as session:
        assert "user_id" not in session


# ------------------------------------------------------------------ #
# Filtering                                                           #
# ------------------------------------------------------------------ #

@pytest.mark.parametrize("url", ["/profile", "/profile?from=&to="])
def test_no_range_shows_all_time_figures(client, user_id, url):
    response = client.get(url)

    assert response.status_code == 200
    page = parse(response)
    assert_all_time(page)
    assert not page.by_class("auth-error")


def test_both_bounds_include_both_end_days(client, user_id):
    page = get_profile(client, **{"from": "2026-12-01", "to": "2026-12-15"})

    assert_figures(page, "₹600.00", 2)
    assert listed(page) == {"bravo-first", "charlie-fifteenth"}


def test_from_only_includes_that_day_and_later(client, user_id):
    page = get_profile(client, **{"from": "2026-12-15"})

    assert_figures(page, "₹1,200.00", 2)
    assert listed(page) == {"charlie-fifteenth", "delta-sixteenth"}


def test_to_only_includes_that_day_and_earlier(client, user_id):
    page = get_profile(client, to="2026-12-01")

    assert_figures(page, "₹300.00", 2)
    assert listed(page) == {"alpha-november", "bravo-first"}


def test_equal_from_and_to_shows_a_single_day(client, user_id):
    page = get_profile(client, **{"from": "2026-12-15", "to": "2026-12-15"})

    assert_figures(page, "₹400.00", 1)
    assert listed(page) == {"charlie-fifteenth"}


def test_future_dates_are_allowed(client, user_id):
    page = get_profile(client, **{"from": "2099-01-01", "to": "2099-12-31"})

    assert_figures(page, "₹0.00", 0)
    assert not page.by_class("auth-error")


def test_surrounding_spaces_are_stripped_from_dates(client, user_id):
    page = get_profile(client, **{"from": " 2026-12-01 ", "to": " 2026-12-15 "})

    assert_figures(page, "₹600.00", 2)


def test_unknown_query_parameters_are_ignored(client, user_id):
    page = get_profile(client, preset="month", sort="amount")

    assert_all_time(page)
    assert not page.by_class("auth-error")


def test_range_is_not_remembered_on_the_next_visit(client, user_id):
    get_profile(client, **{"from": "2026-12-15", "to": "2026-12-15"})

    page = get_profile(client)

    assert_all_time(page)


def test_category_breakdown_and_top_category_follow_the_range(client, user_id):
    page = get_profile(client, **{"from": "2026-12-01", "to": "2026-12-15"})

    assert category_order(page) == ["Bills", "Transport"]
    assert re.search(r"Top category:?\s*Bills", total_text(page))


def test_category_percentages_are_of_the_filtered_total(client):
    uid = new_user()
    add_expense(uid, 750, "Food", "2026-12-02", "in-food")
    add_expense(uid, 250, "Bills", "2026-12-03", "in-bills")
    add_expense(uid, 9000, "Shopping", "2026-10-01", "out-shopping")
    sign_in(client, uid)

    page = get_profile(client, **{"from": "2026-12-01", "to": "2026-12-31"})

    section = breakdown_text(page)
    assert re.search(r"\b75(\.0+)?\s?%", section), section
    assert re.search(r"\b25(\.0+)?\s?%", section), section


def test_account_header_is_unaffected_by_the_range(client, user_id):
    unfiltered = one(get_profile(client).by_class("profile-header")).text()

    filtered = one(get_profile(
        client, **{"from": "2099-01-01"}).by_class("profile-header")).text()

    assert filtered == unfiltered
    assert "Asha Rao" in filtered
    assert "asha@example.com" in filtered


def test_ten_newest_in_range_are_listed_and_totals_cover_all(client):
    uid = new_user()
    for day in range(1, 13):
        add_expense(uid, 100, "Food", f"2026-11-{day:02d}", f"inside-{day:02d}")
    for day in range(1, 12):
        add_expense(uid, 5, "Other", f"2026-12-{day:02d}", f"newer-{day:02d}")
    sign_in(client, uid)

    page = get_profile(client, **{"from": "2026-11-01", "to": "2026-11-30"})

    assert_figures(page, "₹1,200.00", 12)
    recent = recent_text(page)
    assert set(re.findall(r"inside-\d\d", recent)) == {
        f"inside-{day:02d}" for day in range(3, 13)}
    assert "newer-" not in recent


@pytest.mark.parametrize("params", [
    {},
    {"from": "2000-01-01"},
    {"to": "2099-12-31"},
    {"from": "2000-01-01", "to": "2099-12-31"},
])
def test_another_users_expenses_never_appear(client, demo, params):
    other = new_user()
    sign_in(client, other)

    page = get_profile(client, **params)

    assert_figures(page, "₹0.00", 0)
    assert amounts(page.text()) == [0.0]


# ------------------------------------------------------------------ #
# Demo data (definition of done)                                      #
# ------------------------------------------------------------------ #

@pytest.mark.parametrize("url", ["/profile", "/profile?from=&to="])
def test_demo_all_time_figures(client, demo, url):
    response = client.get(url)

    assert response.status_code == 200
    assert_figures(parse(response), "₹5,790.00", 8)


def test_demo_first_week_figures_and_category_order(client, demo):
    page = get_profile(client, **{"from": f"{demo}-01", "to": f"{demo}-07"})

    assert_figures(page, "₹2,070.00", 3)
    assert category_order(page) == ["Bills", "Food", "Transport"]
    section = breakdown_text(page)
    assert sum(amounts(section)) == pytest.approx(2070.00)


def test_demo_tenth_to_eighteenth_figures(client, demo):
    page = get_profile(client, **{"from": f"{demo}-10", "to": f"{demo}-18"})

    assert_figures(page, "₹3,150.00", 3)
    assert sum(amounts(breakdown_text(page))) == pytest.approx(3150.00)


# ------------------------------------------------------------------ #
# Filter form, range text and empty state                             #
# ------------------------------------------------------------------ #

def test_filter_form_submits_by_get_to_profile(client, user_id):
    page = get_profile(client)

    form = one(page.by_class("profile-filter"))
    assert form.tag == "form"
    assert form.attrs.get("method", "").lower() == "get"
    assert form.attrs.get("action") == "/profile"


@pytest.mark.parametrize("name,label", [("from", "From"), ("to", "To")])
def test_filter_field_is_a_labelled_optional_date_input(client, user_id, name, label):
    page = get_profile(client)

    form = one(page.by_class("profile-filter"))
    control = field(form, name)
    assert control.attrs.get("type") == "date"
    assert control.has_class("form-input")
    assert "required" not in control.attrs
    assert control.attrs.get("id")
    matching = [n for n in form.by_tag("label")
                if n.attrs.get("for") == control.attrs["id"]]
    assert one(matching).text() == label


def test_filter_form_has_a_primary_apply_button(client, user_id):
    form = one(get_profile(client).by_class("profile-filter"))

    buttons = [n for n in form.iter()
               if n.has_class("btn-primary")
               and (n.text() == "Apply" or n.attrs.get("value") == "Apply")]
    assert len(buttons) == 1


def test_filter_form_sits_between_header_and_total(client, user_id):
    nodes = list(get_profile(client).iter())

    def position(name):
        return nodes.index(one([n for n in nodes if n.has_class(name)]))

    assert (position("profile-header") < position("profile-filter")
            < position("profile-total"))


def test_filter_fields_stay_filled_after_applying(client, user_id):
    page = get_profile(client, **{"from": "2026-12-01", "to": "2026-12-15"})

    assert field_value(page, "from") == "2026-12-01"
    assert field_value(page, "to") == "2026-12-15"


@pytest.mark.parametrize("params", [
    {"from": "2026-12-01"},
    {"to": "2026-12-15"},
    {"from": "2026-12-01", "to": "2026-12-15"},
    {"from": "abc"},
])
def test_clear_link_returns_to_all_time_view_when_range_submitted(client, user_id, params):
    page = get_profile(client, **params)

    clear = one(links(page, "Clear"))
    assert clear.attrs.get("href") == "/profile"
    assert clear.has_class("btn-ghost")


@pytest.mark.parametrize("url", ["/profile", "/profile?from=&to="])
def test_clear_link_is_hidden_without_a_submitted_range(client, user_id, url):
    page = parse(client.get(url))

    assert links(page, "Clear") == []


@pytest.mark.parametrize("params,expected", [
    ({"from": "2026-12-01", "to": "2026-12-15"}, "01 Dec 2026 to 15 Dec 2026"),
    ({"from": "2026-12-01"}, "From 01 Dec 2026"),
    ({"to": "2026-12-15"}, "Up to 15 Dec 2026"),
])
def test_range_text_is_shown_with_the_total(client, user_id, params, expected):
    page = get_profile(client, **params)

    assert expected in total_text(page)


@pytest.mark.parametrize("params", [
    {"from": "2099-01-01", "to": "2099-01-31"},
    {"from": "2099-01-01"},
    {"to": "2000-01-01"},
])
def test_empty_range_shows_zero_figures_and_range_message(client, user_id, params):
    page = get_profile(client, **params)

    assert_figures(page, "₹0.00", 0)
    assert re.search(r"\b0 expenses\b", total_text(page))
    assert re.search(r"Top category:?\s*—", total_text(page))
    assert EMPTY_RANGE_MESSAGE in page.text()
    assert NO_EXPENSES_MESSAGE not in page.text()
    assert page.by_class("profile-filter")


def test_user_without_expenses_and_no_filter_sees_the_original_empty_text(client):
    sign_in(client, new_user())

    page = get_profile(client)

    assert NO_EXPENSES_MESSAGE in page.text()
    assert EMPTY_RANGE_MESSAGE not in page.text()


def test_invalid_filter_with_no_expenses_keeps_the_original_empty_text(client):
    sign_in(client, new_user())

    page = get_profile(client, **{"from": "abc"})

    assert NO_EXPENSES_MESSAGE in page.text()
    assert EMPTY_RANGE_MESSAGE not in page.text()


# ------------------------------------------------------------------ #
# Validation                                                          #
# ------------------------------------------------------------------ #

def assert_error(page, message):
    error = one(page.by_class("auth-error"))
    assert error.text() == message
    assert error.attrs.get("role") == "alert"
    nodes = list(page.iter())
    assert nodes.index(error) < nodes.index(one(page.by_class("profile-filter")))


@pytest.mark.parametrize("name", ["from", "to"])
@pytest.mark.parametrize("value", [
    "abc",
    "2026-02-30",
    "20261201",
    "2026-13-01",
    "2026-12-1",
    "01-12-2026",
    "2026-W49-2",
    "2026-12-01T00:00",
])
def test_invalid_date_shows_error_with_all_time_figures(client, user_id, name, value):
    page = get_profile(client, **{name: value})

    assert_error(page, INVALID_MESSAGE)
    assert_all_time(page)
    assert field_value(page, name) == ""


@pytest.mark.parametrize("bad,good,good_value", [
    ("from", "to", "2026-12-01"),
    ("to", "from", "2026-12-15"),
])
def test_one_invalid_date_applies_no_filter_and_refills_the_valid_one(
        client, user_id, bad, good, good_value):
    page = get_profile(client, **{bad: "abc", good: good_value})

    assert_error(page, INVALID_MESSAGE)
    assert_all_time(page)
    assert field_value(page, bad) == ""
    assert field_value(page, good) == good_value


def test_from_after_to_shows_order_error_with_all_time_figures(client, user_id):
    page = get_profile(client, **{"from": "2026-12-15", "to": "2026-12-01"})

    assert_error(page, ORDER_MESSAGE)
    assert_all_time(page)
    assert field_value(page, "from") == "2026-12-15"
    assert field_value(page, "to") == "2026-12-01"


def test_submitted_markup_is_not_reflected_unescaped(client, user_id):
    response = client.get(
        "/profile", query_string={"from": '"><script>alert(1)</script>'})

    assert response.status_code == 200
    assert "<script>alert(1)" not in response.get_data(as_text=True)


# ------------------------------------------------------------------ #
# Database errors                                                     #
# ------------------------------------------------------------------ #

def break_expense_queries():
    """Make every expense query raise sqlite3.OperationalError."""
    conn = get_db()
    try:
        with conn:
            conn.execute("DROP TABLE expenses")
    finally:
        conn.close()


@pytest.mark.parametrize("params", [
    {"from": "2026-12-01", "to": "2026-12-15"},
    {"from": "2026-12-01"},
    {"to": "2026-12-15"},
])
def test_database_error_try_again_link_keeps_the_range(client, user_id, params):
    break_expense_queries()

    response = client.get("/profile", query_string=params)

    assert response.status_code == 500
    link = one(links(parse(response), "Try again"))
    url = urlsplit(link.attrs["href"])
    assert url.path == "/profile"
    query = {k: v[0] for k, v in parse_qs(url.query).items() if v[0]}
    assert query == params


def test_database_error_state_has_no_filter_form(client, user_id):
    break_expense_queries()

    response = client.get("/profile?from=2026-12-01")

    assert response.status_code == 500
    assert parse(response).by_class("profile-filter") == []


# ------------------------------------------------------------------ #
# Data layer                                                          #
# ------------------------------------------------------------------ #

@pytest.fixture
def two_users(user_id):
    other = new_user("Ben", "ben@example.com")
    add_expense(other, 5000, "Shopping", "2026-12-10", "someone-else")
    return user_id


@pytest.mark.parametrize("bounds,total,count", [
    ({}, 1500, 4),
    ({"date_from": None, "date_to": None}, 1500, 4),
    ({"date_from": "2026-12-01"}, 1400, 3),
    ({"date_to": "2026-12-15"}, 700, 3),
    ({"date_from": "2026-12-01", "date_to": "2026-12-15"}, 600, 2),
    ({"date_from": "2099-01-01"}, 0, 0),
])
def test_expense_summary_respects_bounds_and_user(two_users, bounds, total, count):
    summary = get_expense_summary(two_users, **bounds)

    assert summary["total"] == total
    assert summary["count"] == count


@pytest.mark.parametrize("bounds,expected", [
    ({}, [("Health", 800), ("Bills", 400), ("Transport", 200), ("Food", 100)]),
    ({"date_from": "2026-12-15"}, [("Health", 800), ("Bills", 400)]),
    ({"date_to": "2026-12-01"}, [("Transport", 200), ("Food", 100)]),
    ({"date_from": "2026-12-01", "date_to": "2026-12-15"},
     [("Bills", 400), ("Transport", 200)]),
    ({"date_from": "2099-01-01"}, []),
])
def test_category_totals_respect_bounds_and_user(two_users, bounds, expected):
    rows = get_category_totals(two_users, **bounds)

    assert [(r["category"], r["total"]) for r in rows] == expected


@pytest.mark.parametrize("bounds,expected", [
    ({}, ["delta-sixteenth", "charlie-fifteenth", "bravo-first", "alpha-november"]),
    ({"date_from": "2026-12-15"}, ["delta-sixteenth", "charlie-fifteenth"]),
    ({"date_to": "2026-12-01"}, ["bravo-first", "alpha-november"]),
    ({"date_from": "2026-12-01", "date_to": "2026-12-15"},
     ["charlie-fifteenth", "bravo-first"]),
    ({"date_from": "2099-01-01"}, []),
])
def test_recent_expenses_respect_bounds_and_user(two_users, bounds, expected):
    rows = get_recent_expenses(two_users, **bounds)

    assert [r["description"] for r in rows] == expected


def test_recent_expenses_applies_the_range_before_the_limit(two_users):
    rows = get_recent_expenses(two_users, limit=2, date_to="2026-12-01")

    assert [r["description"] for r in rows] == ["bravo-first", "alpha-november"]


# ------------------------------------------------------------------ #
# Placeholders                                                        #
# ------------------------------------------------------------------ #

@pytest.mark.parametrize("url", [
    "/expenses/add",
    "/expenses/1/edit",
    "/expenses/1/delete",
])
def test_later_step_routes_are_still_placeholders(client, url):
    response = client.get(url)

    assert response.status_code == 200
    assert "coming in Step" in response.get_data(as_text=True)
