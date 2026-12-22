#!/usr/bin/env python3
"""MILKDROP TUNNEL — a kaleidoscopic fractal tunnel in the spirit of
MilkDrop / Butterchurn's infinite-feedback visuals.

Instead of shipping a GPU feedback engine, this is an original, deterministic
procedural interpretation: a polar log-domain tunnel with nine-fold angular
folding, moving neon ridges, audio-driven flow speed and a spectrum-lit
angular rim.  The result is crisp enough for 1080p and can render in parallel.
"""

from __future__ import annotations

import math

import cv2
import numpy as np

from solo_renderer import SoloBase
from tidal_renderer import FPS, H, W


class FeedbackTunnelScene(SoloBase):
    BW, BH = 640, 360
    NSYMM = 9

    def __init__(self):
        super().__init__()
        self._setup()

    def _setup(self):
        yy, xx = np.mgrid[0:self.BH, 0:self.BW].astype(np.float32)
        self._nx = ((xx - (self.BW - 1) / 2.0) / (self.BH / 2.0)).astype(np.float32)
        self._ny = ((yy - (self.BH - 1) / 2.0) / (self.BH / 2.0)).astype(np.float32)
        self._r = (np.sqrt(self._nx ** 2 + self._ny ** 2) + 1e-4).astype(np.float32)
        self._theta = np.arctan2(self._ny, self._nx).astype(np.float32)
        self._log_r = np.log(self._r + 0.16).astype(np.float32)
        self._sec = 2.0 * math.pi / self.NSYMM
        self._theta_band = (
            ((self._theta + np.pi) / (2.0 * np.pi) * 64.0).astype(np.int32) % 64
        )
        # Audio-warped flow clock: bass and beats speed up the tunnel travel.
        pulse_arr = np.array([self.beat_pulse(i / FPS) for i in range(self.n_frames)], np.float32)
        self.flow = (np.cumsum(0.92 + 0.24 * self.bass_abs + 0.10 * self.energy + 0.14 * pulse_arr) / FPS).astype(np.float32)

    def frame(self, f: int) -> np.ndarray:
        f = int(np.clip(f, 0, self.n_frames - 1))
        t = f / FPS
        T = float(self.flow[f])
        e = float(self.energy[f])
        b = float(self.bass_abs[f])
        mid = float(self.mid_abs[f])
        on = float(self.onset_raw[f])
        pulse = self.beat_pulse(t)
        r, th = self._r, self._theta

        # Polar fold into nine kaleidoscopic petals.
        a = th + 0.28 * np.sin(1.9 * self._log_r - 0.7 * t) + 0.04 * T
        a += 0.10 * np.sin(2.4 * self._log_r + 0.8 * T) * (0.5 + 0.5 * b)
        am = np.mod(a, self._sec)
        folded = self._sec * 0.5 - np.abs(am - self._sec * 0.5)
        an = folded * self.NSYMM
        u = 0.92 / (r + 0.14) - T * 1.25

        # Two intertwined families of neon ridges in the tunnel's log domain.
        warp = (0.75 + 0.16 * b) * np.sin(2.7 * an + 0.6 * t)
        warp += (0.55 + 0.22 * pulse) * np.sin(2.5 * u + 0.35 * T)
        s = np.sin(4.2 * u + 2.3 * warp + 1.5 * np.sin(2.0 * an))
        ridge = np.exp(-(s / 0.38) ** 2)
        s2 = np.sin(6.3 * u - 1.7 * warp + 1.4 * np.cos(3.0 * an - 0.6 * t))
        ridge2 = np.exp(-(s2 / 0.32) ** 2)
        cell = np.sin(3.0 * u + 2.1 * np.sin(3.0 * an + 0.5 * t))
        cell *= np.sin(2.5 * an + 1.3 * np.sin(1.7 * u))
        cell = cell * 0.5 + 0.5
        pattern = np.clip(0.55 * ridge + 0.37 * ridge2 + 0.12 * cell ** 2, 0.0, 1.0)

        # Hue cycles around the fold; colours sweep through cyan, magenta,
        # violet and gold.  The angular colour band breathes with the audio.
        phase = (0.5 + 0.5 * np.sin(1.6 * an - 0.35 * t + 0.55 * np.sin(u * 0.33))) % 1.0
        cols = np.array(
            [
                [10, 190, 255],
                [40, 100, 255],
                [170, 60, 255],
                [255, 65, 180],
                [255, 160, 90],
            ],
            np.float32,
        ) / 255.0
        rgb = np.stack([np.interp(phase, [0.0, 0.25, 0.5, 0.75, 1.0], cols[:, c]) for c in range(3)], axis=-1)

        # Subtle FFT light rotating around the rim, plus the beat flash.
        spec = np.clip((self.v64[:, f] - 0.15) / 0.70, 0.0, 1.0) ** 1.1
        spec_grid = spec[self._theta_band]
        intens = (0.10 + 0.52 * pattern + 0.30 * ridge + 0.20 * ridge2)
        intens *= 0.82 + 0.28 * spec_grid + 0.18 * e + 0.22 * pulse
        img = rgb * intens[..., None] * 260.0
        # White-hot cores on the freshest ridges.
        hot = np.exp(-(s / 0.12) ** 2) * (0.88 + 0.45 * pulse + 0.25 * on)
        img += np.array([1.0, 1.0, 1.0], np.float32) * hot[..., None] * 92.0

        # Central singularity / bright rim, and a soft outer vignette.
        hole = np.clip((r - (0.045 + 0.018 * b)) / 0.13, 0.0, 1.0)
        img *= hole[..., None]
        img *= (1.0 - 0.42 * np.clip((r - 0.80) / 0.98, 0.0, 1.0) ** 1.5)[..., None]
        # Music-driven brightness lift, kept modest to avoid clipping.
        img *= 0.88 + 0.20 * e + 0.14 * pulse
        img = np.clip(img, 0.0, 255.0).astype(np.uint8)

        frame = cv2.resize(img, (W, H), interpolation=cv2.INTER_CUBIC)
        frame = cv2.multiply(frame, self.vignette, scale=1.0 / 255.0)
        frame = self.add_grain(frame, f, 0.013)
        # Tiny camera shake on the beat only; the tunnel itself supplies motion.
        # (No HUD, no title, no song-related imagery.)
        return self.finish_fades(frame, t)
