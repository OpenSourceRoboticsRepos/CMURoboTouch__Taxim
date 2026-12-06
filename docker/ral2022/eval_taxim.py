#!/usr/bin/env python
"""RAL 2022 Taxim replication: evaluate the paper's claims with the data bundled in the repo.

Sections (all use the upstream code unmodified, imported as modules):
  optical  - simulate every real GelSight ball press in calibs/dataPack.npz (4 mm ball, annotated
             contact centre/radius) and compare to the real image on a 400x400 crop with
             L1 / MSE / SSIM / PSNR (paper Table I). Two height-map variants:
               cap      : ideal spherical cap with the annotated contact radius on a flat background
               pipeline : Taxim pipeline (ball point cloud pressed into the dome gel model gelmap5.npy,
                          generateHeightMap + deformApprox), depth bisected so that the contact area
                          equals the annotated one
             in-sample (bundled polycalib.npz) and k-fold held-out (table re-calibrated with
             Calibration/polyTableCalib.py on the other folds); plus a "background only" baseline
  calib    - re-run polyTableCalib on all 48 images and compare with the bundled polycalib.npz
  speed    - optical simulation fps with/without shadow on 480x640 height maps (Table II) and
             marker-motion superposition time per object (paper: 9.22 s)
  fem      - superposition tensors (femCalib.npz) vs the bundled ANSYS FEM calibration loads
             (in-sample residual) and regeneration of femCalib.npz on a pixel subsample
"""
import os, sys, time, io, json, shutil, tempfile, contextlib
import numpy as np

ROOT = os.environ.get("TAXIM_ROOT", "/opt/taxim")
OUT = os.environ.get("EVAL_OUT", "/tmp/ral2022_out")
FOLDS = int(os.environ.get("EVAL_FOLDS", "5"))
REPS = int(os.environ.get("EVAL_SPEED_REPS", "5"))
FEM_STRIDE = int(os.environ.get("EVAL_FEM_STRIDE", "1"))
for p in ["", "OpticalSimulation", "MarkerMotionSimulation", "Calibration"]:
    sys.path.insert(0, os.path.join(ROOT, p))
sys.argv = sys.argv[:1]  # upstream modules call argparse at import time
os.makedirs(OUT, exist_ok=True)

import cv2
from skimage.metrics import structural_similarity
import Basics.sensorParams as psp
from Basics.CalibData import CalibData
import simOptical
CALIBS = os.path.join(ROOT, "calibs")
OBJS = os.path.join(ROOT, "data", "objects")
GELPAD = os.path.join(CALIBS, "gelmap5.npy")


def log(*a):
    print(*a, flush=True)


