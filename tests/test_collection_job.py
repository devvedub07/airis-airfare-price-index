from datetime import date, timedelta

import pytest

from backend.jobs import collect
from backend.jobs.daily import exit_code
from backend.sources.verify import date_in_text


def test_rotation_is_deterministic_and_covers_the_whole_design():
    cells = collect.all_cells()
    day0 = date(2026, 9, 1)
    assert collect.plan_cells(day0, 6) == collect.plan_cells(day0, 6)
    seen = []
    for i in range(len(cells) // 6 + 1):
        seen += collect.plan_cells(day0 + timedelta(days=i), 6)
    assert set(seen) == set(cells)


def test_budget_is_respected_and_never_exceeds_the_design():
    assert len(collect.plan_cells(date(2026, 9, 1), 6)) == 6
    assert len(collect.plan_cells(date(2026, 9, 1), 10_000)) == len(collect.all_cells())
    assert collect.plan_cells(date(2026, 9, 1), 0) == []


def test_exit_code_separates_expected_walls_from_real_failures():
    ok = {"appended": 3, "sources": {"AKASA": {"health": {"AVAILABLE": 3}}}}
    walled = {"appended": 0, "sources": {"INDIGO": {"health": {"BLOCKED": 1}}}}
    broken = {"appended": 0, "sources": {"AKASA": {"health": {"PARSING_ERROR": 2}}}}
    assert exit_code(ok) == 0
    assert exit_code(walled) == 0
    assert exit_code(broken) == 3


@pytest.mark.parametrize("text", [
    "Fri, 09 Oct", "9 Oct 2026", "09 October", "Oct 9", "2026-10-09", "09-10-2026",
])
def test_date_verification_accepts_common_spellings(text):
    assert date_in_text(f"<span>{text}</span>", "", date(2026, 10, 9))


def test_date_verification_reads_the_url_too():
    assert date_in_text("", "https://x/search?dep=2026-10-09&adt=1", date(2026, 10, 9))


def test_a_page_left_on_another_date_is_not_verified():
    assert not date_in_text("<span>Wed, 23 Sep</span>", "https://x/search", date(2026, 10, 9))


def test_a_day_number_inside_a_bigger_number_does_not_match():
    assert not date_in_text("fare 12099 INR", "", date(2026, 10, 9))


def test_unverified_quotes_are_logged_flagged_and_kept_out_of_the_index(tmp_path, monkeypatch):
    from backend.sources.types import RawQuote
    q = RawQuote(route_code="DEL-BOM", collection_date=date(2026, 9, 23),
                 departure_date=date(2026, 9, 30), booking_window="W07", days_ahead=7,
                 source_code="AKASA", source_kind="AIRLINE", fare=5400.0, airline="Akasa Air",
                 source_type="WEB", meta={"date_verified": False})
    row = collect.quote_row(q, "AVAILABLE")
    assert row["date_verified"] is False
    import pandas as pd
    from backend.cleaning import clean
    out = clean(pd.DataFrame([row]))
    assert out.iloc[0]["reject_reason"] == "window_unverified"
