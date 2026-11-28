"""
Analysis of Unreal Engine CSV Profiler captures for the Deadzone object-pooling study.

Usage:
    python analyze.py <results_dir> <output_dir>

<results_dir> contains folders named <Mode>_<Wave> (e.g. Pool_200), each with
run<N>.csv (CSV Profiler capture) and run<N>.log (game log with LogGarbage output).

Outputs:
    per_run.csv   - one row of metrics per run
    summary.csv   - mean, SD and 95% CI per condition
    tests.csv     - pairwise comparisons (Welch t-test and Mann-Whitney U)
    slopes.csv    - cost per enemy (linear fit of phase peaks against wave size)
    drift_check.csv - Spearman correlation of activation peak with repetition number
"""
import csv
import glob
import os
import re
import sys

import numpy as np
import pandas as pd
from scipy import stats

HITCH_MS = 33.3          # frame slower than 30 FPS
BIG_HITCH_MS = 50.0      # frame slower than 20 FPS
SPIKE_WINDOW = (-2, 6)   # frames around a phase change searched for the peak


def load_capture(path):
    """Read a CSV Profiler file. The full header is the second-to-last row."""
    with open(path, encoding="utf-8", errors="replace") as fh:
        rows = list(csv.reader(fh))
    header = rows[-2]
    data = rows[1:-2]
    meta_row = rows[-1]
    meta = {meta_row[i].strip("[]"): meta_row[i + 1]
            for i in range(0, len(meta_row) - 1, 2)}

    def col(name):
        if name not in header:
            return np.full(len(data), np.nan)
        i = header.index(name)
        return np.array([float(r[i]) if i < len(r) and r[i] != "" else 0.0
                         for r in data])

    events = [(k, r[0]) for k, r in enumerate(data) if r and r[0].strip()]
    return col, events, meta


def gc_from_log(path):
    """GC timings reported by LogGarbage after the CSV capture started."""
    if not os.path.exists(path):
        return np.nan, np.nan, np.nan
    text = open(path, encoding="utf-8", errors="replace").read()
    start = text.find("Capture Starting")
    stop = text.find("Capture Ending")
    seg = text[start:stop] if start >= 0 else ""
    reach = re.findall(r"([\d.]+) ms for GC - ", seg)
    purge = re.findall(r"GC purged (\d+) objects .*? in ([\d.]+)ms", seg)
    reach_ms = float(reach[-1]) if reach else np.nan
    purged = int(purge[-1][0]) if purge else np.nan
    purge_ms = float(purge[-1][1]) if purge else np.nan
    return reach_ms, purged, purge_ms


def peak(ft, idx):
    if idx is None:
        return np.nan
    lo = max(0, idx + SPIKE_WINDOW[0])
    hi = min(len(ft), idx + SPIKE_WINDOW[1])
    return float(ft[lo:hi].max())


def analyse_run(csv_path):
    col, events, meta = load_capture(csv_path)
    cmd = meta.get("commandline", "")
    mode = re.search(r"-Mode=(\w+)", cmd).group(1)
    wave = int(re.search(r"-Wave=(\d+)", cmd).group(1))

    ft = col("FrameTime")
    gt = col("GameThreadTime")
    path_ticks = col("Ticks/PathFollowingComponent")
    gc_full = col("Exclusive/GameThread/GarbageCollectionFull")
    mem = col("PhysicalUsedMB")
    chars = col("ActorCount/Character")

    active = path_ticks > 0
    on = np.flatnonzero(active)
    act_idx = int(on[0]) if on.size else None
    deact_idx = int(on[-1]) + 1 if on.size else None

    gc_idx = next((k for k, e in events if e.startswith("GC")), None)
    reach_ms, purged, purge_ms = gc_from_log(csv_path[:-4] + ".log")

    baseline = slice(0, act_idx) if act_idx else slice(0, 0)
    during = slice(act_idx + 10, deact_idx - 10) if on.size > 30 else slice(0, 0)

    return {
        "mode": mode,
        "wave": wave,
        "run": int(re.search(r"run(\d+)\.csv", csv_path).group(1)),
        "frames": len(ft),
        "enemies_moving": int(path_ticks.max()),
        "mean_ft": ft.mean(),
        "p99_ft": np.percentile(ft, 99),
        "max_ft": ft.max(),
        "hitches_33ms": int((ft > HITCH_MS).sum()),
        "hitches_50ms": int((ft > BIG_HITCH_MS).sum()),
        "activation_peak_ft": peak(ft, act_idx),
        "activation_peak_gt": peak(gt, act_idx),
        "deactivation_peak_ft": peak(ft, deact_idx),
        "deactivation_peak_gt": peak(gt, deact_idx),
        "during_wave_median_ft": float(np.median(ft[during])) if during.stop else np.nan,
        "baseline_mean_ft": float(ft[baseline].mean()) if act_idx else np.nan,
        "post_gc_max_ft": float(ft[gc_idx:gc_idx + 60].max()) if gc_idx is not None else np.nan,
        "gc_frame_ft": float(ft[gc_idx]) if gc_idx is not None else np.nan,
        "gc_csv_ms": float(gc_full.max()),
        "gc_log_reachability_ms": reach_ms,
        "gc_log_objects_purged": purged,
        "gc_log_purge_ms": purge_ms,
        "baseline_mem_mb": float(np.mean(mem[baseline])) if act_idx else np.nan,
        "peak_mem_mb": float(mem.max()),
        "baseline_characters": float(chars[0]),
    }


