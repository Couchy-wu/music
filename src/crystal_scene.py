#!/usr/bin/env python3
"""CRYSTAL SHATTER — a faceted crystal heart that fractures on every beat."""

from __future__ import annotations

import math

import cv2
import numpy as np
from scipy.spatial import Delaunay

from solo_renderer import SoloBase, add_gaussian_mask, base_gradient, make_vignette
from tidal_renderer import FPS, H, W


class CrystalShatterScene(SoloBase):
    CX, CY = 960, 518
    R0 = 230.0

    def __init__(self):
        super().__init__()
        self._setup_background()
        self._setup_shards()
        self._setup_impact()
        self._setup_core_masks()

    def _setup_background(self):
        rgb, u, v = base_gradient(
            [0.0, 0.40, 0.70, 1.0],
            [
                [0.005, 0.007, 0.021],
                [0.010, 0.015, 0.044],
                [0.030, 0.018, 0.068],
                [0.004, 0.004, 0.014],
            ],
            extra_blobs=[
                ([0.035, 0.16, 0.30], 0.27, 0.46, 0.24, 0.25, 0.78),
                ([0.24, 0.055, 0.30], 0.74, 0.45, 0.25, 0.25, 0.80),
                ([0.12, 0.06, 0.30], 0.50, 0.47, 0.25, 0.28, 0.55),
                ([0.19, 0.085, 0.16], 0.50, 0.83, 0.29, 0.11, 0.42),
            ],
        )
        self.bg = np.ascontiguousarray((np.clip(rgb, 0, 1)[..., ::-1] * 255).astype(np.uint8))
        self.amb_left = add_gaussian_mask([0.025, 0.17, 0.30], 0.27, 0.47, 0.25, 0.25, 1.0)
        self.amb_right = add_gaussian_mask([0.23, 0.05, 0.28], 0.74, 0.46, 0.25, 0.25, 1.0)
        self.amb_floor = add_gaussian_mask([0.18, 0.07, 0.19], 0.50, 0.80, 0.29, 0.11, 1.0)

    def _setup_core_masks(self):
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.sqrt((xx - self.CX) ** 2 + (yy - self.CY) ** 2)
        self.core_wide = np.clip(np.exp(-0.5 * (r / 170.0) ** 2) * 255, 0, 255).astype(np.uint8)
        self.core_tight = np.clip(np.exp(-0.5 * (r / 46.0) ** 2) * 255, 0, 255).astype(np.uint8)
        self.core_flare = np.clip(np.exp(-0.5 * (r / 260.0) ** 2) * 255, 0, 255).astype(np.uint8)
        # Faint radial rays behind the crystal.
        rays = np.zeros((H, W), np.uint8)
        rng = np.random.default_rng(447)
        for _ in range(24):
            a = float(rng.uniform(0, 2 * np.pi))
            ln = float(rng.uniform(250, 480))
            p0 = (int(self.CX + math.cos(a) * 80), int(self.CY + math.sin(a) * 80))
            p1 = (int(self.CX + math.cos(a) * ln), int(self.CY + math.sin(a) * ln))
            cv2.line(rays, p0, p1, int(rng.uniform(30, 90)), int(rng.integers(2, 5)), cv2.LINE_AA)
        self.rays_mask = cv2.GaussianBlur(rays, (0, 0), 12.0)

    def _setup_shards(self):
        rng = np.random.default_rng(2287)
        R = self.R0
        pts = [(0.0, 0.0)]
        # boundary → irregular crystal hull
        for k in range(30):
            a = 2.0 * np.pi * k / 30.0 + 0.04 * math.sin(k * 2.1)
            rr = R * (0.955 + 0.045 * math.sin(3 * a + 0.5) + 0.025 * math.sin(5 * a))
            pts.append((rr * math.cos(a), rr * math.sin(a)))
        # interior rings with jitter
        for ring, count in ((0.33, 7), (0.61, 13), (0.80, 18)):
            for k in range(count):
                a = 2.0 * np.pi * k / count + rng.uniform(-0.16, 0.16) + ring * 2.1
                rr = R * ring * rng.uniform(0.88, 1.08)
                pts.append((rr * math.cos(a), rr * math.sin(a)))
        pts = np.asarray(pts, dtype=np.float32)
        tri = Delaunay(pts).simplices
        cs = pts[tri].mean(axis=1)
        keep = np.linalg.norm(cs, axis=1) < R * 1.02
        tri = tri[keep]
        local = pts[tri].copy()
        local -= local.mean(axis=1, keepdims=True)
        centroids = pts[tri].mean(axis=1)
        self.shards_local = local.astype(np.float32)
        self.shards_centroid = centroids.astype(np.float32)
        n = len(tri)
        self.shards_n = n
        rad = np.linalg.norm(centroids, axis=1) / R
        self.shards_radial = (centroids / np.maximum(np.linalg.norm(centroids, axis=1, keepdims=True), 1e-4)).astype(np.float32)
        self.shards_radial[0] = 0.0
        # Per-shard colours from the global horizontal palette, with facets varied.
        base_cols = []
        for c in centroids:
            x = int(np.clip(round(self.CX + c[0]), 0, W - 1))
            col = self.lib.grad_x[0, x].astype(np.float32)
            base_cols.append(col)
        base_cols = np.asarray(base_cols, np.float32)
        lum = rng.uniform(0.28, 0.66, (n, 1)).astype(np.float32)
        val = rng.uniform(0.70, 1.0, (n, 1)).astype(np.float32)
        self.shard_fill = np.clip(base_cols * lum + 255.0 * 0.035 * val, 0, 255).astype(np.uint8)
        self.shard_lum = lum
        # outer shards travel farther; every facet has its own random spin.
        self.shard_disp = (0.48 + 0.85 * rad * rng.uniform(0.7, 1.15, n)).astype(np.float32)
        self.shard_rot = (rng.choice([-1.0, 1.0], n) * rng.uniform(0.25, 1.05, n)).astype(np.float32)
        self.shard_delay = rng.uniform(0.0, 0.045, n).astype(np.float32)
        self.shard_order = np.argsort(centroids[:, 1]).astype(np.int32)
        self.shard_centroid = centroids.astype(np.float32)
        self.impact_resp = rng.uniform(0.70, 1.18, n).astype(np.float32)

    def _setup_impact(self):
        impact = np.zeros(self.n_frames, np.float32)
        for beat, strength in zip(self.beats, self.beat_strength):
            for k in range(45):
                t = k / FPS
                f = int(round(float(beat) * FPS)) + k
                if f >= self.n_frames:
                    break
                attack = min(1.0, t / 0.045)
                env = attack * math.exp(-t / 0.24) * float(strength)
                impact[f] = max(impact[f], env)
        self.impact = np.clip(impact * 1.12, 0.0, 1.3).astype(np.float32)

    def frame(self, f: int) -> np.ndarray:
        f = int(np.clip(f, 0, self.n_frames - 1))
        t = f / FPS
        imp = float(self.impact[f])
        pulse = self.beat_pulse(t)
        e = float(self.energy[f])
        b = float(self.bass_abs[f])
        mid = float(self.mid_abs[f])
        frame = self.bg.copy()
        frame = cv2.addWeighted(frame, 1.0, self.amb_left, 0.12 + 0.19 * e, 0)
        frame = cv2.addWeighted(frame, 1.0, self.amb_right, 0.10 + 0.17 * mid, 0)
        frame = cv2.addWeighted(frame, 1.0, self.amb_floor, 0.04 + 0.13 * b + 0.15 * pulse, 0)

        # Core light, rays and expanding shock rings sit behind the crystal.
        self.lib._add_mask(frame, self.rays_mask, 0, W, gain=0.15 + 0.22 * imp + 0.10 * e)
        self.lib._add_mask(frame, self.core_flare, 0, W, gain=0.10 + 0.28 * imp + 0.10 * e, white=0.28)
        self.lib._add_mask(frame, self.core_wide, 0, W, gain=0.20 + 0.42 * imp + 0.12 * b, white=0.32)
        self._draw_shocks(frame, t)

        # Faceted shards: displacement + rotation collapse back after each beat.
        n = self.shards_n
        blow = np.clip(imp * self.impact_resp, 0.0, 1.45)
        vecs = self.shards_local.copy()
        ca = np.cos(self.shard_rot * blow)
        sa = np.sin(self.shard_rot * blow)
        rx = vecs[:, :, 0] * ca[:, None] - vecs[:, :, 1] * sa[:, None]
        ry = vecs[:, :, 0] * sa[:, None] + vecs[:, :, 1] * ca[:, None]
        disp = blow * self.shard_disp * 165.0
        centers = np.empty_like(self.shards_centroid)
        centers[:, 0] = self.CX + self.shards_centroid[:, 0] + self.shards_radial[:, 0] * disp
        centers[:, 1] = self.CY + self.shards_centroid[:, 1] + self.shards_radial[:, 1] * disp
        verts = np.stack([centers[:, None, 0] + rx, centers[:, None, 1] + ry], axis=-1)
        v32 = np.rint(verts).astype(np.int32)
        edge_mask = np.zeros((H, W), np.uint8)
        # Keep adjacent assembled facets from aliasing into an unreadable fill.
        for i in self.shard_order:
            pts = v32[i]
            col = self.shard_fill[i].astype(np.float32) * (0.82 + 0.22 * imp)
            col = np.clip(col, 0, 255).astype(int).tolist()
            cv2.fillPoly(frame, [pts], col, cv2.LINE_AA)
            cv2.polylines(edge_mask, [pts], True, 255, 2, cv2.LINE_AA)
        self.lib._add_mask(frame, edge_mask, 0, W, gain=0.64 + 0.25 * imp, white=0.28)
        self.lib._add_glow_mask(frame, edge_mask, 0, W, gain=0.44 + 0.20 * imp, sigma=4.0, white=0.10)

        # A central hot star is revealed through the opening gaps.
        self.lib._add_mask(frame, self.core_tight, 0, W, gain=0.26 + 0.62 * imp + 0.14 * pulse, white=0.56)

        frame = cv2.multiply(frame, self.vignette, scale=1.0 / 255.0)
        frame = self.add_grain(frame, f, 0.016)
        # Very light impact zoom.
        zoom = 1.012 + 0.020 * imp + 0.006 * b
        ang = 0.16 * math.sin(0.85 * t)
        dx = 4.0 * imp * math.sin(7.0 * t + 0.7)
        dy = 2.8 * imp * math.sin(5.7 * t + 1.4)
        mat = cv2.getRotationMatrix2D((W / 2, H / 2), ang, zoom)
        mat[0, 2] += dx
        mat[1, 2] += dy
        frame = cv2.warpAffine(frame, mat, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        return self.finish_fades(frame, t)

    def _draw_shocks(self, frame, t):
        active = []
        for beat, strength in zip(self.beats, self.beat_strength):
            dt = t - float(beat)
            if 0.0 <= dt <= 0.85:
                u = dt / 0.85
                active.append((240.0 + 310.0 * (u ** 0.8), (1 - u) ** 2 * float(strength) * 0.50))
        if not active:
            return
        mr = int(max(r for r, _ in active)) + 8
        x0, x1 = max(0, self.CX - mr), min(W, self.CX + mr + 1)
        y0, y1 = max(0, self.CY - mr), min(H, self.CY + mr + 1)
        bw, bh = x1 - x0, y1 - y0
        acc = np.zeros((bh, bw), np.float32)
        for rad, alpha in active:
            tmp = np.zeros((bh, bw), np.uint8)
            cv2.circle(tmp, (self.CX - x0, self.CY - y0), int(round(rad)), 255, 2, cv2.LINE_AA)
            acc += tmp.astype(np.float32) * (alpha / 255.0)
        m = np.clip(acc * 255, 0, 255).astype(np.uint8)
        region = frame[y0:y1, x0:x1]
        self.lib._add_mask(region, m, x0, x1, gain=0.50, white=0.30)
        self.lib._add_glow_mask(region, m, x0, x1, gain=0.38, sigma=6.0, white=0.08)