# ------------------------------------------------------------------ optical
def metrics(sim, real, cx, cy, rad=None, size=400):
    h, w = real.shape[:2]
    x0 = int(np.clip(cx - size // 2, 0, w - size)); y0 = int(np.clip(cy - size // 2, 0, h - size))
    s = np.clip(sim, 0, 255)[y0:y0 + size, x0:x0 + size].astype(np.float64)
    r = real[y0:y0 + size, x0:x0 + size].astype(np.float64)
    d = s - r
    mse = float(np.mean(d ** 2))
    out = dict(L1=float(np.mean(np.abs(d))), MSE=mse,
               SSIM=float(structural_similarity(s, r, multichannel=True, data_range=255)),
               PSNR=float(10 * np.log10(255.0 ** 2 / mse)))
    if rad is not None:  # contact region only: disk of 1.5x the annotated contact radius
        xx, yy = np.meshgrid(np.arange(w), np.arange(h))
        m = (xx - cx) ** 2 + (yy - cy) ** 2 < (1.5 * rad) ** 2
        dc = np.clip(sim, 0, 255)[m].astype(np.float64) - real[m].astype(np.float64)
        out["L1c"] = float(np.mean(np.abs(dc))); out["MSEc"] = float(np.mean(dc ** 2))
    return out


def ball_vertices(R=psp.ball_radius):
    st = psp.pixmm / 2
    g = np.arange(-R, R + st, st)
    xx, yy = np.meshgrid(g, g)
    m = xx ** 2 + yy ** 2 <= R ** 2
    x, y = xx[m], yy[m]
    z = np.sqrt(np.maximum(R ** 2 - x ** 2 - y ** 2, 0)) + 1.0  # ball on a 1 mm stem (z>0.2 filter)
    return np.stack([x, y, z], 1)


def cap_heightmap(cx, cy, r):
    Rp = psp.ball_radius / psp.pixmm
    xx, yy = np.meshgrid(np.arange(psp.w), np.arange(psp.h))
    rho2 = (xx - cx) ** 2 + (yy - cy) ** 2
    mask = rho2 < r * r
    hm = np.zeros((psp.h, psp.w))
    hm[mask] = np.sqrt(Rp ** 2 - rho2[mask]) - np.sqrt(max(Rp ** 2 - r * r, 0))
    return hm, mask, hm


def pipeline_heightmap(sim, cx, cy, r):
    target = np.pi * r * r
    dx, dy = cx - psp.w // 2, cy - psp.h // 2
    lo, hi = 0.01, 4.0
    for _ in range(18):
        d = 0.5 * (lo + hi)
        _, _, cm = sim.generateHeightMap(GELPAD, d, dx, dy)
        if cm.sum() < target:
            lo = d
        else:
            hi = d
    d = 0.5 * (lo + hi)
    hm, gel, cm = sim.generateHeightMap(GELPAD, d, dx, dy)
    hm2, cm2, ch = sim.deformApprox(d, hm, gel, cm)
    return hm2, cm2, ch, d


def summarize(rows, key):
    return {k: float(np.mean([r[key][k] for r in rows])) for k in ["L1", "MSE", "SSIM", "PSNR", "L1c", "MSEc"]}


def optical(sim):
    data = np.load(os.path.join(CALIBS, "dataPack.npz"), allow_pickle=True)
    imgs, centers, radii = data["imgs"], data["touch_center"], data["touch_radius"]
    n = len(imgs)
    log(f"[optical] {n} real GelSight ball presses (4 mm ball), crop 400x400 around the annotated contact")
    hmaps = []
    t0 = time.time()
    for i in range(n):
        cx, cy, r = int(centers[i, 0]), int(centers[i, 1]), int(radii[i])
        cap = cap_heightmap(cx, cy, r)
        hm, cm, ch, d = pipeline_heightmap(sim, cx, cy, r)
        hmaps.append((cap, (hm, cm, ch), d))
    log(f"[optical] height maps built in {time.time() - t0:.1f} s (pipeline depths "
        f"{min(h[2] for h in hmaps):.2f}-{max(h[2] for h in hmaps):.2f} mm)")

    def render(i, table):
        sim.calib_data = table
        cap, pipe, d = hmaps[i]
        a, _ = sim.simulating(*cap, shadow=False)
        b, _ = sim.simulating(*pipe, shadow=False)
        return a, b

    bundled = CalibData(os.path.join(CALIBS, "polycalib.npz"))
    rows = []
    for i in range(n):
        cx, cy = int(centers[i, 0]), int(centers[i, 1])
        a, b = render(i, bundled)
        rows.append(dict(i=i, depth=hmaps[i][2], cap_in=metrics(a, imgs[i], cx, cy, radii[i]),
                         pipe_in=metrics(b, imgs[i], cx, cy, radii[i]),
                         bg=metrics(sim.bg_proc, imgs[i], cx, cy, radii[i])))
        if i in (0, n // 2, n - 1):
            cv2.imwrite(os.path.join(OUT, f"ball_{i:02d}_real_cap_pipeline.jpg"),
                        np.hstack([imgs[i], np.clip(a, 0, 255).astype(np.uint8),
                                   np.clip(b, 0, 255).astype(np.uint8)]))

    if FOLDS > 1:
        import polyTableCalib
        tmp = tempfile.mkdtemp()
        for k in range(FOLDS):
            test = [i for i in range(n) if i % FOLDS == k]
            train = [i for i in range(n) if i % FOLDS != k]
            fd = os.path.join(tmp, f"fold{k}"); os.makedirs(fd)
            np.savez(os.path.join(fd, "dataPack.npz"), f0=data["f0"], imgs=imgs[train],
                     touch_center=centers[train], touch_radius=radii[train])
            t0 = time.time()
            pc = polyTableCalib.polyCalibration(fd)
            pc.poly_table.value_list, pc.poly_table.locx_list, pc.poly_table.locy_list = [], [], []
            with contextlib.redirect_stdout(io.StringIO()):
                pc.calibrate_all()
            table = CalibData(os.path.join(fd, "polycalib.npz"))
            for i in test:
                cx, cy = int(centers[i, 0]), int(centers[i, 1])
                a, b = render(i, table)
                rows[i]["cap_out"] = metrics(a, imgs[i], cx, cy, radii[i])
                rows[i]["pipe_out"] = metrics(b, imgs[i], cx, cy, radii[i])
            log(f"[optical] fold {k + 1}/{FOLDS}: calibrated on {len(train)} images, tested on "
                f"{len(test)} ({time.time() - t0:.1f} s)")
        shutil.rmtree(tmp)

    keys = [("bg", "background only (no contact)"), ("cap_in", "Taxim, ideal cap, in-sample table"),
            ("pipe_in", "Taxim, gel pipeline, in-sample table")]
    if FOLDS > 1:
        keys += [("cap_out", f"Taxim, ideal cap, held-out {FOLDS}-fold table"),
                 ("pipe_out", f"Taxim, gel pipeline, held-out {FOLDS}-fold table")]
    summ = {}
    log("[optical] mean over images                                L1      MSE    SSIM    PSNR | contact L1  MSE")
    for k, name in keys:
        s = summarize(rows, k); summ[k] = s
        log(f"[optical]   {name:<44s} {s['L1']:6.3f} {s['MSE']:8.3f} {s['SSIM']:6.3f} {s['PSNR']:7.3f} | {s['L1c']:6.3f} {s['MSEc']:8.3f}")
    log("[optical]   paper Table I (Ours, 3D-printed objects) 5.565   58.358  0.882  30.974")
    with open(os.path.join(OUT, "optical_per_image.csv"), "w") as f:
        cols = [k for k, _ in keys]
        f.write("image,depth_mm," + ",".join(f"{c}_{m}" for c in cols for m in ["L1", "MSE", "SSIM", "PSNR", "L1c", "MSEc"]) + "\n")
        for r in rows:
            f.write(f"{r['i']},{r['depth']:.3f}," + ",".join(f"{r[c][m]:.4f}" for c in cols
                                                         for m in ["L1", "MSE", "SSIM", "PSNR", "L1c", "MSEc"]) + "\n")
    sim.calib_data = bundled
    return summ


def calib_repro():
    import polyTableCalib
    tmp = tempfile.mkdtemp()
    shutil.copy(os.path.join(CALIBS, "dataPack.npz"), tmp)
    t0 = time.time()
    pc = polyTableCalib.polyCalibration(tmp)
    pc.poly_table.value_list, pc.poly_table.locx_list, pc.poly_table.locy_list = [], [], []
    with contextlib.redirect_stdout(io.StringIO()):
        pc.calibrate_all()
    new = np.load(os.path.join(tmp, "polycalib.npz")); old = np.load(os.path.join(CALIBS, "polycalib.npz"))
    res = {}
    for c in ["grad_r", "grad_g", "grad_b"]:
        res[c] = float(np.max(np.abs(new[c] - old[c])))
    # effect on the rendered intensities (6-term polynomial over the image, per bin)
    xx, yy = np.meshgrid(np.arange(psp.w), np.arange(psp.h))
    A = np.stack([xx * xx, yy * yy, xx * yy, xx, yy, np.ones_like(xx)], -1).reshape(-1, 6).astype(float)
    sel = A[::997]
    diffs = []
    for c in ["grad_r", "grad_g", "grad_b"]:
        dn = (new[c] - old[c]).reshape(-1, 6)
        diffs.append(np.abs(dn @ sel.T).mean())
    res["mean_intensity_diff"] = float(np.mean(diffs))
    log(f"[calib] polyTableCalib on all 48 images ({time.time() - t0:.1f} s) vs bundled polycalib.npz: "
        f"max|param diff| r/g/b = {res['grad_r']:.3g}/{res['grad_g']:.3g}/{res['grad_b']:.3g}, "
        f"mean |intensity diff| = {res['mean_intensity_diff']:.3g}")
    shutil.rmtree(tmp)
    return res


# ------------------------------------------------------------------ speed
def speed(sim):
    res = {}
    for obj in ["square", "cylinder6"]:
        s2 = simOptical.simulator(CALIBS, OBJS, obj + ".ply") if obj != "square" else sim
        if obj == "square":
            s2.vertices = sim._square_vertices
        t0 = time.time()
        hm, gel, cm = s2.generateHeightMap(GELPAD, 1.0, 0, 0)
        hm, cm, ch = s2.deformApprox(1.0, hm, gel, cm)
        t_geo = time.time() - t0
        tn, ts = [], []
        for _ in range(REPS):
            t0 = time.time(); s2.simulating(hm, cm, ch, shadow=False); tn.append(time.time() - t0)
        for _ in range(max(1, REPS // 2)):
            t0 = time.time(); s2.simulating(hm, cm, ch, shadow=True); ts.append(time.time() - t0)
        res[obj] = dict(heightmap_s=t_geo, noshadow_s=float(np.mean(tn)), shadow_s=float(np.mean(ts)))
        log(f"[speed] optical {obj}: height map+deform {t_geo:.2f} s; render w/o shadow "
            f"{np.mean(tn) * 1000:.0f} ms ({1 / np.mean(tn):.1f} fps, n={len(tn)}); w/ shadow "
            f"{np.mean(ts):.2f} s ({1 / np.mean(ts):.2f} fps, n={len(ts)})")
    sim.vertices = ball_vertices()
    log("[speed]   paper Table II (Threadripper 2950X): w/o shadow 18.1 fps, w/ shadow 9.6 fps")

    import simMarkMotionField as smm
    from compose.superposition import SuperPosition
    sp = SuperPosition(os.path.join(CALIBS, "femCalib.npz"))
    dome = np.load(os.path.join(CALIBS, "dome_gel.npy"))
    for obj in ["square", "cylinder6"]:
        load = np.array([0.3, 0.4, 0.5])
        gm, cm = smm.getDomeHeightMap(OBJS, obj + ".ply", load[2], dome)
        t0 = time.time()
        out = sp.compose_sparse(load, gm, cm)
        t = time.time() - t0
        mag = np.sqrt((out ** 2).sum(0)) * psp.pixmm
        res["marker_" + obj] = dict(seconds=t, max_disp_mm=float(mag.max()))
        log(f"[speed] marker superposition {obj} (dx,dy,dz)=(0.3,0.4,0.5) mm: {t:.2f} s, "
            f"{int(cm.sum())} contact px, max |displacement| {mag.max():.3f} mm")
    log("[speed]   paper: 9.22 s per marker-motion simulation on CPU")
    return res


# ------------------------------------------------------------------ FEM
def fem():
    import generateTensorMap as gtm
    def load(name):
        p = [os.path.join(CALIBS, name, f"{name}_{a}.txt") for a in "xyz"]
        return gtm.FEMDataLoader(*p)
    t0 = time.time()
    dz = load("0705_dome_node_dz_0.3")
    dzmap, node_mask = dz.generateDeformMap(); dzmap[3] *= -1
    dzmap = dz.correctSym_dz(dzmap)
    dxdz = load("0705_dome_node_dxdz_0.3")
    m, node_mask = dxdz.generateDeformMap(); m[3] *= -1
    maps = dxdz.correctSym_dxdz(m) + [dzmap]
    names = ["+x shear+z", "+y shear+z (rot90)", "-x shear+z (rot180)", "-y shear+z (rot270)", "normal z"]
    log(f"[fem] loaded ANSYS FEM calibration loads (dz 0.3 mm, dx+dz 0.3 mm; {dz.num_points} nodes) "
        f"-> 5 deformation maps in {time.time() - t0:.1f} s")
    fc = np.load(os.path.join(CALIBS, "femCalib.npz"))
    T = fc["tensorMap"]; mask = fc["nodeMask"] == 1
    log(f"[fem] nodeMask regenerated == bundled: {bool(np.array_equal(node_mask == 1, mask))} "
        f"({int(mask.sum())} surface nodes)")
    c = psp.d // 2
    res = {"cases": []}
    errs = []
    for name, M in zip(names, maps):
        dk = M[1:4, c, c]; dkn = dk / np.linalg.norm(dk)
        pred = np.einsum("ijab,b->aij", T, dkn)
        e = np.abs(pred - M[1:4])[:, mask] * psp.pixmm
        mag = np.abs(M[1:4])[:, mask] * psp.pixmm
        exy = np.sqrt(((pred - M[1:4])[:2, mask] ** 2).sum(0)) * psp.pixmm
        r = dict(case=name, L1_x=float(e[0].mean()), L1_y=float(e[1].mean()), L1_z=float(e[2].mean()),
                 L1_xy=float(exy.mean()), mean_abs_x=float(mag[0].mean()), mean_abs_y=float(mag[1].mean()),
                 mean_abs_z=float(mag[2].mean()))
        res["cases"].append(r); errs.append(e)
        log(f"[fem] superposition vs FEM, {name:<20s}: L1 x {r['L1_x']:.2e} y {r['L1_y']:.2e} z {r['L1_z']:.2e} "
            f"xy {r['L1_xy']:.2e} mm (mean |FEM disp| x {r['mean_abs_x']:.2e} y {r['mean_abs_y']:.2e} "
            f"z {r['mean_abs_z']:.2e} mm)")
    allx = np.mean([r["L1_x"] for r in res["cases"]]); ally = np.mean([r["L1_y"] for r in res["cases"]])
    allz = np.mean([r["L1_z"] for r in res["cases"]]); allxy = np.mean([r["L1_xy"] for r in res["cases"]])
    res["mean"] = dict(L1_x=allx, L1_y=ally, L1_z=allz, L1_xy=allxy)
    log(f"[fem] mean over the 5 calibration loads (IN-SAMPLE): L1 x {allx:.2e} y {ally:.2e} z {allz:.2e} "
        f"xy {allxy:.2e} mm")
    log("[fem]   paper (FEM vs ours, held-out object dataset): x 3.58e-03 y 3.32e-03 z 5.43e-03 xy 5.40e-03 mm")

    # regenerate the tensor map on a pixel subsample with the upstream least-squares code
    t0 = time.time()
    calib = gtm.FEMCalib(maps)
    idx = range(0, psp.d, FEM_STRIDE)
    dmax, tmax = 0.0, 0.0
    for i in idx:
        for j in idx:
            _, Tn = calib.getTensor([c, c], [j, i])
            dmax = max(dmax, float(np.abs(Tn - T[i, j]).max())); tmax = max(tmax, float(np.abs(T[i, j]).max()))
    n = len(idx) ** 2
    res["regen"] = dict(pixels=n, max_abs_diff=dmax, max_abs_T=tmax)
    log(f"[fem] femCalib tensors regenerated with generateTensorMap.FEMCalib on {n} pixels "
        f"(stride {FEM_STRIDE}) in {time.time() - t0:.1f} s: max|T_new - T_bundled| = {dmax:.3g} "
        f"(max|T| = {tmax:.3g})")
    return res


if __name__ == "__main__":
    sections = sys.argv[1:] or ["calib", "optical", "speed", "fem"]
    sections = os.environ.get("EVAL_SECTIONS", " ".join(sections)).split()
    with contextlib.redirect_stdout(io.StringIO()):
        sim = simOptical.simulator(CALIBS, OBJS, "square.ply")
    sim._square_vertices = sim.vertices
    sim.vertices = ball_vertices()
    results = {}
    for s in sections:
        t0 = time.time()
        if s == "optical":
            results[s] = optical(sim)
        elif s == "calib":
            results[s] = calib_repro()
        elif s == "speed":
            results[s] = speed(sim)
        elif s == "fem":
            results[s] = fem()
        log(f"[ral2022] section {s} done in {time.time() - t0:.1f} s")
    with open(os.path.join(OUT, "summary.json"), "w") as f:
        json.dump(results, f, indent=1)
    log(f"[ral2022] summary written to {OUT}/summary.json")
