# Headless evaluation demo for the VCU-RVI benchmark (IROS 2020).
#
# The repository holds the benchmark's evaluation tools (tools/process_result.py),
# the MoCap ground truths of all 39 sequences and the trajectories estimated by
# VINS-Mono, VINS-RGBD and DUI-VIO. The demo converts every bundled trajectory to
# TUM format with the upstream script, checks it against the shipped *_tum.csv files,
# and computes the APE against the ground truth with evo (CPU only, ~1 min).
#
# Build (from the repository root):
#   docker build -t osrr/rising-turtle__vcu_rvi_benchmark:demo .
# Run the demo (prints "[demo] RESULT: PASS|FAIL", exit code 0|1):
#   docker run --rm --name osrr_vcu_rvi osrr/rising-turtle__vcu_rvi_benchmark:demo
# Keep the converted trajectories and results.csv on the host:
#   docker run --rm -v "$PWD/out:/out" -e DEMO_OUTPUT_DIR=/out osrr/rising-turtle__vcu_rvi_benchmark:demo
# Evaluate your own VINS output (raw VINS csv -> TUM -> evo), e.g.:
#   docker run --rm -it -v "$PWD/out:/out" osrr/rising-turtle__vcu_rvi_benchmark:demo bash
#   cp tools/test_results/vins-mono/lab_motion2.csv /out/ && python3 tools/process_result.py /out/lab_motion2.csv lab-motion2
#   evo_ape tum tools/ground_truths/lab_motion2_gt.csv /out/lab_motion2_tum.csv -a --n_to_align 150
FROM python:3.8-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    MPLBACKEND=Agg

# process_result.py needs SciPy >= 1.4 (Rotation.as_matrix); evo provides evo_ape.
RUN pip install numpy==1.24.4 scipy==1.10.1 evo==1.26.0
# evo 1.26 imports rosbags.serde.serdes, which newer rosbags releases (0.9.2x) removed.
RUN pip install rosbags==0.9.19

RUN useradd --create-home --uid 1000 vcu
WORKDIR /opt/vcu_rvi
COPY tools/process_result.py tools/process_result_old.py tools/README.md tools/
COPY tools/ground_truths tools/ground_truths
COPY tools/test_results tools/test_results
COPY docker docker

USER vcu
CMD ["python3", "docker/run_demo.py"]
