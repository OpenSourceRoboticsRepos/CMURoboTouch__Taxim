---
venue: RAL
year: 2022
repo: CMURoboTouch__Taxim
url: https://github.com/CMURoboTouch/Taxim
commit: 4936657
paper: "Taxim: An Example-Based Simulation Model for GelSight Tactile Sensors"
languages: Python
ros: none (optional ROS 1 usb_cam only for real-sensor data collection, not used)
upstream_docker: none
replication_files: CLAUDE.md (RAL 2022 section), docker/ral2022/Dockerfile, docker/ral2022/eval_taxim.py, docker/ral2022/run_eval.sh (plus the IROS 2022 Dockerfile, docker/run_demo.sh, docker/compare_results.py, unchanged)
base_image: osrr/cmurobotouch__taxim:demo (python:3.8-slim-bullseye)
gpu_required: "no"
data: bundled (48 real GelSight ball-press images with annotations in calibs/dataPack.npz, ANSYS FEM calibration loads, calibration tables, 2 object point clouds)
demo: optical simulation of all 48 real ball presses vs real images (L1/MSE/SSIM/PSNR, in-sample and 5-fold held-out polynomial table), render/marker speed, superposition vs FEM calibration loads, regeneration of polycalib/femCalib
run_command: docker build --progress=plain -t osrr/cmurobotouch__taxim:demo . && docker build --progress=plain -f docker/ral2022/Dockerfile -t osrr/cmurobotouch__taxim:ral2022 . && docker run --rm --cpus=3 --name osrr_taxim_ral osrr/cmurobotouch__taxim:ral2022
result: partial
result_detail: "48 real ball presses, held-out 5-fold table: L1 4.99, MSE 52.2, SSIM 0.963, PSNR 31.0 (paper Table I, objects: 5.57/58.4/0.882/31.0); render 20 fps w/o shadow (paper 18.1), 0.7-1.8 fps w/ shadow (paper 9.6); superposition 2.4-7.1 s (paper 9.22 s); femCalib regenerated exactly; object/marker real datasets not public"
fixes: none to upstream code; scikit-image 0.18.3 (+networkx 2.6.3, imageio 2.9.0, PyWavelets 1.1.1, tifffile 2021.11.2) pinned for numpy 1.20; class-level PolyTable lists reset between calibrations; sys.argv cleared because upstream modules parse arguments at import
image_size: 1.54 GB (ral2022), 1.4 GB (demo base)
build_minutes: 1
work_minutes: 50
date: "2026-12-06"
---

## Summary

Taxim's two models (polynomial-table optical simulation and FEM-tensor superposition marker
model) run headless on CPU. The paper's Table I compares simulations with real images of
3D-printed objects. Those real images are not in the repo, and the paper's marker-tracking and
held-out FEM data are not there either; the project page returns HTTP 410. Instead I used the
48 real GelSight ball-press images bundled in `calibs/dataPack.npz`, with their annotated
contact centres and radii. I simulated each press with the full Taxim pipeline and compared the
result with the real image using the paper's four metrics. With a polynomial table
re-calibrated without the test image (5-fold), Taxim reached L1 4.99, MSE 52.2, SSIM 0.963 and
PSNR 31.0 dB. The paper reports L1 5.57, MSE 58.4, SSIM 0.882 and PSNR 31.0 on its objects, so
these numbers are in the same range or better. The comparison is easier than the paper's,
however: the indenter is the calibration ball, alignment comes from the annotations, and the
images come from the same sensor and session.

The speed results were mixed. Rendering without shadow reached 20 fps, close to the paper's
18.1 fps. Rendering with shadow, using the released pure-Python shadow loop, reached only
0.7-1.8 fps against the paper's 9.6 fps. Marker superposition took 2.4-7.1 s per object, against
the paper's 9.22 s. The superposition tensors reproduce the bundled FEM calibration loads
(in-sample, L1 about 1e-4 mm), and `femCalib.npz` was regenerated from the ANSYS exports to
within 5e-14. The result is `partial` because the paper's own comparison data are not
available and the shadow speed was not reproduced.

## Repository

- 15 Python scripts. `OpticalSimulation/simOptical.py` holds the optical model;
  `MarkerMotionSimulation/` holds the superposition marker model; `Calibration/` contains
  `polyTableCalib.py`, `generateTensorMap.py`, the shadow masks and the data pack (which needs
  nanogui); `DataCollection/` holds the ROS 1 recorder.
