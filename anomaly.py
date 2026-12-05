"""Root cause of the July peak in weekly active visitors.

The weekly alert (sql/alert.sql) fires in the week of 6 July 2015, when active visitors are
23 percent above the four weeks before. Visitors stay high for three weeks. This script asks where the extra visitors came from and whether they mattered for orders.

    python anomaly.py data/events.csv

Writes results/anomaly.md, results/anomaly_*.csv and figures/anomaly.png.
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from shopmetrics import build

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
FIGURES = HERE / "figures"
ALERT_LEVEL = 0.15       # same level as sql/alert.sql
BASE_WEEKS = 4


def find_peak(alerts):
    """The first alert week, the four weeks before it, and the last week still above the alert level."""
    a = alerts.reset_index(drop=True)
    high = a.index[a.alert & (a.change_from_baseline > 0)]
    if len(high) == 0:
        return None
    i = int(high[0])
    level = (1 + ALERT_LEVEL) * a.baseline_visitors[i]
    j = i
    while j + 1 < len(a) and a.active_visitors[j + 1] > level:
        j += 1
    return a.week[i - BASE_WEEKS], a.week[i], a.week[j]


def analyse(con):
    weekly = con.execute("SELECT * FROM weekly_metrics ORDER BY week").df()
    weekly["week"] = pd.to_datetime(weekly.week)
    alerts = con.execute("SELECT * FROM weekly_alert ORDER BY week").df()
    alerts["week"] = pd.to_datetime(alerts.week)
    found = find_peak(alerts)
    if found is None:
        return None
    base_start, peak_start, peak_last = found
    params = {
        "base_start": str(base_start.date()),
        "base_end": str((peak_start - pd.Timedelta(days=1)).date()),
        "peak_start": str(peak_start.date()),
        "peak_end": str((peak_last + pd.Timedelta(days=6)).date()),
    }
    build.run_sql(con, "anomaly", params)
    tables = {name: con.execute(f"SELECT * FROM anomaly_{name}").df()
              for name in ("by_visitor_type", "by_day_type", "by_hour", "by_item", "daily")}
    in_base = weekly[(weekly.week >= base_start) & (weekly.week < peak_start)]
    in_peak = weekly[(weekly.week >= peak_start) & (weekly.week <= peak_last)]
    vt = tables["by_visitor_type"].set_index(["visitor_type", "period"])
    dt = tables["by_day_type"].set_index(["day_type", "period"])
    hours = tables["by_hour"].assign(ratio=lambda d: d.peak_per_week / d.before_per_week)
    quiet = hours.nsmallest(6, "before_per_week")
    items = tables["by_item"]
    total_gain = float(items.peak_per_week.sum() - items.before_per_week.sum())
    facts = {
        **params,
        "visitors_before": float(in_base.active_visitors.mean()),
        "visitors_peak": float(in_peak.active_visitors.mean()),
        "orders_before": float(in_base.orders.mean()),
        "orders_peak": float(in_peak.orders.mean()),
        "conversion_before": float(in_base.session_conversion.mean()),
        "conversion_peak": float(in_peak.session_conversion.mean()),
        "new_before": float(vt.loc[("new this week", "before"), "visitors_per_week"]),
        "new_peak": float(vt.loc[("new this week", "peak"), "visitors_per_week"]),
        "old_before": float(vt.loc[("seen in an earlier week", "before"), "visitors_per_week"]),
        "old_peak": float(vt.loc[("seen in an earlier week", "peak"), "visitors_per_week"]),
        "new_orders_before": float(vt.loc[("new this week", "before"), "orders_per_week"]),
        "new_orders_peak": float(vt.loc[("new this week", "peak"), "orders_per_week"]),
        "new_one_view_before": float(vt.loc[("new this week", "before"), "one_view_share"]),
        "new_one_view_peak": float(vt.loc[("new this week", "peak"), "one_view_share"]),
        "new_conversion_before": float(vt.loc[("new this week", "before"), "session_conversion"]),
        "new_conversion_peak": float(vt.loc[("new this week", "peak"), "session_conversion"]),
        "weekday_ratio": float(dt.loc[("weekday", "peak"), "visitors_per_day"] / dt.loc[("weekday", "before"), "visitors_per_day"]),
        "weekend_ratio": float(dt.loc[("weekend", "peak"), "visitors_per_day"] / dt.loc[("weekend", "before"), "visitors_per_day"]),
        "quiet_hours": sorted(int(h) for h in quiet.hour_utc),
        "quiet_hours_ratio": float(quiet.peak_per_week.sum() / quiet.before_per_week.sum()),
        "other_hours_ratio": float((hours.peak_per_week.sum() - quiet.peak_per_week.sum())
                                   / (hours.before_per_week.sum() - quiet.before_per_week.sum())),
        "sessions_gain_per_week": total_gain,
        "top100_items_share_of_gain": float(items[items.gain_rank <= 100].gain.sum() / total_gain),
        "items_with_views_peak": int((items.peak_per_week > 0).sum()),
    }
    return weekly, tables, facts


def chart(tables, facts, path):
    daily = tables["daily"].copy()
    daily["day"] = pd.to_datetime(daily.day)
    hours = tables["by_hour"]
    fig, ax = plt.subplots(1, 2, figsize=(10, 3.8))
    ax[0].plot(daily.day, daily.visitors / 1000, color="#4c72b0", lw=1.5)
    we = daily[daily.day_type == "weekend"]
    ax[0].scatter(we.day, we.visitors / 1000, color="#c44e52", s=14, zorder=3, label="Saturday or Sunday")
    ax[0].axvspan(pd.Timestamp(facts["peak_start"]), pd.Timestamp(facts["peak_end"]), color="#c44e52", alpha=0.08)
    ax[0].set_ylabel("active visitors per day, thousands")
    ax[0].set_ylim(0, None)
    ax[0].set_title("Daily visitors. Shaded: the peak weeks", fontsize=10)
    ax[0].legend(fontsize=8, frameon=False, loc="lower left")
    ax[0].tick_params(axis="x", labelrotation=30, labelsize=8)
    ax[1].plot(hours.hour_utc, hours.before_per_week / 1000, color="#8c8c8c", lw=1.5, label="4 weeks before")
    ax[1].plot(hours.hour_utc, hours.peak_per_week / 1000, color="#4c72b0", lw=1.8, label="peak weeks")
    ax[1].set_xlabel("hour of the day (UTC)")
    ax[1].set_ylabel("sessions per week, thousands")
    ax[1].set_ylim(0, None)
    ax[1].set_title("Sessions by hour of the day", fontsize=10)
    ax[1].legend(fontsize=8, frameon=False)
    for a in ax:
        a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=160)


def report(f):
    pct = lambda x, d=0: f"{100 * x:.{d}f}%"
    gain = f["visitors_peak"] - f["visitors_before"]
    new_gain = f["new_peak"] - f["new_before"]
    hours = f["quiet_hours"]
    return "\n".join([
        "# Root cause of the July peak in weekly visitors",
        "",
        f"Peak weeks: {f['peak_start']} to {f['peak_end']}. Compared with the four weeks before ({f['base_start']} to {f['base_end']}).",
        "",
        "| Step | Question | What the data says |",
        "|---|---|---|",
        f"| 1 | How big is it? | {f['visitors_peak']:,.0f} active visitors per week against {f['visitors_before']:,.0f} before, {pct(gain / f['visitors_before'])} more. |",
        f"| 2 | New or returning visitors? | New. Visitors seen for the first time that week rise from {f['new_before']:,.0f} to {f['new_peak']:,.0f} per week. That is {pct(new_gain / gain)} of the gain. Visitors seen in an earlier week go from {f['old_before']:,.0f} to {f['old_peak']:,.0f}. |",
        f"| 3 | Which days and hours? | Weekend days gain {pct(f['weekend_ratio'] - 1)}, weekdays {pct(f['weekday_ratio'] - 1)}. The six quietest hours of the day ({hours[0]}:00 to {hours[-1] + 1}:00 UTC) gain {pct(f['quiet_hours_ratio'] - 1)}, the other hours {pct(f['other_hours_ratio'] - 1)}. |",
        f"| 4 | A few products? | No. The 100 products with the largest gain explain {pct(f['top100_items_share_of_gain'])} of the extra sessions. The gain is spread over {f['items_with_views_peak']:,} products. |",
        f"| 5 | Did they buy? | Little. Orders go from {f['orders_before']:,.0f} to {f['orders_peak']:,.0f} per week ({pct(f['orders_peak'] / f['orders_before'] - 1)}). Among new visitors' sessions, {pct(f['new_one_view_peak'])} are a single product view ({pct(f['new_one_view_before'])} before), and their conversion is {pct(f['new_conversion_peak'], 2)} against {pct(f['new_conversion_before'], 2)} before. |",
        f"| 6 | What happened to the conversion rate? | Session conversion falls from {pct(f['conversion_before'], 2)} to {pct(f['conversion_peak'], 2)}. Orders did not fall. The rate fell because the number of sessions grew. |",
        "",
    ])


def main(path):
    con = build.build_from_csv(path)
    found = analyse(con)
    if found is None:
        sys.exit("No week is far enough above the weeks before it, so there is nothing to explain.")
    weekly, tables, facts = found
    RESULTS.mkdir(exist_ok=True)
    FIGURES.mkdir(exist_ok=True)
    for name in ("by_visitor_type", "by_day_type", "by_hour"):
        tables[name].to_csv(RESULTS / f"anomaly_{name}.csv", index=False)
    tables["by_item"].nsmallest(100, "gain_rank").to_csv(RESULTS / "anomaly_top_items.csv", index=False)
    (RESULTS / "anomaly.md").write_text(report(facts))
    chart(tables, facts, FIGURES / "anomaly.png")
    print(report(facts))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
