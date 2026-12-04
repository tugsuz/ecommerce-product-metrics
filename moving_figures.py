"""Moving figures for the README and the project page.

    python3 moving_figures.py

Reads results/retention.csv and results/capping_curve.csv, which run_all.py writes, and saves
figures/cohorts.gif and figures/capping.gif. Nothing is computed from the events here.
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.animation import FuncAnimation, PillowWriter
from matplotlib.colors import LinearSegmentedColormap

BLUE, ORANGE, GRAY, INK, INK2, GRID = "#257de0", "#f47230", "#a8a8a8", "#191919", "#666666", "#e7e7e7"
SEQ = LinearSegmentedColormap.from_list("blue", ["#cde2fb", "#9ac4f6", "#5ba0ee", "#257de0", "#1757ac", "#0f3a75"])
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": "#c2c2c2", "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.titlesize": 10.5, "axes.titleweight": "bold", "axes.titlelocation": "left"})
WEEKS = 12


def cohorts_gif():
    r = pd.read_csv("results/retention.csv")
    r = r[(r["bought_in_first_week"] == False) & (r["week_no"] >= 1) & (r["week_no"] <= WEEKS)]      # noqa: E712
    cohorts = sorted(r["cohort_week"].unique())
    ret = r.pivot(index="cohort_week", columns="week_no", values="retention").reindex(cohorts)
    act = r.pivot(index="cohort_week", columns="week_no", values="active").reindex(cohorts)
    size = r.drop_duplicates("cohort_week").set_index("cohort_week")["cohort_size"].reindex(cohorts)
    n = len(cohorts)
    fig, (a, b) = plt.subplots(1, 2, figsize=(9.2, 4.4), gridspec_kw={"width_ratios": [1.25, 1]})
    fig.subplots_adjust(left=0.10, right=0.985, top=0.78, bottom=0.13, wspace=0.2)
    fig.text(0.03, 0.935, "Few visitors come back: about 3% return the week after their first visit", fontsize=12.5, color=INK, weight="bold")
    sub = fig.text(0.03, 0.875, "", fontsize=9.5, color=INK2)
    a.set_title("Share of each weekly cohort that is active again")
    a.set_xlim(0.5, WEEKS + 0.5); a.set_ylim(n - 0.5, -0.5); a.set_xticks(range(1, WEEKS + 1)); a.set_xlabel("weeks after the first visit")
    a.set_yticks(range(0, n, 3)); a.set_yticklabels([pd.Timestamp(c).strftime("%d %b") for c in cohorts[::3]]); a.set_ylabel("first visit in the week of")
    for s in ("left", "bottom"):
        a.spines[s].set_visible(False)
    a.tick_params(length=0)
    cells = {}
    for i in range(n):
        for k in range(1, WEEKS + 1):
            if not np.isnan(ret.iloc[i][k]):
                cells[(i, k)] = a.add_patch(plt.Rectangle((k - 0.46, i - 0.44), 0.92, 0.88, color="none", lw=0))
    cb = fig.colorbar(plt.cm.ScalarMappable(norm=plt.Normalize(0, 5), cmap=SEQ), ax=a, fraction=0.035, pad=0.02)
    cb.set_label("% active", color=INK2); cb.outline.set_visible(False)
    b.set_title("Average over the cohorts seen so far")
    b.set_xlim(0.5, WEEKS + 0.5); b.set_ylim(0, 5); b.set_xticks(range(1, WEEKS + 1)); b.set_xlabel("weeks after the first visit")
    b.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%"); b.yaxis.grid(True, color=GRID); b.set_axisbelow(True)
    line, = b.plot([], [], color=BLUE, lw=2, marker="o", ms=5, mec="white", mew=1)
    lab = b.text(0, 0, "", color=INK, fontsize=10, weight="bold", va="bottom")
    frames = list(range(1, n)) + [n - 1] * 24                # calendar week t: cohort i has t - i weeks of history

    def draw(t):
        for (i, k), p in cells.items():
            p.set_color(SEQ(min(100 * ret.iloc[i][k], 5) / 5) if i + k <= t else "none")
        ks, ys = [], []
        for k in range(1, WEEKS + 1):
            rows = [i for i in range(n) if (i, k) in cells and i + k <= t]
            if rows:
                ks.append(k); ys.append(100 * act.iloc[rows][k].sum() / size.iloc[rows].sum())
        line.set_data(ks, ys)
        lab.set_position((1.25, ys[0] + 0.05)); lab.set_text(f"{ys[0]:.1f}%")
        sub.set_text(f"Visitors who did not buy in their first week. Data through the week of {pd.Timestamp(cohorts[t]):%d %B %Y}: "
                     f"{min(t, n)} cohorts, {int(size.iloc[:t].sum()):,} visitors.")
        return []

    FuncAnimation(fig, draw, frames=frames, blit=False).save("figures/cohorts.gif", writer=PillowWriter(fps=3), dpi=100)
    plt.close(fig)


def capping_gif():
    c = pd.read_csv("results/capping_curve.csv").sort_values("cap", ascending=False).reset_index(drop=True)
    chosen = 33
    fig, a = plt.subplots(figsize=(9.2, 4.0))
    fig.subplots_adjust(left=0.07, right=0.62, top=0.78, bottom=0.15)
    fig.text(0.07, 0.93, "Capping heavy users lets the same test detect a much smaller lift", fontsize=12.5, color=INK, weight="bold")
    fig.text(0.07, 0.87, "A/A test on 287,442 visitors. Metric: product views per visitor. Views above the cap count as the cap.", fontsize=9.5, color=INK2)
    a.set_xscale("log"); a.set_xlim(1500, 2.6); a.set_ylim(0, 4.8)
    a.set_xticks([1000, 300, 100, 33, 10, 3]); a.set_xticklabels(["1,000", "300", "100", "33", "10", "3"]); a.minorticks_off()
    a.set_xlabel("cap on views per visitor (lower is a tighter cap)"); a.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    a.set_ylabel("smallest detectable lift"); a.yaxis.grid(True, color=GRID); a.set_axisbelow(True)
    a.plot(c["cap"], 100 * c["detectable_lift"], color="#d0d0d0", lw=1.5)
    line, = a.plot([], [], color=BLUE, lw=2.2)
    dot, = a.plot([], [], color=BLUE, marker="o", ms=9, mec="white", mew=1.5, ls="")
    a.axvline(chosen, color=INK2, lw=1, ls=(0, (2, 2))); a.text(chosen * 0.93, 4.5, "cap used in the project:\nthe 99.9% quantile", fontsize=8.5, color=INK2, va="top")
    big = fig.text(0.81, 0.60, "", fontsize=54, color=INK, weight="bold", ha="center", va="center")
    fig.text(0.81, 0.42, "smallest detectable lift\nat 80% power", fontsize=10, color=INK2, ha="center", va="center")
    cap_t = fig.text(0.81, 0.80, "", fontsize=11, color=INK, ha="center")
    cost = fig.text(0.81, 0.22, "", fontsize=9.5, color=INK2, ha="center", va="center")
    stop = int(np.where(c["cap"] == chosen)[0][0])
    frames = [0] * 8 + list(range(len(c)))[:stop + 1] + [stop] * 16 + list(range(stop + 1, len(c))) + [len(c) - 1] * 12

    def draw(i):
        line.set_data(c["cap"][:i + 1], 100 * c["detectable_lift"][:i + 1])
        dot.set_data([c["cap"][i]], [100 * c["detectable_lift"][i]])
        big.set_text(f"{100 * c['detectable_lift'][i]:.1f}%")
        cap_t.set_text("no cap" if i == 0 else f"cap at {int(c['cap'][i]):,} views")
        cost.set_text("" if i == 0 else f"{int(c['visitors_above_cap'][i]):,} visitors are capped,\n{100 * c['share_of_views_cut'][i]:.1f}% of all views are cut")
        return []

    FuncAnimation(fig, draw, frames=frames, blit=False).save("figures/capping.gif", writer=PillowWriter(fps=5), dpi=100)
    plt.close(fig)


if __name__ == "__main__":
    cohorts_gif()
    capping_gif()
    print("wrote figures/cohorts.gif and figures/capping.gif")