def ci95(x):
    x = np.asarray(x, dtype=float)
    x = x[~np.isnan(x)]
    if len(x) < 2:
        return np.nan
    return stats.t.ppf(0.975, len(x) - 1) * x.std(ddof=1) / np.sqrt(len(x))


def main(results_dir, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    files = sorted(glob.glob(os.path.join(results_dir, "*_*", "run*.csv")))
    df = pd.DataFrame([analyse_run(f) for f in files])
    df = df.sort_values(["wave", "mode", "run"])
    df.to_csv(os.path.join(out_dir, "per_run.csv"), index=False)

    metrics = [c for c in df.columns if c not in ("mode", "wave", "run")]
    rows = []
    for (wave, mode), g in df.groupby(["wave", "mode"]):
        r = {"wave": wave, "mode": mode, "n": len(g)}
        for m in metrics:
            r[f"{m}_mean"] = g[m].mean()
            r[f"{m}_sd"] = g[m].std(ddof=1)
            r[f"{m}_ci95"] = ci95(g[m])
        rows.append(r)
    pd.DataFrame(rows).to_csv(os.path.join(out_dir, "summary.csv"), index=False)

    tests = []
    key = ["activation_peak_ft", "deactivation_peak_ft", "max_ft", "p99_ft",
           "hitches_33ms", "gc_csv_ms", "gc_frame_ft", "post_gc_max_ft",
           "baseline_mem_mb", "baseline_mean_ft", "during_wave_median_ft", "mean_ft"]
    for wave, g in df.groupby("wave"):
        for a, b in [("Spawn", "Pool"), ("Control", "Pool"), ("Spawn", "Control")]:
            for m in key:
                x = g.loc[g["mode"] == a, m].dropna()
                y = g.loc[g["mode"] == b, m].dropna()
                if len(x) < 2 or len(y) < 2:
                    continue
                t = stats.ttest_ind(x, y, equal_var=False)
                u = stats.mannwhitneyu(x, y, alternative="two-sided")
                pooled = np.sqrt((x.var(ddof=1) + y.var(ddof=1)) / 2)
                tests.append({
                    "wave": wave, "comparison": f"{a} vs {b}", "metric": m,
                    "mean_a": x.mean(), "mean_b": y.mean(),
                    "diff": x.mean() - y.mean(),
                    "cohens_d": (x.mean() - y.mean()) / pooled if pooled else np.nan,
                    "welch_p": t.pvalue, "mannwhitney_p": u.pvalue,
                })
    pd.DataFrame(tests).to_csv(os.path.join(out_dir, "tests.csv"), index=False)

    # cost per enemy: linear fit of the phase peaks against wave size
    slopes = []
    for mode, g in df.groupby("mode"):
        for m in ["activation_peak_ft", "deactivation_peak_ft"]:
            fit = stats.linregress(g["wave"], g[m])
            slopes.append({"mode": mode, "metric": m, "ms_per_enemy": fit.slope,
                           "slope_ci95": 1.96 * fit.stderr, "intercept_ms": fit.intercept,
                           "r_squared": fit.rvalue ** 2})
    pd.DataFrame(slopes).to_csv(os.path.join(out_dir, "slopes.csv"), index=False)

    # drift check: does a condition get faster or slower over its 20 repetitions?
    drift = []
    for (wave, mode), g in df.groupby(["wave", "mode"]):
        rho = stats.spearmanr(g["run"], g["activation_peak_ft"])
        drift.append({"wave": wave, "mode": mode, "spearman_rho": rho.statistic,
                      "p": rho.pvalue})
    pd.DataFrame(drift).to_csv(os.path.join(out_dir, "drift_check.csv"), index=False)
    print(f"Analysed {len(df)} runs -> {out_dir}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
