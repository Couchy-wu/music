#!/usr/bin/env python3
"""FFT TERRAIN — flying through a neon mountain range built from audio history."""

from __future__ import annotations

import math

import cv2
import numpy as np

from solo_renderer import SoloBase, add_gaussian_mask, base_gradient
from tidal_renderer import FPS, H, W


class TerrainScene(SoloBase):
    NROWS = 76
    NCOLS = 96
    HY = 388.0
    FOCAL = 980.0
    CAM_H = 1.18
    Z_NEAR = 2.15
    Z_FAR = 32.0
    CX = 960.0

    def __init__(self):
        super().__init__()
        self._setup_background()
        self._setup_terrain()

    def _setup_background(self):
        rgb, u, v = base_gradient(
            [0.0, 0.22, 0.36, 0.52, 1.0],
            [
                [0.006, 0.008, 0.030],
                [0.022, 0.016, 0.074],
                [0.155, 0.040, 0.190],
                [0.038, 0.016, 0.075],
                [0.004, 0.004, 0.015],
            ],
            extra_blobs=[
                ([0.03, 0.09, 0.26], 0.24, 0.33, 0.26, 0.22, 0.62),
                ([0.22, 0.035, 0.24], 0.68, 0.34, 0.29, 0.22, 0.60),
                ([0.32, 0.10, 0.22], 0.50, 0.35, 0.25, 0.11, 0.62),
            ],
        )
        self.bg = np.ascontiguousarray((np.clip(rgb, 0, 1)[..., ::-1] * 255).astype(np.uint8))
        self.amb_left = add_gaussian_mask([0.015, 0.10, 0.25], 0.24, 0.35, 0.24, 0.19, 1.0)
        self.amb_right = add_gaussian_mask([0.22, 0.03, 0.25], 0.68, 0.35, 0.29, 0.19, 1.0)
        self.amb_horizon = add_gaussian_mask([0.34, 0.10, 0.28], 0.50, 0.358, 0.37, 0.033, 1.0)

        # A striped sunset disc behind the terrain.
        sw, sh = 560, 440
        self.sun_x0, self.sun_y0 = 680, 160
        yy, xx = np.mgrid[0:sh, 0:sw].astype(np.float32)
        cx, cy = 280.0, 250.0
        dx, dy = xx - cx, yy - cy
        r = np.sqrt(dx * dx + dy * dy)
        R = 116.0
        disc = np.clip((R - r) / 2.0, 0.0, 1.0)
        vn = np.clip((dy + R) / (2 * R), 0.0, 1.0)
        # compute RGB then convert
        c1 = np.array([255, 222, 124], np.float32)
        c2 = np.array([255, 112, 150], np.float32)
        c3 = np.array([178, 46, 240], np.float32)
        col = np.where(vn[..., None] < 0.48,
                       c1 * (1 - vn[..., None] / 0.48) + c2 * (vn[..., None] / 0.48),
                       c2 * (1 - (vn[..., None] - 0.48) / 0.52) + c3 * ((vn[..., None] - 0.48) / 0.52))
        # classic synthwave horizontal slits in the lower half
        slits = np.ones_like(r)
        band = ((dy + R) / 13.0) % 1.0
        lower = dy > -R * 0.10
        slit = ((band < 0.25) & lower)
        slits[slit] = 0.15
        sun_rgb = col * (disc * slits)[..., None]
        self.sun_bgr = np.ascontiguousarray(
            np.clip(sun_rgb[..., ::-1], 0, 255).astype(np.uint8)
        )
        glow_edge = np.clip((260.0 - r) / 50.0, 0.0, 1.0) ** 1.6
        self.sun_glow = np.clip(np.exp(-0.5 * (r / 185.0) ** 2) * glow_edge * 255, 0, 255).astype(np.uint8)

        rng = np.random.default_rng(610)
        stars = np.zeros((H, W, 3), np.uint8)
        star_glow = np.zeros((H, W, 3), np.uint8)
        for _ in range(170):
            x = int(rng.uniform(20, W - 20))
            y = int(rng.uniform(16, int(self.HY) - 10))
            if (x - self.CX) ** 2 + (y - 340) ** 2 < 150 ** 2:
                continue
            b = float(0.18 + 0.72 * rng.random() ** 2)
            col = (0.65 * np.array([1.0, 0.92, 0.80]) + 0.35 * self.grad_x[0, x] / 255.0) * b * 255
            col = np.clip(col, 0, 255).astype(int).tolist()
            rr = 1 if rng.random() < 0.85 else 2
            cv2.circle(stars, (x, y), rr, col, -1, cv2.LINE_AA)
            cv2.circle(star_glow, (x, y), rr + 3, col, -1, cv2.LINE_AA)
        star_glow = cv2.GaussianBlur(star_glow, (0, 0), 4.0)
        self.stars = np.clip(stars.astype(np.int16) + star_glow.astype(np.int16) // 2, 0, 255).astype(np.uint8)

    def _setup_terrain(self):
        j = np.arange(self.NROWS, dtype=np.float32)
        self.zs = (self.Z_NEAR * (self.Z_FAR / self.Z_NEAR) ** (j / (self.NROWS - 1))).astype(np.float32)
        s = self.Z_NEAR / self.zs
        self.base_y = self.HY + self.FOCAL * self.CAM_H / self.zs
        self.scale_h = self.FOCAL / self.zs
        self.halfw = (W * 0.5) * (0.35 + 0.65 * (s ** 0.75))
        self.xworld = np.linspace(-1.0, 1.0, self.NCOLS, dtype=np.float32)

        targets = np.linspace(0.0, 63.0, self.NCOLS)
        bw = np.zeros((self.NCOLS, 64), np.float32)
        for k, t in enumerate(targets):
            i0 = int(np.floor(t))
            i1 = min(63, i0 + 1)
            f = t - i0
            bw[k, i0] = 1 - f
            bw[k, i1] += f
        self.band_weights = bw

        t = j / (self.NROWS - 1)
        far_bgr = np.array([62, 30, 74], np.float32)    # hazy blue-violet BGR
        near_bgr = np.array([17, 11, 19], np.float32)   # deep ink
        self.fill_cols = np.clip(
            1.0 * (1 - t[:, None]) * near_bgr + 1.0 * t[:, None] * far_bgr, 0, 255
        ).astype(np.uint8)

        # static base horizontal grid for the sky, extremely subtle
        self.star_layers = self.stars

    def _geometry(self, f, t):
        idx = np.minimum(self.n_frames - 1, f + np.arange(self.NROWS))
        vals = (self.band_weights @ self.v64[:, idx]).T  # (rows, cols)
        vis = np.clip((vals - 0.08) / 0.82, 0.0, 1.0) ** 1.08
        e = float(self.energy[f])
        pulse = self.beat_pulse(t)
        surge = 0.84 + 0.28 * e + 0.26 * pulse
        hworld = (0.035 + 0.60 * vis) * surge
        # subtle horizontal envelope so one side of the valley can rise higher
        envelope = 0.88 + 0.12 * np.sin(2.2 * self.xworld + 0.17 * t + 0.6)
        hworld *= envelope[None, :]
        top_y = self.base_y[:, None] - self.scale_h[:, None] * hworld
        cam_shift = 0.11 * math.sin(0.52 * t) + 0.035 * math.sin(1.31 * t + 0.8)
        cam_shift += 0.05 * pulse * math.sin(1.8 * t)
        xs = self.CX + (self.xworld[None, :] + cam_shift) * self.halfw[:, None]
        return xs.astype(np.float32), top_y.astype(np.float32)

    def frame(self, f: int) -> np.ndarray:
        f = int(np.clip(f, 0, self.n_frames - 1))
        t = f / FPS
        e = float(self.energy[f])
        b = float(self.bass_abs[f])
        mid = float(self.mid_abs[f])
        pulse = self.beat_pulse(t)
        xs, tops = self._geometry(f, t)
        frame = self.bg.copy()

        # Sun + glow (added before the terrain so the mountains occlude it).
        sx0, sy0 = self.sun_x0, self.sun_y0
        sh, sw = self.sun_bgr.shape[:2]
        sy1, sx1 = min(H, sy0 + sh), min(W, sx0 + sw)
        sun_crop = self.sun_bgr[: sy1 - sy0, : sx1 - sx0]
        frame[sy0:sy1, sx0:sx1] = cv2.add(frame[sy0:sy1, sx0:sx1], sun_crop)
        glow_roi = frame[sy0:sy1, sx0:sx1]
        self.lib._add_mask(glow_roi, self.sun_glow[: sy1 - sy0, : sx1 - sx0], sx0, sx1,
                           gain=0.16 + 0.18 * e + 0.18 * pulse, white=0.25)

        frame = cv2.addWeighted(frame, 1.0, self.stars, 0.68 + 0.12 * float(self.high[f]), 0)
        frame = cv2.addWeighted(frame, 1.0, self.amb_left, 0.10 + 0.16 * e, 0)
        frame = cv2.addWeighted(frame, 1.0, self.amb_right, 0.10 + 0.14 * mid, 0)
        frame = cv2.addWeighted(frame, 1.0, self.amb_horizon, 0.14 + 0.12 * b + 0.22 * pulse, 0)

        ridge_mask = np.zeros((H, W), np.uint8)
        mesh_mask = np.zeros((H, W), np.uint8)
        for j in range(self.NROWS - 1, -1, -1):
            # top ridge (x_j, y_j) plus the vertical skirts down to the bottom.
            top_pts = np.stack([xs[j], tops[j]], axis=1)
            poly = np.vstack([
                top_pts,
                np.array([[xs[j, -1], H + 2], [xs[j, 0], H + 2]], dtype=np.float32),
            ])
            p32 = np.rint(poly).astype(np.int32)
            cv2.fillPoly(frame, [p32], self.fill_cols[j].tolist(), cv2.LINE_AA)
            ridge_val = int(105 + 150 * (1.0 - j / (self.NROWS - 1)))
            cv2.polylines(ridge_mask, [np.rint(top_pts).astype(np.int32)], False,
                          ridge_val, 2, cv2.LINE_AA)

        # Longitudinal mesh lines create the canyon / wireframe read.
        for k in range(1, self.NCOLS, 4):
            pts = np.stack([xs[:, k], tops[:, k]], axis=1)
            cv2.polylines(mesh_mask, [np.rint(pts).astype(np.int32)], False,
                          105, 1, cv2.LINE_AA)
        # A few cross-lines for the nearest 18 rows, to sell the surface contour.
        for j in range(0, 18, 2):
            cv2.polylines(mesh_mask, [np.rint(np.stack([xs[j], tops[j]], axis=1)).astype(np.int32)],
                          False, 95, 1, cv2.LINE_AA)

        self.lib._add_mask(frame, mesh_mask, 0, W, gain=0.48 + 0.14 * pulse, white=0.10)
        self.lib._add_mask(frame, ridge_mask, 0, W, gain=0.80 + 0.17 * pulse, white=0.15)
        self.lib._add_glow_mask(frame, ridge_mask, 0, W, gain=0.72 + 0.20 * pulse, sigma=9.0, white=0.06)
        self.lib._add_glow_mask(frame, ridge_mask, 0, W, gain=0.30, sigma=2.6, white=0.18)

        # Horizon light line.
        frame = cv2.multiply(frame, self.vignette, scale=1.0 / 255.0)
        frame = self.add_grain(frame, f, 0.015)

        # Subtle flight shake.
        zoom = 1.014 + 0.010 * b + 0.020 * pulse
        ang = 0.35 * math.sin(0.53 * t) + 0.10 * math.sin(1.1 * t)
        dx = 6.0 * math.sin(1.35 * t) + 9.0 * pulse * math.sin(6.4 * t)
        dy = 3.0 * math.sin(1.7 * t + 0.6) + 6.0 * pulse * math.sin(7.1 * t + 0.4)
        mat = cv2.getRotationMatrix2D((W / 2, H / 2), ang, zoom)
        mat[0, 2] += dx
        mat[1, 2] += dy
        frame = cv2.warpAffine(frame, mat, (W, H), flags=cv2.INTER_LINEAR,
                               borderMode=cv2.BORDER_REFLECT)
        return self.finish_fades(frame, t)
