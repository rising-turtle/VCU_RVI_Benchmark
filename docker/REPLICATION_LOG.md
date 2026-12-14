---
venue: IROS
year: 2020
repo: rising-turtle__VCU_RVI_Benchmark
url: https://github.com/rising-turtle/VCU_RVI_Benchmark
commit: dff9485
paper: "The VCU-RVI Benchmark: Evaluating Visual Inertial Odometry for Indoor Navigation Applications with an RGB-D Camera (DOI 10.1109/IROS45743.2020.9341713)"
languages: Python
ros: none
upstream_docker: none
replication_files: Dockerfile, docker/run_demo.py
base_image: python:3.8-slim-bookworm
gpu_required: "no"
data: bundled (ground truths of 39 sequences and 83 VINS-Mono/VINS-RGBD/DUI-VIO trajectories in tools/)
demo: converts all 83 bundled VIO trajectories with tools/process_result.py, checks them against the shipped *_tum.csv, computes APE vs MoCap ground truth with evo and compares with Tables III/IV
run_command: docker build -t osrr/rising-turtle__vcu_rvi_benchmark:demo . && docker run --rm --cpus=3 -e NVIDIA_VISIBLE_DEVICES=void osrr/rising-turtle__vcu_rvi_benchmark:demo
result: partial
result_detail: 83/83 trajectories converted, 69/69 identical to shipped *_tum.csv, APE for 83; 77/81 within 0.5x-2x of paper Tables III/IV but mostly 5-40% lower (exact ICP/first-20-s alignment index h not in repo); VIO estimators not re-run on the bags
fixes: no Dockerfile upstream (added python:3.8 image); pinned rosbags==0.9.19 because evo 1.26 imports rosbags.serde.serdes removed in rosbags 0.9.2x
image_size: 549 MB
build_minutes: 16
work_minutes: 50
date: "2026-12-13"
---

## Summary

VCU-RVI is a dataset paper: 39 ROS-bag sequences (Structure Core RGB-D + IMU) with OptiTrack
ground truth, plus a baseline evaluation of VINS-Mono, VINS-RGBD and DUI-VIO. This repository
holds only the evaluation side: the ground truths, the trajectories estimated by the three VIO
methods, and `tools/process_result.py` (VINS csv to TUM converter); evaluation is done with
`evo_ape`. The bags themselves are hosted on Google Drive and the VIO methods are in other
repositories. The Docker demo runs the full evaluation pipeline of the repository on all bundled
trajectories. The converter reproduces the shipped TUM files exactly, and the APE values have the
same ranking and magnitude as the paper's tables, but they are not identical (mostly lower),
because the paper's exact alignment protocol (ICP on the first 20 s after a per-sequence index h)
cannot be reproduced from the repository. Result: partial.

## Repository