- The bundled data are the GelSight calibration (`polycalib.npz`, `dataPack.npz` with 48 real
  4 mm-ball presses plus a background frame, `shadowTable.npz`, `femCalib.npz`, the gel models
  `gelmap5.npy`/`dome_gel.npy`, and two ANSYS FEM load cases: dz 0.3 mm and dx+dz 0.3 mm), two
  objects (`square`, `cylinder6`), the reference outputs, and DIGIT and GelSight R1.5 packs
  (polycalib + dataPack, 98 and 50 images; not evaluated).
- This clone is the same commit (4936657) already replicated for IROS 2022 ("Grasp Stability
  Prediction with Sim-to-Real Transfer from Tactile Sensing"), which regenerated the example
  outputs only (log `IROS/2022/CMURoboTouch__Taxim.md`, branch `osrr-replication`). **The fork
  branch for this replication will be `osrr-replication-ral2022`.** It contains the IROS files
  unchanged (root `Dockerfile`, `docker/run_demo.sh`, `docker/compare_results.py`) plus the new
  files in `docker/ral2022/` and a RAL 2022 section in `CLAUDE.md`.

## Steps

1. Read the paper (arXiv 2109.04027) for the evaluation protocol. Table I compares four
   simulators with real images of 3D-printed objects on a 400x400 crop around the indentation,
   manually aligned, using L1, MSE, SSIM and PSNR. Taxim scored 5.565 / 58.358 / 0.882 / 30.974.
   Table II gives CPU speed on a Threadripper 2950X with 480x640 height maps: 18.1 fps without
   shadow and 9.6 fps with shadow. For the marker model, the paper reports FEM-vs-Taxim L1 of
   3.58e-3 / 3.32e-3 / 5.43e-3 / 5.40e-3 mm (x/y/z/xy) on an object dataset, real-vs-Taxim
   magnitude L1 of 1.02e-2 mm, and 9.22 s per simulation.
2. Checked which data exist. The repo holds the 48 real calibration ball images with annotated
   centre and radius, plus the 2 FEM calibration load cases. It does not hold the
   3D-printed-object real images, the real marker data or the held-out FEM object simulations,
   and the project page (labs.ri.cmu.edu/robotouch/taxim-simulation) returns 410 Gone.
   Comparisons with the other simulators (TACTO, Phong, physics-based) were not run either:
   those simulators are not in this repository.
3. Rebuilt the IROS image `osrr/cmurobotouch__taxim:demo` from a copy of the IROS root
   `Dockerfile` (35 s), and re-ran the IROS demo on it: `[demo] RESULT: PASS`.
4. Wrote `docker/ral2022/Dockerfile`, layered on `:demo` with scikit-image 0.18.3 and
   dependency versions compatible with numpy 1.20. Wrote `eval_taxim.py`, which imports the
   upstream modules unmodified. Two workarounds were needed: `sys.argv` is cleared because
   `simOptical`/`simMarkMotionField` call argparse at import, and the `PolyTable` lists are reset
   per calibration because they are class attributes shared between instances.
5. Optical evaluation. For each real image I built two height maps:
   - **cap**: an ideal spherical cap with the annotated contact radius on flat ground.
   - **pipeline**: the real Taxim path. A sampled 2 mm-radius ball point cloud is shifted to the
     annotated centre and passed through `generateHeightMap` with the dome gel `gelmap5.npy`,
     with the depth bisected until the contact area equals pi*r^2, then through `deformApprox`.

   Each map was rendered with `simulating(shadow=False)`; shadow is not relevant because the
   shadow table was calibrated with a pin. The renders were scored on the 400x400 crop, and on
   a contact disk of 1.5 r. The table was either the bundled `polycalib.npz` (in-sample) or one
   re-calibrated with `polyTableCalib.py` on the other 4 folds (held-out). A background-only
   baseline gives the scale. First run: the depth bisection saturated at its 2.0 mm upper bound
   for 4 images, so the bound was raised to 4 mm; the fitted depths are 1.08-2.27 mm.
6. Re-calibrated the polynomial table on all 48 images and compared it with the bundled one.
   The coefficients differ (max 22), but the mean difference in rendered intensity is only
   0.12/255. The bundled table was probably made with a slightly different set of images
   (the `names` array has 49 entries against 48 images) or different scipy versions.
7. Speed: timed `simulating` alone and the height-map step for square and cylinder6 at 1.0 mm,
   and `compose_sparse` with loads (0.3, 0.4, 0.5) mm, all on the CPU with `--cpus=3`.
8. Marker/FEM: rebuilt the 5 FEM deformation maps (dz, dx+dz and its 3 rotations) with
   `generateTensorMap.FEMDataLoader`. Predicted each node's displacement as T(node) applied to
   the normalised centre displacement, and compared with FEM over the 12596 surface nodes. Then
   recomputed all 810000 tensors with `FEMCalib.getTensor` (47 s).

## Result

`docker run --rm --cpus=3 --name osrr_taxim_ral --user $(id -u):$(id -g) -v $PWD/out:/out osrr/cmurobotouch__taxim:ral2022`.
The run took 125 s. Host load was 9.6 at the start and 10.2 at the end (`uptime`, 1-min
average, on a shared host); the container was limited to 3 CPUs.

```
[calib] polyTableCalib on all 48 images (6.1 s) vs bundled polycalib.npz: max|param diff| r/g/b = 21.6/12.5/18.6, mean |intensity diff| = 0.123
[optical] 48 real GelSight ball presses (4 mm ball), crop 400x400 around the annotated contact
[optical] height maps built in 5.3 s (pipeline depths 1.08-2.27 mm)
[optical] mean over images                                L1      MSE    SSIM    PSNR | contact L1  MSE
[optical]   background only (no contact)                  6.395  127.160  0.963  27.163 | 19.994  607.155
[optical]   Taxim, ideal cap, in-sample table             6.668   92.801  0.960  28.482 |  9.498  212.360
[optical]   Taxim, gel pipeline, in-sample table          4.828   48.940  0.964  31.308 |  6.725   92.709
[optical]   Taxim, ideal cap, held-out 5-fold table       6.772   95.945  0.959  28.356 |  9.716  216.561
[optical]   Taxim, gel pipeline, held-out 5-fold table    4.990   52.156  0.963  31.035 |  6.943   97.098
[optical]   paper Table I (Ours, 3D-printed objects) 5.565   58.358  0.882  30.974
[speed] optical square: height map+deform 0.06 s; render w/o shadow 49 ms (20.2 fps, n=5); w/ shadow 0.56 s (1.78 fps, n=2)
[speed] optical cylinder6: height map+deform 0.08 s; render w/o shadow 50 ms (20.0 fps, n=5); w/ shadow 1.41 s (0.71 fps, n=2)
[speed]   paper Table II (Threadripper 2950X): w/o shadow 18.1 fps, w/ shadow 9.6 fps
[speed] marker superposition square (dx,dy,dz)=(0.3,0.4,0.5) mm: 2.36 s, 18496 contact px, max |displacement| 0.530 mm
[speed] marker superposition cylinder6 (dx,dy,dz)=(0.3,0.4,0.5) mm: 7.05 s, 32823 contact px, max |displacement| 0.544 mm
[speed]   paper: 9.22 s per marker-motion simulation on CPU
[fem] nodeMask regenerated == bundled: True (12596 surface nodes)
[fem] superposition vs FEM, normal z            : L1 x 1.33e-04 y 1.08e-04 z 2.19e-04 xy 1.87e-04 mm (mean |FEM disp| x 2.29e-04 y 2.31e-04 z 6.49e-04 mm)
[fem] mean over the 5 calibration loads (IN-SAMPLE): L1 x 7.08e-05 y 6.37e-05 z 9.49e-05 xy 1.05e-04 mm
[fem]   paper (FEM vs ours, held-out object dataset): x 3.58e-03 y 3.32e-03 z 5.43e-03 xy 5.40e-03 mm
[fem] femCalib tensors regenerated with generateTensorMap.FEMCalib on 810000 pixels (stride 1) in 47.0 s: max|T_new - T_bundled| = 4.73e-14 (max|T| = 4.89)
[ral2022] RESULT: PASS
```

| Claim (paper) | Paper | Replication (this run) |
|---|---|---|
| Table I, optical L1 / MSE / SSIM / PSNR | 5.565 / 58.358 / 0.882 / 30.974 (3D-printed objects, real) | 4.990 / 52.156 / 0.963 / 31.035 (48 real ball presses, held-out table); in-sample 4.828 / 48.940 / 0.964 / 31.308 |
| Taxim better than a no-simulation baseline | (vs other simulators, not available) | background-only baseline 6.395 / 127.2 / 0.963 / 27.2; contact-disk L1 20.0 -> 6.9 |
| Table II, fps w/o shadow | 18.1 | 20.0-20.2 (3 CPUs, load ~10) |
| Table II, fps w/ shadow | 9.6 | 0.71-1.78 (not reproduced; the pure-Python shadow loop scales with contact boundary length) |
| Marker superposition time | 9.22 s | 2.36 s (square), 7.05 s (cylinder6) |
| FEM vs superposition L1 (x/y/z/xy) | 3.58e-3 / 3.32e-3 / 5.43e-3 / 5.40e-3 mm (held-out objects) | 7.1e-5 / 6.4e-5 / 9.5e-5 / 1.05e-4 mm (in-sample on the 5 calibration loads only) |
| Real-vs-sim marker errors (1.02e-2 mm, 14.57 deg) | reported | not checkable: no real marker data in the repo |

I looked at the example images (`ball_00/24/47_real_cap_pipeline.jpg`: real | cap | pipeline).
The pipeline renders have the right rainbow shading and position. They look slightly softer
and smaller than the real contacts, and the real images show a soft shadow on the left that is
not simulated.

## How to reproduce

```bash
git clone -b osrr-replication-ral2022 https://github.com/OpenSourceRoboticsRepos/CMURoboTouch__Taxim.git
cd CMURoboTouch__Taxim
docker build --progress=plain -t osrr/cmurobotouch__taxim:demo .
docker build --progress=plain -f docker/ral2022/Dockerfile -t osrr/cmurobotouch__taxim:ral2022 .
mkdir -p out
docker run --rm --cpus=3 --name osrr_taxim_ral --user $(id -u):$(id -g) -v $PWD/out:/out osrr/cmurobotouch__taxim:ral2022
# out/: eval.log, summary.json, optical_per_image.csv, ball_*_real_cap_pipeline.jpg
# subsets/options: -e EVAL_SECTIONS="optical fem" -e EVAL_FOLDS=0 -e EVAL_SPEED_REPS=10 -e EVAL_FEM_STRIDE=15
# IROS 2022 example-output demo (same branch, unchanged):
docker run --rm --name osrr_taxim osrr/cmurobotouch__taxim:demo
```

Build logs: `/data/ecervera/replication_scratch/CMURoboTouch__Taxim_ral2022/build_base.log`,
`build_ral.log`. Run log: `run.log`, with outputs in `out/` in the same folder. The paper text
is in `paper/`.

## Limitations / notes

- **The paper's evaluation data are not available.** These include the real images of the
  3D-printed objects (Table I), the real marker-tracking data, and the FEM simulations of the
  object/load dataset. None are in the repo, and there is no public download (the project page
  returns 410). The optical check therefore uses the 48 bundled calibration ball presses. It is
  easier than the paper's test: same indenter as the calibration, annotated alignment, and the
  same sensor session. The 5-fold held-out table removes only the direct in-sample effect. The
  SSIM is much higher than the paper's (0.96 against 0.88) mostly because the 400x400 crop is
  dominated by the static background; even the background-only baseline scores 0.963 SSIM. The
  contact-disk L1 (20.0 for background only, 6.9 for Taxim) is the more informative number.
- The pipeline depth for each image was fitted to the annotated contact area, because the true
  indentation depths are not stored in the data pack.
- TACTO, Phong and the physics-based simulators (the other rows of Tables I/II) are not in the
  repo and were not run.
- Shadow speed: the released shadow code is a per-pixel Python loop, which gives 0.7-1.8 fps
  here against the paper's 9.6 fps. The paper's figure presumably came from an optimised
  implementation, or a different contact size, that was not released. The no-shadow speed
  matches.
- The FEM check is in-sample (the same 5 load cases the tensors were fitted to), so it only
  verifies the superposition and least-squares implementation. It shows that a single active
  node's T reproduces FEM to about 1e-4 mm, which is about 4 % of the mean displacement. It
  cannot verify the paper's held-out 3.6-5.4e-3 mm errors.
- The polynomial table re-calibrated from the bundled data pack is not bit-identical to the
  bundled `polycalib.npz` (mean 0.12/255 intensity difference). The femCalib tensors are
  identical.
- The DIGIT and GelSight R1.5 packs (Fig. 10) were not evaluated: their `pixmm` and gel models
  are not given in `Basics/`.
- Everything ran CPU-only (the GPU was down; none is needed). Timings were taken on a shared,
  busy host (load average ~10) with `--cpus=3`.
