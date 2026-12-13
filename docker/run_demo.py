"""Headless evaluation demo for the VCU-RVI benchmark tools.

For every raw VIO trajectory bundled in tools/test_results/<method>/ this script
  1. runs the upstream converter tools/process_result.py (VINS csv -> TUM format)
     in a temporary directory and, when the repository ships the converted
     *_tum.csv, checks that the regenerated file matches it;
  2. computes the absolute position error (APE, translation RMSE) against the
     ground truth in tools/ground_truths/ with evo, using SE(3) alignment on
     all poses (README protocol) and on the first ~20 s of poses (paper protocol,
     approximated without the per-sequence index h);
  3. prints a table next to the APE values of Tables III/IV of the paper.

Environment variables:
  VCU_RVI_ROOT     repository root (default: parent of this file's folder)
  DEMO_OUTPUT_DIR  where converted trajectories and results.csv are written
                   (default: a new temporary directory)
  DEMO_N_ALIGN     number of poses for the "first 20 s" alignment (default 200)
Prints "[demo] RESULT: PASS" or "[demo] RESULT: FAIL" and exits 0 or 1.
"""
import csv
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np
from evo.core import metrics, sync
from evo.tools import file_interface

# Tables III and IV of the paper (APE in metres; None = "X", method failed).
# Columns: VINS-Mono [6], VINS-RGBD [10], DUI-VIO [23].
PAPER_APE = {
    "lab-simple1": (0.142, 0.137, 0.109), "lab-simple2": (0.175, 0.431, 0.151),
    "lab-simple3": (0.236, 0.116, 0.123), "lab-motion1": (0.526, 0.581, 0.532),
    "lab-motion2": (0.699, 0.66, 0.565), "lab-motion3": (0.452, 0.361, 0.253),
    "lab-motion4": (0.54, 0.488, 0.55), "lab-motion5": (0.373, 0.378, 0.372),
    "lab-motion6": (0.706, 0.725, 0.592), "lab-light1": (None, None, None),
    "lab-light2": (0.4, 0.48, None), "lab-light3": (0.384, None, 0.378),
    "lab-light4": (0.29, 3.11, 0.27), "lab-light5": (None, 1.12, None),
    "lab-light6": (1.06, None, None), "lab-dynamic1": (0.287, 0.216, 0.235),
    "lab-dynamic2": (0.55, 0.324, 0.215), "lab-dynamic3": (0.653, 0.52, 0.471),
    "lab-dynamic4": (1.7, 2.5, 3.6), "lab-dynamic5": (0.469, 0.177, 0.073),
    "corridor1": (4.39, 5.13, 3.23), "corridor2": (1.61, 1.81, 3.23),
    "corridor3": (3.97, 6.81, 5.23), "corridor4": (4.33, 1.95, 2.2),
    "hall1": (4.8, 2.34, 1.51), "hall2": (12.71, 7.98, 3.23),
    "hall3": (None, None, 6.52),
    "lab-manual1": (None, 1.174, 0.179), "lab-manual2": (0.402, 0.308, 0.191),
    "lab-manual3": (0.971, None, 0.134), "lab-bumper1": (None, None, None),
    "lab-bumper2": (0.384, None, 0.372), "lab-bumper3": (None, 0.278, None),
    "lab-bumper4": (None, 0.297, 0.458), "lab-bumper5": (None, 0.269, 0.193),
    "corridor-manual1": (None, 21.42, 21.39), "corridor-manual2": (None, None, None),
    "corridor-bumper1": (None, None, 10.79), "corridor-bumper2": (None, None, None),
}
METHODS = (("vins-mono", 0), ("vins-rgbd", 1), ("dui-vio", 2))


def ape_rmse(gt_path, est_path, n_align):
    ref = file_interface.read_tum_trajectory_file(gt_path)
    est = file_interface.read_tum_trajectory_file(est_path)
    ref, est = sync.associate_trajectories(ref, est, max_diff=0.01)
    est.align(ref, correct_scale=False, n=n_align)
    ape = metrics.APE(metrics.PoseRelation.translation_part)
    ape.process_data((ref, est))
    return ape.get_statistic(metrics.StatisticsType.rmse), est.num_poses


