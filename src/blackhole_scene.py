#!/usr/bin/env python3
"""PARTICLE BLACK HOLE — a particle accretion disk around a gravity well."""

from __future__ import annotations

import math

import cv2
import numpy as np

from solo_renderer import SoloBase, add_gaussian_mask, base_gradient
from tidal_renderer import FPS, H, W


class BlackHoleScene(SoloBase):
    CX, CY = 960, 524
    R_H = 108.0
    R_IN = 142.0
    R_OUT = 742.0
    TILT = 0.34
    H_BUF, W_BUF = H // 2, W // 2
    NP = 9200

    def __init__(self):
        super().__init__()
        self._setup_background()
        self._setup_particles()
        self._setup_masks()
        self._setup_disk_glow()

    def _setup_background(self):
        rgb, u, v = base_gradient(
            [0.0, 0.44, 0.72, 1.0],
            [
                [0.004, 0.006, 0.019],
                [0.009, 0.013, 0.038],
                [0.018, 0.014, 0.048],
                [0.003, 0.003, 0.011],
            ],
            extra_blobs=[
                ([0.025, 0.075, 0.18], 0.25, 0.48, 0.25, 0.24, 0.55),
                ([0.14, 0.025, 0.17], 0.76, 0.47, 0.25, 0.24, 0.55),
                ([0.08, 0.03, 0.12], 0.50, 0.48, 0.28, 0.26, 0.42),
                ([0.10, 0.05, 0.08], 0.50, 0.51, 0.26, 0.13, 0.28),
            ],
        )
        self.bg = np.ascontiguousarray((np.clip(rgb, 0, 1)[..., ::-1] * 255).astype(np.uint8))
        self.amb_left = add_gaussian_mask([0.025, 0.13, 0.27], 0.25, 0.48, 0.25, 0.25, 1.0)
        self.amb_right = add_gaussian_mask([0.22, 0.04, 0.27], 0.76, 0.47, 0.25, 0.25, 1.0)
        self.amb_core = add_gaussian_mask([0.16, 0.055, 0.23], 0.50, 0.48, 0.27, 0.23, 1.0)

        rng = np.random.default_rng(7711)
        stars = np.zeros((H, W, 3), np.uint8)
        glow = np.zeros_like(stars)
        for _ in range(140):
            x = int(rng.uniform(20, W - 20))
            y = int(rng.uniform(16, H - 20))
            if abs(x - self.CX) < 760 and abs(y - self.CY) < 300:
                continue
            b = float(0.12 + 0.55 * rng.random() ** 2)
            col = (0.6 * np.array([1.0, 0.92, 0.84]) + 0.4 * self.grad_x[0, x] / 255.0) * b * 255
            col = np.clip(col, 0, 255).astype(int).tolist()
            cv2.circle(stars, (x, y), 1, col, -1, cv2.LINE_AA)
            if rng.random() < 0.25:
                cv2.circle(glow, (x, y), 4, col, -1, cv2.LINE_AA)
        glow = cv2.GaussianBlur(glow, (0, 0), 4.0)
        self.stars = np.clip(stars.astype(np.int16) + glow.astype(np.int16) // 2, 0, 255).astype(np.uint8)

    def _setup_particles(self):
        rng = np.random.default_rng(1977)
        n = self.NP
        # Dense inner disk + broad outer field.
        n_inner = int(n * 0.22)
        n_outer = n - n_inner
        r_inner = self.R_IN + (240.0 - self.R_IN) * rng.random(n_inner) ** 1.2
        r_outer = self.R_IN + (self.R_OUT - self.R_IN) * rng.random(n_outer) ** 1.55
        r = np.concatenate([r_inner, r_outer]).astype(np.float32)
        theta = rng.uniform(0.0, 2.0 * np.pi, n).astype(np.float32)
        rng.shuffle(r)
        u = np.clip((r - self.R_IN) / (self.R_OUT - self.R_IN), 0.0, 1.0)
        self.r = r
        self.theta0 = theta
        self.omega = (1.74 * (220.0 / r) ** 1.34).astype(np.float32)
        self.z = (rng.normal(0.0, 1.0, n) * (1.6 + 8.5 * u)).astype(np.float32)
        self.size_jitter = rng.uniform(0.85, 1.15, n).astype(np.float32)
        # Radius colour ramp.
        stops = np.array([0.0, 0.10, 0.25, 0.44, 0.63, 0.82, 1.0], np.float32)
        cols = np.array(
            [
                [255, 247, 230],
                [255, 211, 142],
                [255, 122, 146],
                [255, 72, 204],
                [174, 92, 255],
                [82, 182, 255],
                [27, 68, 160],
            ],
            np.float32,
        )
        rgb = np.stack([np.interp(u, stops, cols[:, c]) for c in range(3)], axis=-1)
        self.colors = rgb[:, ::-1].astype(np.float32)  # BGR
        self.bright0 = (
            (0.35 + 0.65 * (1.0 - u) ** 1.0) * rng.uniform(0.45, 1.20, n)
        ).astype(np.float32)
        self.bright0[u < 0.10] *= 1.28
        # cumulative driven swirl-time
        pulse_arr = np.array([self.beat_pulse(i / FPS) for i in range(self.n_frames)], dtype=np.float32)
        self.pulse_arr = pulse_arr
        integrand = 1.0 + 0.30 * self.bass_abs + 0.14 * self.energy + 0.20 * pulse_arr
        self.swirl = (np.cumsum(integrand) / FPS).astype(np.float32)

    def _setup_masks(self):
        # Central shadow ring, computed on a square ROI around the hole.
        self.SH = 214
        yy, xx = np.mgrid[0:2 * self.SH, 0:2 * self.SH].astype(np.float32)
        self.sh_c = self.SH
        dx = xx - self.SH
        dy = yy - self.SH
        r = np.sqrt(dx * dx + dy * dy)
        self.sh_matte = np.clip((self.R_H - r + 1.2) / 2.4, 0.0, 1.0).astype(np.float32)
        self.ring_photon = np.clip(np.exp(-((r - self.R_H - 3.6) / 2.6) ** 2) * 255, 0, 255).astype(np.uint8)
        self.ring_lens = np.clip(
            np.exp(-((r - self.R_H - 24.0) / 21.0) ** 2) * 0.42 * 255, 0, 255
        ).astype(np.uint8)
        self.ring_outer = np.clip(
            np.exp(-((r - self.R_H - 70.0) / 45.0) ** 2) * 0.16 * 255, 0, 255
        ).astype(np.uint8)
        # Fade to zero before the ROI edge (no seams).
        edge = np.clip((self.SH - 2 - r) / 40.0, 0.0, 1.0)
        self.ring_lens = (self.ring_lens.astype(np.float32) * edge).astype(np.uint8)
        self.ring_outer = (self.ring_outer.astype(np.float32) * edge).astype(np.uint8)
        # Inner glow halo that sits behind the shadow.
        self.ring_glow = cv2.GaussianBlur(self.ring_photon, (0, 0), 9.0)
        self.ring_glow = (self.ring_glow.astype(np.float32) * edge).astype(np.uint8)
        # Very subtle cold glow behind the whole accretion disk.
        self.disk_aura = add_gaussian_mask([0.20, 0.07, 0.24], 0.50, 0.49, 0.42, 0.23, 1.0)

        # Twin narrow polar jets: faint, wavy cones of light escaping the poles.
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        ady = np.abs(yy - self.CY)
        wave_x = self.CX + 13.0 * np.sin(ady * 0.021) + 7.0 * np.sin(ady * 0.047 + 1.3)
        width = 6.0 + ady * 0.085
        jet = np.exp(-0.5 * ((xx - wave_x) / width) ** 2)
        jet *= np.clip((ady - self.R_H - 4.0) / 26.0, 0.0, 1.0)
        jet *= np.clip(1.0 - ady / 430.0, 0.0, 1.0) ** 1.6
        jet *= 0.50 + 0.50 * (0.5 + 0.5 * np.sin(ady * 0.068 + 0.8)) ** 2
        self.jet_mask = np.clip(jet * 255, 0, 255).astype(np.uint8)

    def _setup_disk_glow(self):
        """Smooth luminous radial profile under the particle layer."""
        bh, bw = self.H_BUF, self.W_BUF
        yy, xx = np.mgrid[0:bh, 0:bw].astype(np.float32)
        dx = xx * 2.0 - self.CX
        dy = (yy * 2.0 - self.CY) / self.TILT
        rr = np.sqrt(dx * dx + dy * dy)
        prof = 0.62 * np.exp(-0.5 * ((rr - 182.0) / 82.0) ** 2)
        prof += 0.27 * np.exp(-0.5 * ((rr - 380.0) / 175.0) ** 2)
        theta = np.arctan2(dy, dx)
        arms = 0.66 + 0.34 * (0.5 + 0.5 * np.cos(2.0 * theta - 4.4 * np.log(np.maximum(rr, 1.0) / self.R_IN))) ** 2
        prof *= arms
        prof *= np.clip((rr - 138.0) / 36.0, 0.0, 1.0)
        prof *= np.clip((self.R_OUT + 20.0 - rr) / 100.0, 0.0, 1.0)
        stops = np.array([0.0, 0.10, 0.25, 0.44, 0.63, 0.82, 1.0], np.float32)
        cols = np.array(
            [
                [255, 247, 230],
                [255, 211, 142],
                [255, 122, 146],
                [255, 72, 204],
                [174, 92, 255],
                [82, 182, 255],
                [27, 68, 160],
            ],
            np.float32,
        )
        u = np.clip((rr - self.R_IN) / (self.R_OUT - self.R_IN), 0.0, 1.0)
        rgb = np.stack([np.interp(u, stops, cols[:, c]) for c in range(3)], axis=-1)
        low = rgb * prof[..., None]
        low = cv2.GaussianBlur(low, (0, 0), 2.5)
        low = np.clip(low, 0, 255).astype(np.uint8)
        full = cv2.resize(low, (W, H), interpolation=cv2.INTER_CUBIC)
        self.disk_glow = np.ascontiguousarray(full[..., ::-1])

    def _splat(self, x, y, w, cols):
        """Bilinear splat of particles into a half-resolution float buffer."""
        bh, bw = self.H_BUF, self.W_BUF
        buf = np.zeros((bh * bw, 3), np.float32)
        x0 = np.floor(x).astype(np.int32)
        y0 = np.floor(y).astype(np.int32)
        fx = (x - x0).astype(np.float32)
        fy = (y - y0).astype(np.float32)
        valid = (x0 >= 0) & (x0 < bw - 1) & (y0 >= 0) & (y0 < bh - 1)
        if not np.any(valid):
            return buf.reshape(bh, bw, 3)
        x0, y0, fx, fy, w, cols = x0[valid], y0[valid], fx[valid], fy[valid], w[valid], cols[valid]
        for dx, dy, ww in (
            (0, 0, (1 - fx) * (1 - fy)),
            (1, 0, fx * (1 - fy)),
            (0, 1, (1 - fx) * fy),
            (1, 1, fx * fy),
        ):
            idx = (y0 + dy) * bw + (x0 + dx)
            wt = w * ww
            for c in range(3):
                buf[:, c] += np.bincount(idx, weights=wt * cols[:, c], minlength=bh * bw)
        return buf.reshape(bh, bw, 3)

    def _add_buffer(self, frame, buf, x, gain_core, gain_glow):
        core = cv2.GaussianBlur(buf, (0, 0), 0.55)
        soft = cv2.GaussianBlur(buf, (0, 0), 3.2)
        core = cv2.resize(core, (W, H), interpolation=cv2.INTER_CUBIC)
        soft = cv2.resize(soft, (W, H), interpolation=cv2.INTER_CUBIC)
        c8 = np.clip(core * gain_core, 0, 255).astype(np.uint8)
        s8 = np.clip(soft * gain_glow, 0, 255).astype(np.uint8)
        frame[...] = cv2.add(frame, s8)
        frame[...] = cv2.add(frame, c8)

    def _draw_center(self, frame, t, f):
        pulse = float(self.pulse_arr[f])
        e = float(self.energy[f])
        b = float(self.bass_abs[f])
        h = self.SH
        y0, y1 = self.CY - h, self.CY + h
        x0, x1 = self.CX - h, self.CX + h
        roi = frame[y0:y1, x0:x1]
        # Absorb everything behind the event horizon.
        matte = self.sh_matte[..., None]
        roi[...] = np.clip(roi.astype(np.float32) * (1.0 - 0.985 * matte), 0, 255).astype(np.uint8)
        self.lib._add_mask(roi, self.ring_outer, x0, x1, gain=0.24 + 0.18 * b + 0.12 * pulse, white=0.26)
        self.lib._add_mask(roi, self.ring_lens, x0, x1, gain=0.35 + 0.20 * e + 0.18 * pulse, white=0.30)
        self.lib._add_mask(roi, self.ring_glow, x0, x1, gain=0.32 + 0.22 * e + 0.20 * pulse, white=0.15)
        self.lib._add_mask(roi, self.ring_photon, x0, x1, gain=0.88 + 0.20 * pulse, white=0.55)
        # A crisp bright arc on the left side of the photon ring.
        yy, xx = np.mgrid[0:2 * h, 0:2 * h].astype(np.float32)
        dx, dy = xx - h, yy - h
        r = np.sqrt(dx * dx + dy * dy)
        th = np.arctan2(dy, dx)
        arc = np.exp(-((r - self.R_H - 5.0) / 3.0) ** 2) * np.clip((np.cos(th - 2.7) - 0.25) / 0.55, 0, 1) ** 1.5
        arc = np.clip(arc * 255, 0, 255).astype(np.uint8)
        self.lib._add_mask(roi, arc, x0, x1, gain=0.42 + 0.20 * pulse, white=0.75)

    def _draw_shocks(self, frame, t, f):
        active = []
        for beat, strength in zip(self.beats, self.beat_strength):
            dt = t - float(beat)
            if 0.0 <= dt <= 0.95:
                u = dt / 0.95
                rad = 165.0 + 590.0 * (u ** 0.80)
                active.append((rad, (1 - u) ** 2 * float(strength) * 0.52))
        if not active:
            return
        maxr = int(max(r for r, _ in active)) + 10
        x0, x1 = max(0, self.CX - maxr), min(W, self.CX + maxr + 1)
        y0, y1 = max(0, self.CY - maxr), min(H, self.CY + maxr + 1)
        bw, bh = x1 - x0, y1 - y0
        acc = np.zeros((bh, bw), np.float32)
        for rad, alpha in active:
            tmp = np.zeros((bh, bw), np.uint8)
            cv2.ellipse(tmp, (self.CX - x0, self.CY - y0),
                        (int(round(rad)), max(1, int(round(rad * self.TILT)))),
                        0, 0, 360, 255, 2, cv2.LINE_AA)
            acc += tmp.astype(np.float32) * (alpha / 255.0)
        m = np.clip(acc * 255, 0, 255).astype(np.uint8)
        region = frame[y0:y1, x0:x1]
        self.lib._add_mask(region, m, x0, x1, gain=0.62, white=0.30)
        self.lib._add_glow_mask(region, m, x0, x1, gain=0.46, sigma=6.0, white=0.10)

    def frame(self, f: int) -> np.ndarray:
        f = int(np.clip(f, 0, self.n_frames - 1))
        t = f / FPS
        e = float(self.energy[f])
        b = float(self.bass_abs[f])
        mid = float(self.mid_abs[f])
        on = float(self.onset_raw[f])
        pulse = float(self.pulse_arr[f])
        frame = self.bg.copy()
        frame = cv2.addWeighted(frame, 1.0, self.amb_left, 0.04 + 0.07 * e, 0)
        frame = cv2.addWeighted(frame, 1.0, self.amb_right, 0.04 + 0.07 * mid, 0)
        frame = cv2.addWeighted(frame, 1.0, self.amb_core, 0.035 + 0.06 * b + 0.08 * pulse, 0)
        frame = cv2.addWeighted(frame, 1.0, self.stars, 0.50 + 0.08 * float(self.high[f]), 0)
        frame = cv2.addWeighted(frame, 1.0, self.disk_aura, 0.035 + 0.06 * e + 0.05 * pulse, 0)
        frame = cv2.addWeighted(frame, 1.0, self.disk_glow, 0.14 + 0.08 * e + 0.06 * b + 0.12 * pulse, 0)
        self.lib._add_mask(frame, self.jet_mask, 0, W,
                           gain=0.18 + 0.28 * float(self.high[f]) + 0.18 * pulse, white=0.26)
        self.lib._add_glow_mask(frame, self.jet_mask, 0, W,
                                gain=0.16 + 0.20 * float(self.high[f]) + 0.12 * pulse,
                                sigma=11.0, white=0.08)

        # Particle positions.
        theta = self.theta0 + self.omega * self.swirl[f]
        rcur = self.r * (1.0 + 0.016 * b + 0.022 * pulse + 0.012 * np.sin(3.0 * theta + 0.7 * t))
        px = self.CX + np.cos(theta) * rcur
        y_plane = np.sin(theta) * rcur
        py = self.CY + y_plane * self.TILT + self.z * (1.0 + 0.5 * b)
        # Sweep density and headlights around the rotation.
        clump = 0.28 + 0.72 * (0.5 + 0.5 * np.cos(2.0 * theta - 4.6 * np.log(self.r / self.R_IN))) ** 1.35
        brightness = self.bright0 * clump * (0.82 + 0.28 * e + 0.26 * on + 0.48 * pulse)
        # Particles in front of the singularity render after the event horizon.
        front = y_plane > 0.0
        bx = px * 0.5
        by = py * 0.5
        back_buf = self._splat(
            bx[~front], by[~front], (brightness[~front] * 0.32),
            self.colors[~front],
        )
        front_buf = self._splat(
            bx[front], by[front], (brightness[front] * 0.34),
            self.colors[front],
        )
        self._add_buffer(frame, back_buf, 0, 1.15, 1.85)
        # Inner accretion arcs behind/beside the shadow.
        arc_mask = np.zeros((H, W), np.uint8)
        for k in range(3):
            st = (t * (11.0 + k * 2.0) + k * 120.0) % 360.0
            cv2.ellipse(arc_mask, (self.CX, self.CY), (204, int(round(204 * self.TILT))), 0,
                        st, st + 58, 255, 4, cv2.LINE_AA)
        self.lib._add_glow_mask(frame, arc_mask, 0, W, gain=0.38 + 0.12 * pulse, sigma=12.0, white=0.10)
        self.lib._add_mask(frame, arc_mask, 0, W, gain=0.42 + 0.18 * pulse, white=0.28)

        self._draw_shocks(frame, t, f)
        self._draw_center(frame, t, f)
        self._add_buffer(frame, front_buf, 0, 1.15, 1.85)

        frame = cv2.multiply(frame, self.vignette, scale=1.0 / 255.0)
        frame = self.add_grain(frame, f, 0.016)

        zoom = 1.012 + 0.008 * b + 0.022 * pulse
        ang = 0.22 * math.sin(0.46 * t + 0.3)
        dx = 4.0 * math.sin(0.9 * t) + 10.0 * pulse * math.sin(6.4 * t + 0.2)
        dy = 2.6 * math.sin(1.2 * t + 0.8) + 6.0 * pulse * math.sin(7.1 * t + 1.0)
        mat = cv2.getRotationMatrix2D((W / 2, H / 2), ang, zoom)
        mat[0, 2] += dx
        mat[1, 2] += dy
        frame = cv2.warpAffine(frame, mat, (W, H), flags=cv2.INTER_LINEAR,
                               borderMode=cv2.BORDER_REFLECT)
        return self.finish_fades(frame, t)
