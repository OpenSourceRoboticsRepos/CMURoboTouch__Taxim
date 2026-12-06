# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

Taxim (Si & Yuan, CMU RoboTouch) is an example-based simulator for GelSight-style vision-based
tactile sensors, written as plain Python scripts (numpy, scipy, OpenCV, matplotlib). It has two
parts:

- **Optical simulation**: from an object point cloud (`.ply`) pressed into a dome-shaped gel pad
  (or a given depth map) it produces the RGB tactile image, using a per-pixel polynomial lookup
  table indexed by surface-normal magnitude/direction (`calibs/polycalib.npz`), the sensor
  background frame (`calibs/dataPack.npz`) and a shadow table (`calibs/shadowTable.npz`).
- **Marker motion field simulation**: 3D gel displacement under normal + shear loads, obtained by
  superposition of FEM tensor maps (`calibs/femCalib.npz`) with a non-negative least-squares fit
  of virtual loads.

This repository is the simulator used by the IROS 2022 paper "Grasp Stability Prediction with
Sim-to-Real Transfer from Tactile Sensing"; the paper's robot/PyBullet integration and the
grasp-stability network are not in this repo.

## Build

No build step. `pip install -r requirements.txt` (numpy, matplotlib, opencv-python, scipy).
Upstream-tested configs: Python 3.8.5 / numpy 1.20.1 / scipy 1.6.1 / opencv 4.5.3.56 (macOS) and
Python 3.6 / numpy 1.19.5 (Ubuntu 18.04).

## Run

Scripts use paths relative to their own folder (`sys.path.append("..")`, `../calibs`,
`../results`), so `cd` into the folder first:

```bash
cd OpticalSimulation && python simOptical.py -obj square -depth 1.0          # -> results/square_{sim,shadow}.jpg, square_height.npy
cd MarkerMotionSimulation && python simMarkMotionField.py -obj square -dx 0.3 -dy 0.4 -dz 0.5   # -> results/square_compose.jpg
```

Objects available: `square`, `cylinder6` (`data/objects/*.ply`; the parser reads the vertex count
from line 4 and vertices from line 11 on, so other PLYs must have the same header layout).
The bundled `results/` were produced with `-depth 1.0`; the marker `square_compose.jpg` with the
script defaults `-dx 0 -dy 0 -dz 1`, `cylinder6_compose.jpg` with the README loads `-dx 0.3 -dy 0.4 -dz 0.5`
(identified by sweeping loads against the references).

## Architecture

- `Basics/params.py` (shadow, deformation, blur parameters), `Basics/sensorParams.py` (image
  480x640, FEM grid 900x900, `pixmm` 0.0295 mm/px; 0.0266 for DIGIT), `CalibData.py`, `RawData.py`.
- `OpticalSimulation/simOptical.py`: class `simulator` -> `generateHeightMap` (object vs gel pad
  `calibs/gelmap5.npy`), `deformApprox` (pyramid Gaussian approximation of the soft gel),
  `simulating` (normals -> polynomial table lookup + background; optional shadow ray marching,
  pure-Python loops, a few seconds per image).
- `MarkerMotionSimulation/simMarkMotionField.py` + `compose/superposition.py` (`SuperPosition.compose_sparse`)
  and `compose/dataLoader.py`; uses `calibs/dome_gel.npy` and `femCalib.npz`.
- `Calibration/` (optional, needs collected sensor data, nanogui annotation, ANSYS FEM exports):
  `generateDataPack.py`, `polyTableCalib.py`, `generateShadowMasks.py`, `generateTensorMap.py`.
- `DataCollection/` (optional, ROS 1 + usb_cam + a real GelSight): `gelsight.py`, `record_Gel.py`.
- `calibs/digit`, `calibs/gelsight_r1.5`: calibration packs for other sensors (no shadow/FEM data).

## Docker (replication)

Added files: `Dockerfile` (python:3.8-slim-bullseye, pinned numpy 1.20.1, scipy 1.6.1,
opencv-python-headless 4.5.3.56, matplotlib 3.4.3, Pillow 8.4.0), `docker/run_demo.sh`,
`docker/compare_results.py`. The image copies the repo to `/opt/taxim` and keeps the bundled
outputs in `/opt/taxim/reference_results`.

```bash
docker build --progress=plain -t osrr/cmurobotouch__taxim:demo .
docker run --rm --name osrr_taxim osrr/cmurobotouch__taxim:demo        # ~35 s, CPU only
mkdir -p out && docker run --rm --name osrr_taxim --user $(id -u):$(id -g) -v $PWD/out:/out osrr/cmurobotouch__taxim:demo
```

The demo runs both simulations for `square` and `cylinder6`, compares every output with the
reference (JPEG MAD <= 2, height maps max|diff| <= 1 px) and prints `[demo] RESULT: PASS|FAIL`.
Env options: `DEMO_OBJECTS`, `DEMO_DEPTH`, `DEMO_DX`, `DEMO_DY`, `DEMO_DZ` (overriding the
per-object default loads will not match the references and fails the comparison). No GPU is used.
Pillow must stay < 9.1 with numpy 1.20 (newer Pillow imports `numpy.typing.NDArray`).

<!-- osrr-prebuilt-image -->
- Prebuilt image (instead of building): the fork's GitHub Actions workflow (`.github/workflows/osrr-docker.yml`)
  builds this Dockerfile on every push to `osrr-replication` and publishes it as a public package (linux/amd64):
  `docker pull ghcr.io/opensourceroboticsrepos/cmurobotouch__taxim:demo`
  `docker tag ghcr.io/opensourceroboticsrepos/cmurobotouch__taxim:demo osrr/cmurobotouch__taxim:demo`
  then use the same `docker run` command as above. The demo itself still runs locally (data/GPU as noted above).
