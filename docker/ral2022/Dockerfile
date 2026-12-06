#### RAL 2022 replication of "Taxim: An Example-Based Simulation Model for GelSight Tactile Sensors"
#### (headless, CPU-only). Layered on the IROS 2022 demo image built from the root Dockerfile, which
#### pins Python 3.8, numpy 1.20.1, scipy 1.6.1, opencv-headless 4.5.3.56, matplotlib 3.4.3.
#### Adds scikit-image 0.18.3 (SSIM/PSNR) and the evaluation scripts in docker/ral2022/.
####
#### Build (from the repository root):
####   docker build --progress=plain -t osrr/cmurobotouch__taxim:demo .
####   docker build --progress=plain -f docker/ral2022/Dockerfile -t osrr/cmurobotouch__taxim:ral2022 .
####
#### Run the paper evaluation (prints "[ral2022] RESULT: PASS|FAIL"):
####   docker run --rm --cpus=3 --name osrr_taxim_ral osrr/cmurobotouch__taxim:ral2022
#### Keep figures/CSVs on the host:
####   mkdir -p out && docker run --rm --cpus=3 --name osrr_taxim_ral --user $(id -u):$(id -g) \
####     -v $PWD/out:/out osrr/cmurobotouch__taxim:ral2022
#### Options: -e EVAL_FOLDS=5 (cross-validation folds for the held-out polynomial table, 0 = skip)
####          -e EVAL_SPEED_REPS=5  -e EVAL_FEM_STRIDE=1 (pixel stride of the femCalib regeneration check)
#### What it does (see docker/ral2022/eval_taxim.py):
####   1. optical: simulate every bundled real GelSight ball press (calibs/dataPack.npz, 48 images,
####      annotated centre/radius) and compare with the real images on a 400x400 crop:
####      L1, MSE, SSIM, PSNR (paper Table I); in-sample (bundled polycalib.npz) and k-fold held-out
####      (polynomial table re-calibrated with the repo's Calibration/polyTableCalib.py on the other folds)
####   2. speed: optical simulation with/without shadow on 480x640 height maps (paper Table II),
####      marker-motion superposition per object (paper: 9.22 s)
####   3. marker motion: superposition tensors vs the bundled ANSYS FEM calibration loads
####      (in-sample residual, mm) and regeneration of femCalib.npz with Calibration/generateTensorMap.py
FROM osrr/cmurobotouch__taxim:demo

RUN pip install scikit-image==0.18.3 networkx==2.6.3 imageio==2.9.0 PyWavelets==1.1.1 tifffile==2021.11.2

COPY docker/ral2022 /opt/taxim/docker/ral2022
RUN chmod -R a+rwX /opt/taxim/docker/ral2022

ENV EVAL_FOLDS=5 EVAL_SPEED_REPS=5 EVAL_FEM_STRIDE=1
WORKDIR /opt/taxim
CMD ["/opt/taxim/docker/ral2022/run_eval.sh"]