- Paper identified from the PDF in `tools/IROS20_0685_FI.pdf` (title, authors He Zhang, Lingqiu
  Jin, Cang Ye). The DOI 10.1109/IROS45743.2020.9341713 is not in the repository; it was confirmed
  by a Crossref title query (exact title match, container "2020 IEEE/RSJ International Conference
  on Intelligent Robots and Systems (IROS)").
- Contents: `tools/process_result.py` (+ `_old` variant for SciPy < 1.4), `tools/ground_truths/`
  (39 TUM files), `tools/test_results/{vins-mono,vins-rgbd,dui-vio}/` (83 raw outputs, 69 with
  converted `_tum.csv`), `tools/analysis/lab_motion*/` (evo_traj plot sets). No build system, no
  tests, no Docker files. No neural networks.
- CPU only; no ROS needed for evaluation (ROS_DOMAIN_ID not used).

## Steps

1. Read README, tools/README, `process_result.py` and the paper PDF (pdftotext). Noted a quirk:
   `start_idx = find_nearest(data[0,:], time_zero)` searches the first row instead of the timestamp
   column, so the start index is effectively 0 and `time_index_map` has no effect; `data[start_idx:-1]`
   also drops the last pose. The shipped `_tum.csv` files were produced the same way (they match).
2. Wrote `Dockerfile` (python:3.8-slim-bookworm, numpy 1.24.4, SciPy 1.10.1, evo 1.26.0, non-root
   user `vcu`, copies only `tools/` data and `docker/`) and `docker/run_demo.py`.
   The demo, for each raw trajectory: copies it to an output dir (`DEMO_OUTPUT_DIR` or a tempfile
   dir), runs the upstream converter via `subprocess`, compares with the shipped `_tum.csv`
   (`np.allclose`, atol 2e-6), and computes APE translation RMSE with the evo API (association
   max_diff 0.01 s, SE(3) alignment on all poses and on the first 200 poses, ~20 s at 10 Hz),
   prints a table with the paper's Table III/IV value and writes `results.csv`.
3. First build: ~15 min, almost all of it downloading wheels from PyPI at ~40 kB/s. Run failed:
   `ModuleNotFoundError: No module named 'rosbags.serde.serdes'` (evo 1.26 with rosbags 0.9.23).
   Fixed by an extra layer `pip install rosbags==0.9.19` (verified in a throwaway container first).
4. Rebuild (cached, seconds), run: PASS (below). Also ran the README's CLI commands inside the
   container as user `vcu`: `evo_ape tum lab_motion2_gt.csv .../vins-mono/lab_motion2_tum.csv -a`
   gives rmse 0.428 m; with `--n_to_align 150`, 0.616 m (paper: 0.699 m).
5. All containers ran with `--cpus=3 -e NVIDIA_VISIBLE_DEVICES=void`; no compilation in the build
   (wheels only, so the 3-job limit was not relevant). The first image (3bc8ff138953) was removed.

## Result

```
method     sequence            pairs    tum==   APE(all)   APE(200)    paper
vins-mono  lab-simple1           333      yes      0.091      0.112    0.142
vins-mono  lab-motion2          1166      yes      0.428      0.655    0.699
vins-mono  lab-bumper2           936        -      0.391      0.604    0.384
vins-mono  hall2                 615      yes      6.298      8.649   12.710
vins-rgbd  lab-light4            670        -      0.085      0.120    3.110
vins-rgbd  lab-simple2           283      yes      0.065      0.075    0.431
dui-vio    lab-bumper5           973        -      0.185      0.287    0.193
dui-vio    lab-dynamic5         1406      yes      0.129      0.176    0.073
dui-vio    corridor-manual1      971        -      2.741      3.538   21.390
dui-vio    lab-light5           1010      yes      0.616      0.879        X
dui-vio    hall3                 652      yes      3.320      3.972    6.520
...
[demo] converted 83 trajectories; 69/69 regenerated *_tum.csv identical to the shipped ones
[demo] APE computed for 83 trajectories; 77/81 with a paper value are within 0.5x-2x of it (first-200-pose alignment)
[demo] results table: /out/results.csv
[demo] RESULT: PASS
```

For the lab-bumper sequences, where the paper aligns on all poses, the match is close
(VINS-Mono bumper2 0.391 vs 0.384, DUI-VIO bumper2 0.310 vs 0.372, bumper5 0.185 vs 0.193).
The 4 outliers: VINS-RGBD lab-light4 (0.120 vs 3.11) and lab-simple2 (0.075 vs 0.431), DUI-VIO
corridor-manual1 (3.5 vs 21.39) and lab-dynamic5 (0.176 vs 0.073). DUI-VIO lab-light5/6 are
marked X (failed) in the paper, but the bundled trajectories give 0.6-1.5 m, so the bundled
files are probably later runs than the ones in the paper.

## How to reproduce

```
git clone -b osrr-replication https://github.com/OpenSourceRoboticsRepos/rising-turtle__VCU_RVI_Benchmark.git
cd rising-turtle__VCU_RVI_Benchmark
docker build -t osrr/rising-turtle__vcu_rvi_benchmark:demo .
docker run --rm --cpus=3 osrr/rising-turtle__vcu_rvi_benchmark:demo
# keep outputs (results.csv, converted *_tum.csv); the directory must be writable by uid 1000:
mkdir -p out && docker run --rm -v "$PWD/out:/out" -e DEMO_OUTPUT_DIR=/out osrr/rising-turtle__vcu_rvi_benchmark:demo
# options: -e DEMO_N_ALIGN=150 (poses used for the "first 20 s" alignment)
```

## Limitations / notes

- Only the evaluation side is replicated. The VIO estimators (VINS-Mono, VINS-RGBD, DUI-VIO in
  separate repositories) were not run on the dataset bags (Google Drive, several GB per sequence),
  so the bundled trajectories are taken as given.
- The paper aligns with ICP on M=100 poses after a per-sequence index h (end of the 3 s motionless
  period) "provided along with each data sequence"; h is not in this repository, so the demo uses
  evo's Umeyama alignment on the first 200 poses (and on all poses). That explains the
  systematically lower APE; it is also possible that the bundled trajectories are not exactly the
  runs behind the tables (see the DUI-VIO lab-light5/6 cases).
- `process_result.py` quirk: `time_index_map` has no effect (search over the first row) and the
  last pose is dropped; harmless for the evaluation, not changed.
- CPU only, no GPU path needed. Image 549 MB. PyPI was slow on this host (~40 kB/s), hence the
  15-min first build.
