"""
Figures for the Deadzone object-pooling study.

Usage:
    python figures.py <results_dir> <analysis_out_dir>

Reads per_run.csv produced by analyze.py and the raw captures for the
example frame-time traces. Writes PNG figures into <analysis_out_dir>.
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from analyze import load_capture

MODES = ["Spawn", "Control", "Pool"]
COLORS = {"Spawn": "#2a78d6", "Control": "#eb6834", "Pool": "#1baf7a"}
MARKERS = {"Spawn": "o", "Control": "s", "Pool": "^"}
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e4e3df"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9,
    "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2,
    "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
    "legend.frameon": False, "savefig.dpi": 300,
})


def ci95(x):
    from scipy import stats
    x = np.asarray(x, float)
    return stats.t.ppf(0.975, len(x) - 1) * x.std(ddof=1) / np.sqrt(len(x))


def peaks_figure(df, out):
    waves = sorted(df.wave.unique())
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.1), sharey=True)
    panels = [("activation_peak_ft", "(a) Wave appears"),
              ("deactivation_peak_ft", "(b) Wave disappears")]
    for ax, (metric, title) in zip(axes, panels):
        for mode in MODES:
            g = df[df["mode"] == mode].groupby("wave")[metric]
            m, e = g.mean().reindex(waves), g.apply(ci95).reindex(waves)
            ax.errorbar(waves, m, yerr=e, color=COLORS[mode], marker=MARKERS[mode],
                        ms=5, lw=2, capsize=3, label=mode)
            dy = {"Control": 6, "Spawn": -6}.get(mode, 0) if metric == "activation_peak_ft" else 0
            ax.annotate(mode, (waves[-1], m.iloc[-1]), xytext=(6, dy),
                        textcoords="offset points", va="center", color=INK2, fontsize=8)
        ax.axhline(33.3, color=INK2, lw=0.8, ls=":", label="33.3 ms (30 FPS)")
        ax.set_title(title, loc="left", color=INK, fontsize=9)
        ax.set_xticks(waves)
        ax.set_xlabel("Wave size (enemies)")
        ax.set_xlim(10, 235)
    axes[0].set_ylabel("Slowest frame in phase (ms)")
    axes[0].legend(loc="upper left", fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(out, "fig1_phase_peaks.png"))
    plt.close(fig)


def traces_figure(df, results_dir, out, wave=200):
    fig, axes = plt.subplots(3, 1, figsize=(7.2, 4.8), sharex=True, sharey=True)
    for ax, mode in zip(axes, MODES):
        g = df[(df["mode"] == mode) & (df.wave == wave)]
        med = g.activation_peak_ft.median()
        run = int(g.iloc[(g.activation_peak_ft - med).abs().argsort().iloc[0]].run)
        col, events, _ = load_capture(os.path.join(results_dir, f"{mode}_{wave}", f"run{run}.csv"))
        ft = col("FrameTime")
        t = np.concatenate([[0], np.cumsum(ft[:-1]) / 1000])
        ax.plot(t, ft, color=COLORS[mode], lw=1)
        gc_idx = next((k for k, e in events if e.startswith("GC")), None)
        if gc_idx is not None:
            ax.axvline(t[gc_idx], color=INK2, lw=0.8, ls="--")
            ax.text(t[gc_idx] + 0.15, 120, "forced GC", color=INK2, fontsize=7)
        ax.text(0.01, 0.82, f"{mode} (run {run})", transform=ax.transAxes,
                color=INK, fontsize=8)
        ax.set_ylabel("ms")
    axes[-1].set_xlabel("Time since capture start (s)")
    axes[0].set_title(f"Frame time of a representative run, wave of {wave} enemies",
                      loc="left", color=INK, fontsize=9)
    axes[0].set_ylim(0, 170)
    fig.tight_layout()
    fig.savefig(os.path.join(out, "fig2_traces_wave200.png"))
    plt.close(fig)


def gc_figure(df, out):
    waves = sorted(df.wave.unique())
    fig, ax = plt.subplots(figsize=(3.6, 2.8))
    for mode in MODES:
        g = df[df["mode"] == mode].groupby("wave")["gc_csv_ms"]
        ax.errorbar(waves, g.mean().reindex(waves), yerr=g.apply(ci95).reindex(waves),
                    color=COLORS[mode], marker=MARKERS[mode], ms=5, lw=2, capsize=3,
                    label=mode)
    ax.set_xticks(waves)
    ax.set_xlabel("Wave size (enemies)")
    ax.set_ylabel("Forced GC, game thread (ms)")
    ax.set_ylim(0, 1.2)
    ax.legend(loc="upper left", fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(out, "fig3_gc_time.png"))
    plt.close(fig)


if __name__ == "__main__":
    results_dir, out = sys.argv[1], sys.argv[2]
    df = pd.read_csv(os.path.join(out, "per_run.csv"))
    peaks_figure(df, out)
    traces_figure(df, results_dir, out)
    gc_figure(df, out)
    print("Figures written to", out)