def fmt(v):
    return "X" if v is None else "%.3f" % v


def main():
    root = os.environ.get("VCU_RVI_ROOT") or os.path.dirname(
        os.path.dirname(os.path.abspath(__file__)))
    tools = os.path.join(root, "tools")
    out_dir = os.environ.get("DEMO_OUTPUT_DIR") or tempfile.mkdtemp(prefix="vcu_rvi_demo_")
    os.makedirs(out_dir, exist_ok=True)
    n_align = int(os.environ.get("DEMO_N_ALIGN", "200"))
    converter = os.path.join(tools, "process_result.py")

    rows, errors = [], []
    n_conv = n_match = n_compared = 0
    print("[demo] repository: %s" % root)
    print("[demo] output dir: %s" % out_dir)
    for method, col in METHODS:
        src_dir = os.path.join(tools, "test_results", method)
        work = os.path.join(out_dir, method)
        os.makedirs(work, exist_ok=True)
        for fname in sorted(os.listdir(src_dir)):
            if not fname.endswith(".csv") or fname.endswith("_tum.csv"):
                continue
            stem = fname[:-4]
            seq = stem.replace("_", "-")
            raw = os.path.join(work, fname)
            shutil.copyfile(os.path.join(src_dir, fname), raw)
            proc = subprocess.run([sys.executable, converter, raw, seq],
                                  capture_output=True, text=True, check=False)
            tum = os.path.join(work, stem + "_tum.csv")
            if proc.returncode != 0 or not os.path.isfile(tum):
                errors.append("%s/%s: converter failed: %s" % (
                    method, stem, (proc.stderr or proc.stdout).strip()[-300:]))
                continue
            n_conv += 1
            shipped = os.path.join(src_dir, stem + "_tum.csv")
            match = "-"
            if os.path.isfile(shipped):
                n_compared += 1
                a, b = np.loadtxt(tum), np.loadtxt(shipped)
                ok = a.shape == b.shape and np.allclose(a, b, atol=2e-6)
                match = "yes" if ok else "NO"
                n_match += int(ok)
            gt = os.path.join(tools, "ground_truths", stem + "_gt.csv")
            try:
                ape_all, n_pairs = ape_rmse(gt, tum, -1)
                ape_20s, _ = ape_rmse(gt, tum, n_align)
            except Exception as exc:  # evo raises several exception types
                errors.append("%s/%s: evo failed: %s" % (method, stem, exc))
                continue
            paper = PAPER_APE.get(seq, (None, None, None))[col]
            rows.append((method, seq, n_pairs, match, ape_all, ape_20s, paper))

    print("\n%-10s %-18s %6s %8s %10s %10s %8s" % (
        "method", "sequence", "pairs", "tum==", "APE(all)", "APE(%d)" % n_align, "paper"))
    for method, seq, n_pairs, match, a_all, a_20, paper in rows:
        print("%-10s %-18s %6d %8s %10.3f %10.3f %8s" % (
            method, seq, n_pairs, match, a_all, a_20, fmt(paper)))
    with open(os.path.join(out_dir, "results.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["method", "sequence", "pairs", "matches_shipped_tum",
                    "ape_rmse_align_all", "ape_rmse_align_first_n", "paper_ape"])
        for r in rows:
            w.writerow(list(r[:4]) + ["%.4f" % r[4], "%.4f" % r[5], fmt(r[6])])

    # Agreement with the paper where both values exist (ratio within 0.5x..2x).
    both = [(r[5], r[6]) for r in rows if r[6] is not None]
    close = sum(1 for ours, paper in both if 0.5 <= ours / paper <= 2.0)
    for e in errors:
        print("[demo] ERROR %s" % e)
    print("\n[demo] converted %d trajectories; %d/%d regenerated *_tum.csv identical to the shipped ones"
          % (n_conv, n_match, n_compared))
    print("[demo] APE computed for %d trajectories; %d/%d with a paper value are within 0.5x-2x of it"
          " (first-%d-pose alignment)" % (len(rows), close, len(both), n_align))
    print("[demo] results table: %s" % os.path.join(out_dir, "results.csv"))
    ok = not errors and rows and n_match == n_compared
    print("[demo] RESULT: %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
