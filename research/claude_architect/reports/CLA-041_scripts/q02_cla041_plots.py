#!/usr/bin/env python3
"""CLA-041 plots from the CSVs written by q01_cla041_tables.py.

UNTESTED and never rendered. After the first run, open each PNG and check for
label collisions before using it. Static PNGs, light surface.

Palette: categorical slots 1-3 of the default chart palette (blue, orange,
aqua), assigned in fixed order to a fixed entity (the de-vig map), never to
rank. Aqua is under 3:1 on white, so every series is also direct-labelled and
the CSV beside each PNG is the table view.

  python3 q02_cla041_plots.py [--out ./out]
Writes: plot_D_reliability.png, plot_L_ladder_gap.png, plot_P2_median_move.png
"""
import argparse
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
SERIES = {"proportional": "#257de0", "additive": "#f47230", "main-line model": "#00b894"}
STATS = ["player_points", "player_rebounds", "player_assists", "player_threes"]


def style(ax, title, xlabel, ylabel):
    ax.set_title(title, loc="left", color=INK, fontsize=11)
    ax.set_xlabel(xlabel, color=INK2, fontsize=9)
    ax.set_ylabel(ylabel, color=INK2, fontsize=9)
    ax.grid(True, color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    ax.tick_params(colors=INK2, labelsize=8)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(AXIS)


def plot_reliability(out):
    """Hit rate against predicted probability, 85-98c bands, one panel per stat."""
    d = pd.read_csv(os.path.join(out, "D_player_floor_calibration.csv"))
    fig, axes = plt.subplots(1, 4, figsize=(14, 3.8), sharex=True, sharey=True)
    cols = {"proportional": "p_prop", "additive": "p_add", "main-line model": "p_main"}
    for ax, stat in zip(axes, STATS):
        g = d[d["market"] == stat].sort_values("band")
        ax.plot([0.80, 1.0], [0.80, 1.0], color=AXIS, linewidth=1, linestyle="--")
        for name, col in cols.items():
            ax.plot(g[col], g["hit"], color=SERIES[name], linewidth=2, marker="o", markersize=6, label=name)
            if len(g):
                ax.annotate(name, (g[col].iloc[-1], g["hit"].iloc[-1]), xytext=(4, 0),
                            textcoords="offset points", color=INK2, fontsize=7, va="center")
        style(ax, stat.replace("player_", ""), "predicted", "hit rate" if ax is axes[0] else "")
        ax.set_xlim(0.80, 1.0)
        ax.set_ylim(0.70, 1.0)
    axes[0].legend(frameon=False, fontsize=8, labelcolor=INK2, loc="lower right")
    fig.suptitle("Alt player floors at close: hit rate vs predicted, by de-vig map (dashed = calibrated)",
                 x=0.01, ha="left", color=INK, fontsize=12)
    fig.tight_layout()
    fig.savefig(os.path.join(out, "plot_D_reliability.png"), dpi=160, facecolor="#ffffff")


def plot_ladder_gap(out):
    """Mean alt-rung minus main-line floor probability, by band; one panel per stat, pooled over books."""
    d = pd.read_csv(os.path.join(out, "L_ladder_gap.csv"))
    d["w"] = d["rungs"]
    fig, axes = plt.subplots(1, 4, figsize=(14, 3.6), sharey=True)
    for ax, stat in zip(axes, STATS):
        g = d[d["market"] == stat]
        agg = g.groupby("band").apply(lambda x: (x["ladder_gap_prop"] * x["w"]).sum() / x["w"].sum())
        ax.bar(range(len(agg)), agg.values * 100, width=0.55, color=SERIES["proportional"])
        ax.axhline(0, color=AXIS, linewidth=1)
        ax.set_xticks(range(len(agg)))
        ax.set_xticklabels(agg.index, rotation=0)
        style(ax, stat.replace("player_", ""), "alt-rung no-vig band",
              "alt rung minus main-line model, pp" if ax is axes[0] else "")
    fig.suptitle("Ladder gap: positive = the alt rung is priced richer than the main line implies",
                 x=0.01, ha="left", color=INK, fontsize=12)
    fig.tight_layout()
    fig.savefig(os.path.join(out, "plot_L_ladder_gap.png"), dpi=160, facecolor="#ffffff")


def plot_median_move(out):
    """Mean absolute consensus-median move, first snapshot to close, by lead time."""
    d = pd.read_csv(os.path.join(out, "P2_median_move_open_close.csv"))
    order = ["18h+", "7-18h", "<7h"]
    fig, axes = plt.subplots(1, 4, figsize=(14, 3.4), sharey=False)
    for ax, stat in zip(axes, STATS):
        g = d[d["market"] == stat].set_index("lead_bucket").reindex(order)
        ax.bar(range(3), g["mean_abs_move"], width=0.55, color=SERIES["proportional"])
        for i, (v, n) in enumerate(zip(g["mean_abs_move"], g["n"])):
            if pd.notna(v):
                ax.annotate(f"n={int(n)}", (i, v), xytext=(0, 3), textcoords="offset points",
                            ha="center", color=INK2, fontsize=7)
        ax.set_xticks(range(3))
        ax.set_xticklabels(order)
        style(ax, stat.replace("player_", ""), "lead time of first snapshot",
              "mean |move| in stat units" if ax is axes[0] else "")
        ax.set_ylim(bottom=0)
    fig.suptitle("Main-prop consensus median: movement from first snapshot to close",
                 x=0.01, ha="left", color=INK, fontsize=12)
    fig.tight_layout()
    fig.savefig(os.path.join(out, "plot_P2_median_move.png"), dpi=160, facecolor="#ffffff")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(HERE, "out"))
    args = ap.parse_args()
    for fn in (plot_median_move, plot_ladder_gap, plot_reliability):
        try:
            fn(args.out)
            print("wrote", fn.__name__)
        except FileNotFoundError as e:
            print("skipped", fn.__name__, "-", e)


if __name__ == "__main__":
    main()
