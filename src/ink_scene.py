#!/usr/bin/env python3
"""INK & SMOKE — luminous colour clouds pushed by an audio-driven curl flow."""

from __future__ import annotations

import math

import cv2
import numpy as np

from solo_renderer import SoloBase, add_gaussian_mask, base_gradient
from tidal_renderer import FPS, H, W


class InkSmokeScene(SoloBase):
    BW, BH = 480, 270

    def __init__(self):
        super().__init__()
        self._setup()
        self._reset()

    def _reset(self):
        self._buf = np.zeros((self.BH, self.BW, 3), np.float32)
        self._last = -1

    def _setup(self):
        yy, xx = np.mgrid[0:self.BH, 0:self.BW].astype(np.float32)
        self._xg, self._yg = xx, yy
        self._cx, self._cy = self.BW * 0.5, self.BH * 0.5
        self._pal = self.lib.grad_u8[0, :, :].astype(np.float32) / 255.0
        rng = np.random.default_rng(3181)
        self._sources = []
        xs = [0.14, 0.24, 0.34, 0.44, 0.54, 0.64, 0.74, 0.84, 0.92]
        for i, xf in enumerate(xs):
            self._sources.append(
                dict(
                    xf=xf,
                    phase=rng.uniform(0, 2 * np.pi),
                    wobble=rng.uniform(0.022, 0.052),
                    rate=rng.uniform(0.42, 0.84),
                    radius=rng.uniform(4.0, 7.0),
                    amp=rng.uniform(0.75, 1.20),
                    palette_i=0.04 + 0.92 * i / (len(xs) - 1) + rng.uniform(-0.025, 0.025),
                )
            )
        rgb, u, v = base_gradient(
            [0.0, 0.45, 0.72, 1.0],
            [
                [0.004, 0.006, 0.021],
                [0.008, 0.011, 0.035],
                [0.012, 0.011, 0.045],
                [0.003, 0.003, 0.012],
            ],
            extra_blobs=[
                ([0.025, 0.09, 0.21], 0.25, 0.58, 0.27, 0.30, 0.58),
                ([0.17, 0.03, 0.21], 0.76, 0.57, 0.27, 0.30, 0.56),
                ([0.055, 0.045, 0.16], 0.50, 0.66, 0.28, 0.30, 0.48),
            ],
        )
        self.bg = np.ascontiguousarray((np.clip(rgb, 0, 1)[..., ::-1] * 255).astype(np.uint8))
        # A dark floating haze at the top and a subtle floor wash.
        self.bottom_glow = add_gaussian_mask([0.09, 0.035, 0.14], 0.5, 0.86, 0.43, 0.13, 1.0)
        self.top_glow = add_gaussian_mask([0.035, 0.09, 0.18], 0.5, 0.10, 0.42, 0.16, 1.0)

    def _flow(self, t, f):
        xg, yg = self._xg, self._yg
        e = float(self.energy[f])
        b = float(self.bass_abs[f])
        on = float(self.onset_raw[f])
        pulse = self.beat_pulse(t)
        psi = np.sin(0.027 * xg + 0.26 * t + 1.5 * np.sin(0.019 * yg - 0.21 * t))
        psi += 0.70 * np.sin(0.033 * yg - 0.34 * t + 1.2 * np.sin(0.016 * xg + 0.17 * t))
        psi += 0.35 * np.sin(0.018 * (xg + yg) + 0.43 * t)
        psi += 0.28 * np.sin(0.064 * xg - 0.58 * t + 1.25 * np.sin(0.052 * yg + 0.34 * t))
        psi += 0.19 * np.sin(0.083 * yg + 0.77 * t + 0.9 * np.sin(0.061 * xg - 0.2 * t))
        gy, gx = np.gradient(psi)
        scale = 55.0 * (0.78 + 0.42 * b + 0.40 * e + 0.55 * pulse + 0.22 * on)
        vx = -gy * scale
        vy = gx * scale
        # General upward roll of warm ink; stronger at the transients.
        vy -= 0.33 + 0.45 * e + 0.28 * pulse
        # A broad vortex curls the plumes around the centre.
        fx = self._cx + 16.0 * math.sin(0.31 * t + 0.7)
        fy = self._cy * 1.11
        dx, dy = xg - fx, yg - fy
        rr2 = dx * dx + dy * dy
        vortex = (0.009 + 0.010 * b + 0.007 * pulse) * np.exp(-rr2 / (2.0 * 65.0 ** 2))
        vx += -dy * vortex
        vy += dx * vortex
        # Slow global breathing.
        zoom = 1.0 + 0.007 * b + 0.011 * pulse
        map_x = (self._cx + (xg - vx - self._cx) / zoom).astype(np.float32)
        map_y = (self._cy + (yg - vy - self._cy) / zoom).astype(np.float32)
        return map_x, map_y

    def _seed(self, t, f):
        e = float(self.energy[f])
        b = float(self.bass_abs[f])
        mid = float(self.mid_abs[f])
        on = float(self.onset_raw[f])
        pulse = self.beat_pulse(t)
        xg, yg = self._xg, self._yg
        Wb, Hb = self.BW, self.BH
        seed = np.zeros((Hb, Wb, 3), np.float32)
        for s in self._sources:
            xc = Wb * (s["xf"] + s["wobble"] * math.sin(s["rate"] * t + s["phase"]))
            xc += Wb * 0.010 * math.sin(1.71 * t + s["phase"] * 1.7)
            yc = Hb * (0.84 + 0.024 * math.sin(0.55 * t + s["phase"]))
            rx = s["radius"] * (0.78 + 0.35 * e + 0.30 * pulse + 0.18 * b)
            ry = rx * (1.12 + 0.25 * math.sin(0.35 * t + s["phase"]))
            dx = (xg - xc) / rx
            dy = (yg - yc) / ry
            g = np.exp(-0.5 * (dx * dx + dy * dy))
            flow_flux = 0.65 + 0.35 * math.sin(s["rate"] * 1.7 * t + s["phase"])
            amp = s["amp"] * (0.60 + 0.55 * e + 0.35 * on + 0.76 * pulse)
            amp *= 0.58 + 0.42 * flow_flux
            xi = int(np.clip(round((s["palette_i"] + 0.08 * math.sin(0.18 * t + s["phase"])) * (W - 1)), 0, W - 1))
            col = self.lib.grad_x[0, xi] / 255.0
            seed += (g * (amp * 0.015))[..., None] * col[None, None, :]
            # brighter inner filament, slightly hotter than the body
            g2 = np.exp(-0.5 * ((dx * 1.9) ** 2 + (dy * 1.9) ** 2))
            seed += (g2 * (amp * 0.0058))[..., None] * (0.45 + 0.55 * col)[None, None, :]

        # A central soft plume blooms on every beat.
        x0 = Wb * 0.5 + 8.0 * math.sin(0.8 * t)
        y0 = Hb * 0.77 + 6.0 * math.sin(0.37 * t + 1.0)
        rx = 26.0 + 16.0 * pulse + 7.0 * e
        dx = (xg - x0) / rx
        dy = (yg - y0) / (rx * 1.5)
        g = np.exp(-0.5 * (dx * dx + dy * dy))
        cidx = int(np.clip(round((0.50 + 0.07 * math.sin(0.33 * t)) * (W - 1)), 0, W - 1))
        col = self.lib.grad_x[0, cidx] / 255.0
        seed += (g * (0.0015 + 0.018 * pulse + 0.006 * e))[..., None] * col[None, None, :]
        # tiny white flash at the centre of the beat plume
        core = np.exp(-0.5 * ((xg - x0) ** 2 / (9.0 + 7.0 * pulse) ** 2 + (yg - y0) ** 2 / (5.0 + 4.0 * pulse) ** 2))
        seed += (core * (0.004 * pulse + 0.0015 * on))[..., None] * np.array([1.0, 0.93, 0.82], np.float32)
        return seed

    def _step(self, f):
        t = f / FPS
        map_x, map_y = self._flow(t, f)
        warped = cv2.remap(self._buf, map_x, map_y, cv2.INTER_LINEAR,
                           borderMode=cv2.BORDER_REFLECT_101)
        warped = cv2.GaussianBlur(warped, (0, 0), 0.45)
        warped *= 0.985
        seed = self._seed(t, f)
        buf = warped + seed
        buf = np.clip(buf, 0.0, 1.5)
        self._buf = buf.astype(np.float32)

    def frame(self, f: int) -> np.ndarray:
        f = int(np.clip(f, 0, self.n_frames - 1))
        if f <= self._last:
            self._reset()
        while self._last < f:
            self._last += 1
            self._step(self._last)
        t = f / FPS
        pulse = self.beat_pulse(t)
        e = float(self.energy[f])
        b = float(self.bass_abs[f])
        # Exponential tone map: dense ink stays coloured instead of blowing to white.
        low_base = self._buf.copy()
        base = cv2.resize(low_base, (W, H), interpolation=cv2.INTER_CUBIC)
        base = np.clip(1.0 - np.exp(-base * 2.9), 0.0, 1.0)
        frame = np.clip(base * 255.0, 0, 255).astype(np.uint8)

        # Soft bloom, then a little saturation lift for the neon pigments.
        bloom = cv2.GaussianBlur(base, (0, 0), 18.0)
        frame = cv2.addWeighted(frame, 1.0, np.clip(bloom * 255.0, 0, 255).astype(np.uint8),
                                0.24 + 0.10 * pulse, 0)
        # Volumetric rim light: highlight the flow's density gradients.
        lum_low = low_base.max(axis=2).astype(np.float32)
        lum_low = cv2.GaussianBlur(lum_low, (0, 0), 0.6)
        gy, gx = np.gradient(lum_low)
        rim_low = np.sqrt(gx * gx + gy * gy) * 34.0
        rim_low = np.clip(rim_low, 0.0, 1.0)
        rim = cv2.resize(rim_low, (W, H), interpolation=cv2.INTER_CUBIC)
        rim = cv2.GaussianBlur(rim, (0, 0), 1.1)
        # warm silver rim, slightly weaker on the pink side
        frame = cv2.add(frame, np.clip(rim[..., None] * np.array([210, 226, 245], np.float32) * 0.34, 0, 255).astype(np.uint8))
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV).astype(np.float32)
        hsv[..., 1] = np.clip(hsv[..., 1] * 1.28 + 6.0, 0, 255)
        frame = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)
        frame = cv2.addWeighted(frame, 1.0, self.top_glow, 0.11 + 0.12 * e, 0)
        frame = cv2.addWeighted(frame, 1.0, self.bottom_glow, 0.09 + 0.12 * b + 0.15 * pulse, 0)
        frame = cv2.multiply(frame, self.vignette, scale=1.0 / 255.0)
        frame = self.add_grain(frame, f, 0.016)
        frame = cv2.convertScaleAbs(frame, alpha=1.0 + 0.07 * pulse + 0.025 * e, beta=0)
        zoom = 1.012 + 0.008 * b + 0.020 * pulse
        dx = 5.0 * math.sin(0.7 * t) + 9.0 * pulse * math.sin(6.1 * t + 0.3)
        dy = 3.0 * math.sin(1.1 * t + 0.5) + 6.0 * pulse * math.sin(7.0 * t + 1.0)
        mat = cv2.getRotationMatrix2D((W / 2, H / 2), 0.24 * math.sin(0.42 * t), zoom)
        mat[0, 2] += dx
        mat[1, 2] += dy
        frame = cv2.warpAffine(frame, mat, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        return self.finish_fades(frame, t)
