# CLAUDE.md

Taxim: example-based simulation model for GelSight tactile sensors (Si & Yuan, RA-L 2022,
arXiv 2109.04027). Plain Python (numpy, scipy, opencv, matplotlib); no build step, no tests.

## Layout

- `Basics/` - `params.py` (simulation parameters), `sensorParams.py` (image size 480x640, `pixmm`
  0.0295 mm/px, ball radius 2 mm, 125 lookup bins), small data classes.
- `OpticalSimulation/simOptical.py` - optical model: object point cloud -> height map pressed into
  the dome gel model (`calibs/gelmap5.npy`) -> pyramid-Gaussian deformation approximation ->
  surface normals -> per-pixel 2nd-order polynomial lookup table (`polycalib.npz`, 125x125 normal
  bins x 6 coefficients per RGB channel) + background frame (`dataPack.npz['f0']`) -> optional
  shadow from `shadowTable.npz` (pure-Python loops, slow).
- `MarkerMotionSimulation/` - marker/shear model: `compose/superposition.py` solves the active
  contact nodes' virtual loads (NNLS) and sums the FEM-derived 3x3 mutual tensors
  (`calibs/femCalib.npz`, 900x900x3x3) over the surface nodes.
- `Calibration/` - `generateDataPack.py` (needs nanogui + raw images), `polyTableCalib.py`
  (dataPack -> polycalib), `generateShadowMasks.py`, `generateTensorMap.py` (ANSYS txt exports in
  `calibs/0705_dome_node_*` -> femCalib).
- `DataCollection/` - ROS 1 + usb_cam recorder for a physical sensor.
- `calibs/` - all GelSight calibration files; `calibs/digit`, `calibs/gelsight_r1.5` (polycalib +
  dataPack + background only). `data/objects/` - `square.ply`, `cylinder6.ply`. `results/` -
  reference outputs.

Scripts use paths relative to their own folder and parse arguments at import time:
`cd OpticalSimulation && python simOptical.py -obj square -depth 1.0`,
`cd MarkerMotionSimulation && python simMarkMotionField.py -obj square -dx 0.3 -dy 0.4 -dz 0.5`.

## Docker (replication)

Two replications share this branch; their files are independent.

### IROS 2022 (osrr-replication): example outputs

- `Dockerfile` (root) -> `osrr/cmurobotouch__taxim:demo`: Python 3.8, numpy 1.20.1, scipy 1.6.1,
  opencv-headless 4.5.3.56, matplotlib 3.4.3, Pillow 8.4.0.
- `docker/run_demo.sh` regenerates `results/` for square and cylinder6, `docker/compare_results.py`
  compares with the bundled references; prints `[demo] RESULT: PASS|FAIL`.
- `docker build --progress=plain -t osrr/cmurobotouch__taxim:demo . && docker run --rm --name osrr_taxim osrr/cmurobotouch__taxim:demo`

### RAL 2022 (osrr-replication-ral2022): paper evaluation

- `docker/ral2022/Dockerfile` -> `osrr/cmurobotouch__taxim:ral2022`, layered on the `:demo` image
  (build that first) + scikit-image 0.18.3.
- `docker/ral2022/eval_taxim.py` imports the upstream modules unchanged and runs four sections
  (`EVAL_SECTIONS="calib optical speed fem"`):
  - `calib`: re-runs `polyTableCalib` on the bundled 48 ball images, compares to `polycalib.npz`;
  - `optical`: simulates every real ball press in `calibs/dataPack.npz` (annotated centre/radius)
    with an ideal spherical cap and with the full gel pipeline (depth bisected to match the contact
    area) and compares to the real image (400x400 crop L1/MSE/SSIM/PSNR as in Table I, plus
    contact-disk L1/MSE); in-sample and 5-fold held-out (`EVAL_FOLDS`) polynomial tables;
  - `speed`: render fps with/without shadow (Table II), superposition time per object;
  - `fem`: tensor superposition vs the bundled ANSYS calibration loads, and full regeneration of
    `femCalib.npz`.
- `docker/ral2022/run_eval.sh` (default CMD) prints `[ral2022] RESULT: PASS|FAIL`; outputs
  (`eval.log`, `summary.json`, `optical_per_image.csv`, example real|cap|pipeline images) go to
  `/out` when mounted.
- `docker build --progress=plain -f docker/ral2022/Dockerfile -t osrr/cmurobotouch__taxim:ral2022 . && docker run --rm --cpus=3 --name osrr_taxim_ral osrr/cmurobotouch__taxim:ral2022`
- Not in the repo (so not evaluated): the real images of the 3D-printed objects (Table I), the
  real marker-tracking data and the held-out FEM object simulations; the project page is gone (410).

<!-- osrr-prebuilt-image -->
- Prebuilt image (instead of building): the fork's GitHub Actions workflow (`.github/workflows/osrr-docker.yml`)
  builds this Dockerfile on every push to `osrr-replication` and publishes it as a public package (linux/amd64):
  `docker pull ghcr.io/opensourceroboticsrepos/cmurobotouch__taxim:demo`
  `docker tag ghcr.io/opensourceroboticsrepos/cmurobotouch__taxim:demo osrr/cmurobotouch__taxim:demo`
  then use the same `docker run` command as above. The demo itself still runs locally (data/GPU as noted above).
