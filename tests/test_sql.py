import duckdb
import pytest

from shopmetrics import build

MIN = 60 * 1000
DAY = 24 * 60 * MIN
MON = 1430697600000  # Monday 4 May 2015, 00:00 UTC


def make_con(rows):
    con = build.connect()
    con.execute(
        "CREATE TABLE raw_events (timestamp BIGINT, visitorid BIGINT, event VARCHAR, "
        "itemid BIGINT, transactionid BIGINT)"
    )
    con.executemany("INSERT INTO raw_events VALUES (?, ?, ?, ?, ?)", rows)
    return build.build(con)


@pytest.fixture
def con():
    rows = [
        # visitor 1: one session that goes view, cart, purchase
        (MON + 0 * MIN, 1, "view", 10, None),
        (MON + 5 * MIN, 1, "addtocart", 10, None),
        (MON + 9 * MIN, 1, "transaction", 10, 500),
        (MON + 9 * MIN, 1, "transaction", 10, 500),      # exact duplicate row
        # visitor 1 again 31 minutes later: a new session, view only
        (MON + 40 * MIN, 1, "view", 11, None),
        # visitor 2: view, then a view 29 minutes later (same session), then next week
        (MON + 1 * DAY, 2, "view", 10, None),
        (MON + 1 * DAY + 29 * MIN, 2, "view", 12, None),
        (MON + 8 * DAY, 2, "view", 12, None),
        # visitor 3: cart before any view, no purchase
        (MON + 2 * DAY, 3, "addtocart", 13, None),
        (MON + 2 * DAY + MIN, 3, "view", 13, None),
        # visitor 4: first seen in week 2
        (MON + 9 * DAY, 4, "view", 10, None),
        # padding so that weeks 1 and 2 are complete and week 3 is partial
        (MON + 15 * DAY, 5, "view", 10, None),
    ]
    return make_con(rows)


def test_duplicates_dropped(con):
    assert con.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 11


def test_sessions_split_on_30_minute_gap(con):
    got = dict(con.execute("SELECT visitor_id, COUNT(*) FROM sessions GROUP BY 1").fetchall())
    assert got == {1: 2, 2: 2, 3: 1, 4: 1, 5: 1}


def test_funnel_counts_ordered_steps(con):
    got = dict(con.execute("SELECT step, sessions FROM funnel").fetchall())
    assert got == {"session": 7, "product view": 7 - 0, "add to cart": 1, "purchase": 1}
    exc = con.execute("SELECT * FROM funnel_exceptions").fetchone()
    assert exc == (1, 0, 1)


def test_weekly_metrics_flag_partial_week(con):
    rows = con.execute("SELECT week::VARCHAR, complete, active_visitors FROM weekly_metrics ORDER BY 1").fetchall()
    assert rows == [("2015-05-04", True, 3), ("2015-05-11", True, 2), ("2015-05-18", False, 1)]


def test_retention(con):
    rows = con.execute(
        "SELECT cohort_week::VARCHAR, bought_in_first_week, week_no, cohort_size, active "
        "FROM retention ORDER BY 1, 2, 3"
    ).fetchall()
    assert rows == [
        ("2015-05-04", False, 0, 2, 2),
        ("2015-05-04", False, 1, 2, 1),
        ("2015-05-04", True, 0, 1, 1),
        ("2015-05-11", False, 0, 1, 1),
    ]
    curve = con.execute(
        "SELECT week_no, visitors, active FROM retention_curve "
        "WHERE NOT bought_in_first_week ORDER BY 1"
    ).fetchall()
    # week 1 uses only the first cohort, the second has no later complete week
    assert curve == [(0, 3, 3), (1, 2, 1)]


def test_experiment_units(con):
    from datetime import datetime
    build.run_sql(con, "experiment_units", {
        "pre_start": datetime(2015, 5, 4), "test_start": datetime(2015, 5, 11),
        "test_end": datetime(2015, 5, 18)})
    rows = con.execute(
        "SELECT visitor_id, y_views, x_views, seen_before FROM experiment_units ORDER BY 1"
    ).fetchall()
    assert rows == [(2, 1, 2, 1), (4, 1, 0, 0)]


def test_weekly_alert_needs_four_weeks_and_fires_on_a_jump():
    rows = []
    visitor = 1000
    # six complete weeks plus padding; week 6 has three times the visitors
    for week, n in enumerate([20, 20, 20, 20, 20, 60, 5]):
        for k in range(n):
            visitor += 1
            rows.append((MON + week * 7 * DAY + k * MIN, visitor, "view", 10, None))
    rows.append((MON - 7 * DAY, 1, "view", 10, None))          # so that the first week is complete
    rows.append((MON + 7 * 7 * DAY + DAY, 2, "view", 10, None))  # so that the last full week is complete
    c = make_con(rows)
    alert = c.execute("SELECT active_visitors, baseline_visitors, alert FROM weekly_alert ORDER BY week").fetchall()
    by_visitors = {a: (b, flag) for a, b, flag in alert}
    assert by_visitors[60] == (20.0, True)
    assert sum(flag for _, _, flag in alert[:4]) == 0      # fewer than four weeks of history


def test_anomaly_split_marks_new_and_returning_visitors():
    rows = [
        (MON, 1, "view", 10, None),                 # visitor 1, first week
        (MON + 7 * DAY, 1, "view", 11, None),       # visitor 1 again, second week
        (MON + 7 * DAY, 2, "view", 12, None),       # visitor 2, new in the second week
        (MON + 12 * DAY, 2, "view", 12, None),      # a Saturday
    ]
    c = make_con(rows)
    build.run_sql(c, "anomaly", {"base_start": "2015-05-04", "base_end": "2015-05-10",
                                 "peak_start": "2015-05-11", "peak_end": "2015-05-17"})
    got = dict(c.execute("SELECT visitor_type, COUNT(*) FROM anomaly_sessions WHERE period = 'peak' GROUP BY 1").fetchall())
    assert got == {"seen in an earlier week": 1, "new this week": 2}
    assert c.execute("SELECT COUNT(*) FROM anomaly_sessions WHERE day_type = 'weekend'").fetchone()[0] == 1


def test_find_peak_returns_the_run_of_high_weeks():
    import pandas as pd
    from anomaly import find_peak
    weeks = pd.date_range("2015-05-04", periods=8, freq="7D")
    alerts = pd.DataFrame({"week": weeks, "active_visitors": [100, 100, 100, 100, 130, 125, 100, 100],
                           "baseline_visitors": [None, 100, 100, 100, 100, 107.5, 113.75, 113.75],
                           "change_from_baseline": [None, 0, 0, 0, 0.30, 0.16, -0.12, -0.12],
                           "alert": [False, False, False, False, True, True, False, False]})
    assert find_peak(alerts) == (weeks[0], weeks[4], weeks[5])
