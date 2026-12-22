#!/usr/bin/env python3
"""VOXEL PLANET — a rotating block-built world that lifts with the bass."""

from __future__ import annotations

import math

import cv2
import numpy as np

from solo_renderer import SoloBase, add_gaussian_mask, base_gradient
from tidal_renderer import FPS, H, W


class VoxelPlanetScene(SoloBase):
    CX, CY = 960, 520
    GW, GH = 480, 270
    CELL = 4
    RLOW = 92.0
    CXL, CYL = 240.0, 130.0

    def __init__(self):
        super().__init__()
        self._setup_background()
        self._setup_planet()
        self._setup_events()

    def _setup_background(self):
        rgb, u, v = base_gradient(
            [0.0, 0.44, 0.72, 1.0],
            [
                [0.004, 0.006, 0.020],
                [0.009, 0.012, 0.038],
                [0.018, 0.014, 0.052],
                [0.003, 0.003, 0.012],
            ],
            extra_blobs=[
                ([0.03, 0.11, 0.26], 0.25, 0.44, 0.27, 0.26, 0.68),
                ([0.22, 0.04, 0.27], 0.77, 0.44, 0.27, 0.26, 0.68),
                ([0.08, 0.055, 0.20], 0.50, 0.50, 0.29, 0.28, 0.45),
                ([0.18, 0.08, 0.15], 0.50, 0.84, 0.31, 0.11, 0.35),
            ],
        )
        self.bg = np.ascontiguousarray((np.clip(rgb, 0, 1)[..., ::-1] * 255).astype(np.uint8))
        self.amb_left = add_gaussian_mask([0.02, 0.12, 0.26], 0.25, 0.44, 0.27, 0.26, 1.0)
        self.amb_right = add_gaussian_mask([0.22, 0.04, 0.27], 0.77, 0.44, 0.27, 0.26, 1.0)
        self.amb_core = add_gaussian_mask([0.08, 0.055, 0.20], 0.50, 0.50, 0.28, 0.27, 1.0)
        rng = np.random.default_rng(2029)
        stars = np.zeros((H, W, 3), np.uint8)
        glow = np.zeros_like(stars)
        for _ in range(220):
            x = int(rng.uniform(18, W - 18))
            y = int(rng.uniform(14, H - 18))
            if (x - self.CX) ** 2 + (y - self.CY) ** 2 < 405 ** 2:
                continue
            b = float(0.14 + 0.72 * rng.random() ** 2)
            col = (0.62 * np.array([1.0, 0.94, 0.86]) + 0.38 * self.grad_x[0, x] / 255.0) * b * 255
            col = np.clip(col, 0, 255).astype(int).tolist()
            rr = 1 if rng.random() < 0.85 else 2
            cv2.circle(stars, (x, y), rr, col, -1, cv2.LINE_AA)
            if rng.random() < 0.20:
                cv2.circle(glow, (x, y), rr + 3, col, -1, cv2.LINE_AA)
                if rr == 2:
                    cv2.line(stars, (x - 4, y), (x + 4, y), [int(c * 0.5) for c in col], 1, cv2.LINE_AA)
                    cv2.line(stars, (x, y - 4), (x, y + 4), [int(c * 0.5) for c in col], 1, cv2.LINE_AA)
        glow = cv2.GaussianBlur(glow, (0, 0), 4.0)
        self.stars = np.clip(stars.astype(np.int16) + glow.astype(np.int16) // 2, 0, 255).astype(np.uint8)

        # Planet halo masks at full resolution.
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        rr = np.sqrt((xx - self.CX) ** 2 + (yy - self.CY) ** 2)
        Rfull = self.RLOW * 4.0
        wide = np.exp(-0.5 * ((rr - Rfull - 12.0) / 78.0) ** 2)
        tight = np.exp(-0.5 * ((rr - Rfull - 3.0) / 15.0) ** 2)
        edge = np.clip((rr - Rfull + 30.0) / 30.0, 0.0, 1.0)
        self.halo_wide = np.clip(wide * edge * 255, 0, 255).astype(np.uint8)
        self.halo_tight = np.clip(tight * 255, 0, 255).astype(np.uint8)

    def _setup_planet(self):
        rng = np.random.default_rng(774)
        nlat = 70
        lats = np.linspace(-math.pi * 0.49, math.pi * 0.49, nlat)
        pts = []
        for i, lat in enumerate(lats):
            nlon = max(8, int(round(172.0 * math.cos(lat))))
            lon = (np.arange(nlon, dtype=np.float32) + 0.5) / nlon * 2.0 * np.pi
            lon += (i % 2) * math.pi / nlon
            cl = math.cos(lat)
            pts.append(np.stack([cl * np.cos(lon), np.full(nlon, math.sin(lat), np.float32), cl * np.sin(lon)], axis=1))
        pts = np.vstack(pts).astype(np.float32)
        # Normalize to the unit sphere.
        pts /= np.linalg.norm(pts, axis=1, keepdims=True)
        x, y, z = pts[:, 0], pts[:, 1], pts[:, 2]
        lat = np.arcsin(np.clip(y, -1.0, 1.0)).astype(np.float32)
        self._pts_local = pts
        self._n_of_pts = len(pts)

        # 3-D continental noise (analytic, so it rotates with the planet).
        n = 0.64 * np.sin(2.15 * x + 0.4) * np.sin(1.86 * y + 1.1) * np.sin(2.05 * z + 0.7)
        n += 0.36 * np.sin(3.75 * x + 1.4 * z + 0.5) * np.sin(3.05 * y - 0.9 * z - 0.2)
        n += 0.19 * np.sin(6.6 * x - 2.5 * y + 1.3) * np.sin(5.5 * z + 2.1 * y + 0.4)
        n += 0.06 * np.sin(12.0 * x + 3.0 * z + 0.8) * np.sin(10.0 * y - 4.0 * x + 0.2)
        lo, hi = np.percentile(n, [12.0, 90.0])
        self._nlo, self._nhi = float(lo), float(hi)
        n01 = np.clip((n - lo) / (hi - lo), 0.0, 1.0).astype(np.float32)
        self._n01 = n01
        land = np.clip((n01 - 0.50) / 0.34, 0.0, 1.0) ** 1.05
        self._land = land.astype(np.float32)
        peak = np.clip((n01 - 0.79) / 0.21, 0.0, 1.0)
        height = 0.012 + 0.135 * land + 0.055 * peak
        ice = np.clip((np.abs(lat) - 1.43) / 0.10, 0.0, 1.0)
        height += 0.035 * ice
        self._base_height = height.astype(np.float32)
        self._ice = ice.astype(np.float32)

        # Palette: deep navy ocean, teal shelves, violet/pink land, gold peaks.
        oc1 = np.array([6, 18, 52], np.float32)
        oc2 = np.array([25, 115, 180], np.float32)
        sh = np.clip(n01 * 1.08, 0, 1)[..., None]
        rgb = oc1[None, :] * (1 - sh) + oc2[None, :] * sh ** 1.4
        l1 = np.array([64, 44, 150], np.float32)
        l2 = np.array([229, 74, 182], np.float32)
        l3 = np.array([255, 198, 125], np.float32)
        lh = land[..., None]
        land_col = l1[None, :] * (1 - lh) + l2[None, :] * lh
        pk = (peak ** 1.2)[..., None]
        land_col = land_col * (1 - 0.44 * pk) + l3[None, :] * (0.44 * pk)
        rgb = rgb * (1 - land[..., None]) + land_col * land[..., None]
        icemask = (ice ** 1.3)[..., None]
        rgb = rgb * (1 - 0.80 * icemask) + np.array([132, 192, 240], np.float32)[None, :] * (0.80 * icemask)
        self._rgb = np.ascontiguousarray(np.clip(rgb, 0, 255).astype(np.float32)[:, ::-1])

        # Sparse glowing settlements on the land.
        self._lights = ((rng.random(len(pts)) < (0.02 + 0.09 * land)) & (land > 0.48) & (ice < 0.2)).astype(np.float32)
        self._light_phase = rng.uniform(0, 2 * np.pi, len(pts)).astype(np.float32)
        self._light_amp = rng.uniform(0.45, 1.0, len(pts)).astype(np.float32)
        self._tile_rand = rng.random((self.GH // self.CELL, self.GW // self.CELL)).astype(np.float32)
        # Flow clock drives camera rotation and speeds up with the groove.
        pulse_arr = np.array([self.beat_pulse(i / FPS) for i in range(self.n_frames)], np.float32)
        self.flow = (np.cumsum(1.0 + 0.28 * self.bass_abs + 0.10 * self.energy + 0.16 * pulse_arr) / FPS).astype(np.float32)

    def _setup_events(self):
        rng = np.random.default_rng(8812)
        self.debris_events = []
        for beat, strength in zip(self.beats, self.beat_strength):
            n = int(round(5 + 10 * float(strength)))
            ang = rng.uniform(0, 2 * np.pi, n).astype(np.float32)
            life = rng.uniform(0.55, 1.35, n).astype(np.float32)
            speed = rng.uniform(22, 100, n).astype(np.float32)
            delay = rng.uniform(0.0, 0.05, n).astype(np.float32)
            size = rng.integers(1, 3, n).astype(np.int32)
            self.debris_events.append((float(beat), float(strength), ang, life, speed, delay, size))

    def _rasterize(self, f, t):
        e = float(self.energy[f])
        b = float(self.bass_abs[f])
        high = float(self.high[f])
        pulse = self.beat_pulse(t)
        c = self.CELL
        ncols, nrows = self.GW // c, self.GH // c
        gx = ((np.arange(ncols, dtype=np.float32) + 0.5) * c - self.CXL) / self.RLOW
        gy = -((np.arange(nrows, dtype=np.float32) + 0.5) * c - self.CYL) / self.RLOW
        GX, GY = np.meshgrid(gx, gy)
        rr2 = GX * GX + GY * GY
        inside = rr2 <= 1.0
        zc = np.sqrt(np.clip(1.0 - rr2, 0.0, 1.0))
        # Inverse-rotate visible sphere directions back into the planet's
        # texture frame, then evaluate the 3-D continental field.
        rot = 0.45 + 0.35 * self.flow[f]
        cr, sr = math.cos(rot), math.sin(rot)
        ct, st = math.cos(0.34), math.sin(0.34)
        y1 = ct * GY + st * zc
        z1 = -st * GY + ct * zc
        lx = cr * GX - sr * z1
        ly = y1
        lz = sr * GX + cr * z1
        n = 0.64 * np.sin(2.15 * lx + 0.4) * np.sin(1.86 * ly + 1.1) * np.sin(2.05 * lz + 0.7)
        n += 0.36 * np.sin(3.75 * lx + 1.4 * lz + 0.5) * np.sin(3.05 * ly - 0.9 * lz - 0.2)
        n += 0.19 * np.sin(6.6 * lx - 2.5 * ly + 1.3) * np.sin(5.5 * lz + 2.1 * ly + 0.4)
        n += 0.06 * np.sin(12.0 * lx + 3.0 * lz + 0.8) * np.sin(10.0 * ly - 4.0 * lx + 0.2)
        n01 = np.clip((n - self._nlo) / (self._nhi - self._nlo), 0.0, 1.0)
        land = np.clip((n01 - 0.50) / 0.34, 0.0, 1.0) ** 1.05
        peak = np.clip((n01 - 0.79) / 0.21, 0.0, 1.0)
        lat = np.arcsin(np.clip(ly, -1.0, 1.0))
        ice = np.clip((np.abs(lat) - 1.43) / 0.10, 0.0, 1.0)

        oc1 = np.array([6, 18, 52], np.float32)
        oc2 = np.array([26, 150, 216], np.float32)
        sh = np.clip(n01 * 1.10, 0, 1)[..., None]
        rgb = oc1 * (1 - sh) + oc2 * sh ** 1.35
        l1 = np.array([58, 46, 180], np.float32)
        l2 = np.array([243, 62, 172], np.float32)
        l3 = np.array([255, 203, 116], np.float32)
        land_col = l1 * (1 - land[..., None]) + l2 * land[..., None]
        pk = (peak ** 1.25)[..., None]
        land_col = land_col * (1 - 0.54 * pk) + l3 * (0.54 * pk)
        rgb = rgb * (1 - land[..., None]) + land_col * land[..., None]
        icemask = (ice ** 1.2)[..., None] * 0.66
        rgb = rgb * (1 - icemask) + np.array([152, 218, 255], np.float32) * icemask
        rgb = rgb[..., ::-1]  # RGB compositing → BGR frame
        # Raised land catches extra light; audio makes those ridges glow slightly.
        rgb *= (0.94 + 0.13 * e + 0.11 * pulse) * (1.0 + 0.15 * land[..., None])
        # Studio light from upper-left/front.
        L = np.array([-0.34, 0.56, 0.755], np.float32)
        L /= np.linalg.norm(L)
        diff = np.clip(GX * L[0] + GY * L[1] + zc * L[2], 0.0, 1.0)
        shade = 0.60 + 0.58 * diff ** 0.8
        spec = diff ** 10
        cols = rgb * shade[..., None]
        cols += spec[..., None] * np.array([232, 246, 255], np.float32) * (0.075 + 0.06 * pulse)
        # Scattered illuminated tiles twinkle with the treble.
        lights = (self._tile_rand < (0.018 + 0.075 * land)) & (land > 0.48) & (ice < 0.2)
        tw = 0.5 + 0.5 * np.sin(self._tile_rand * 47.0 + t * 2.8 + 0.3 * np.sin(t * 0.7))
        mix = np.clip(lights.astype(np.float32) * (0.18 + 0.40 * high + 0.18 * pulse) * (0.4 + 0.6 * tw), 0.0, 0.55)
        cols = cols * (1 - mix[..., None]) + np.array([156, 225, 255], np.float32) * mix[..., None]
        cols = np.clip(cols, 0, 255).astype(np.uint8)

        # Each cell becomes a 3×3 block inside a 4×4 tile: a clean voxel mosaic.
        grid = np.zeros((self.GH, self.GW, 3), np.float32)
        ys, xs = np.where(inside)
        cc = cols[ys, xs]
        for dy in range(c - 1):
            for dx in range(c - 1):
                grid[ys * c + dy, xs * c + dx] = cc
        return grid.astype(np.uint8)

    def _draw_debris(self, grid, t):
        for beat, strength, ang, life, speed, delay, size in self.debris_events:
            elapsed = t - beat
            if elapsed <= 0.0 or elapsed > 1.45:
                continue
            for j in range(len(ang)):
                d = elapsed - float(delay[j])
                if d <= 0.0 or d >= float(life[j]):
                    continue
                prog = d / float(life[j])
                rr = self.RLOW * 1.03 + float(speed[j]) * d
                cx = int(round(self.CXL + math.cos(float(ang[j])) * rr))
                cy = int(round(self.CYL + math.sin(float(ang[j])) * rr * 0.84))
                if not (2 <= cx < self.GW - 4 and 2 <= cy < self.GH - 4):
                    continue
                alpha = (1 - prog) ** 1.3 * strength
                sx = int(size[j]) + 1
                xi = int(np.clip(round((float(ang[j]) / (2 * math.pi)) * (W - 1)), 0, W - 1))
                col = (self.grad_x[0, xi] * (0.45 + 0.55 * alpha)).astype(np.uint8)
                grid[cy:cy + sx, cx:cx + sx] = col
                # small trailing echo
                if sx > 2:
                    grid[max(0, cy - 2):cy, max(0, cx + sx):cx + sx + 2] = (
                        col.astype(np.float32) * 0.45
                    ).astype(np.uint8)
        return grid

    def frame(self, f: int) -> np.ndarray:
        f = int(np.clip(f, 0, self.n_frames - 1))
        t = f / FPS
        e = float(self.energy[f])
        b = float(self.bass_abs[f])
        mid = float(self.mid_abs[f])
        high = float(self.high[f])
        pulse = self.beat_pulse(t)
        frame = self.bg.copy()
        frame = cv2.addWeighted(frame, 1.0, self.amb_left, 0.09 + 0.15 * e, 0)
        frame = cv2.addWeighted(frame, 1.0, self.amb_right, 0.09 + 0.15 * mid, 0)
        frame = cv2.addWeighted(frame, 1.0, self.amb_core, 0.08 + 0.12 * b + 0.14 * pulse, 0)
        frame = cv2.addWeighted(frame, 1.0, self.stars, 0.62 + 0.12 * high, 0)
        self.lib._add_mask(frame, self.halo_wide, 0, W, gain=0.24 + 0.16 * e + 0.16 * pulse, white=0.08)
        self.lib._add_mask(frame, self.halo_tight, 0, W, gain=0.30 + 0.18 * e + 0.22 * pulse, white=0.18)

        grid = self._rasterize(f, t)
        grid = self._draw_debris(grid, t)
        planet = cv2.resize(grid, (W, H), interpolation=cv2.INTER_NEAREST)
        glow = cv2.GaussianBlur(planet, (0, 0), 15.0)
        planet_mask = (grid.max(axis=2) > 0).astype(np.uint8) * 255
        planet_mask = cv2.resize(planet_mask, (W, H), interpolation=cv2.INTER_NEAREST)
        mf = (planet_mask.astype(np.float32) / 255.0)[..., None]
        # Glow adds new light around the silhouette; the planet itself is then
        # composited opaque so its palette is not washed out by additive light.
        frame = cv2.addWeighted(frame, 1.0, glow, 0.34 + 0.12 * pulse, 0)
        frame = np.clip(frame.astype(np.float32) * (1.0 - mf) + planet.astype(np.float32) * mf,
                        0, 255).astype(np.uint8)
        frame = cv2.multiply(frame, self.vignette, scale=1.0 / 255.0)
        frame = self.add_grain(frame, f, 0.014)
        zoom = 1.012 + 0.008 * b + 0.020 * pulse
        ang = 0.22 * math.sin(0.44 * t + 0.3)
        dx = 4.0 * math.sin(0.85 * t) + 8.0 * pulse * math.sin(6.3 * t + 0.4)
        dy = 2.5 * math.sin(1.1 * t + 0.7) + 5.0 * pulse * math.sin(7.1 * t + 1.1)
        mat = cv2.getRotationMatrix2D((W / 2, H / 2), ang, zoom)
        mat[0, 2] += dx
        mat[1, 2] += dy
        frame = cv2.warpAffine(frame, mat, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        return self.finish_fades(frame, t)
