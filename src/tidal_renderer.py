#!/usr/bin/env python3
"""ABYSSAL BLOOM — an original, audio-reactive tidal visualiser.

Everything in this module is procedural.  There is no stock footage and no
sampled artwork: the sea is built from harmonic swell fields, the light from
FFT envelopes, and the type from local system fonts.  Audio features are
precomputed by prepare_assets.py at exactly 30 frames per second so that each
rendered frame is locked to its audio frame.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont


W, H = 1920, 1080
FPS = 30
DURATION = 40.0
N_FRAMES = 1200

ROOT = Path(__file__).resolve().parent.parent
ANALYSIS = ROOT / "analysis"
WORK = ROOT / "work"

SONGTI = "/System/Library/Fonts/Supplemental/Songti.ttc"
AVENIR = "/System/Library/Fonts/Avenir Next Condensed.ttc"
DIN = "/System/Library/Fonts/Supplemental/DIN Alternate Bold.ttf"

# Palette stops are RGB; the renderer converts to BGR immediately.
PALETTE_STOPS = np.array([0.0, 0.18, 0.39, 0.56, 0.72, 0.87, 1.0], dtype=np.float32)
PALETTE_RGB = np.array(
    [
        [8, 188, 242],
        [20, 232, 226],
        [74, 157, 255],
        [164, 104, 255],
        [246, 84, 198],
        [255, 102, 150],
        [255, 186, 98],
    ],
    dtype=np.float32,
)


def smoothstep(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def wrap_pi(a):
    return (a + np.pi) % (2.0 * np.pi) - np.pi


class TidalRenderer:
    def __init__(self, features_path: str | Path | None = None):
        self.features_path = Path(features_path) if features_path else WORK / "features.npz"
        f = np.load(self.features_path)
        self.v64 = f["v64"].astype(np.float32)
        self.energy = f["energy"].astype(np.float32)
        self.bass = f["bass"].astype(np.float32)
        self.bass_abs = f["bass_abs"].astype(np.float32)
        self.mid = f["mid"].astype(np.float32)
        self.mid_abs = f["mid_abs"].astype(np.float32)
        self.high = f["high"].astype(np.float32)
        self.onset = f["onset"].astype(np.float32)
        self.onset_raw = f["onset_raw"].astype(np.float32)
        self.flux = f["flux"].astype(np.float32)
        self.beats = f["beats"].astype(np.float32)
        self.beat_strength = f["beat_strength"].astype(np.float32)
        self.n_frames = int(f["n_frames"])
        with open(ANALYSIS / "climax_selection.json", encoding="utf-8") as fh:
            self.selection = json.load(fh)

        self._setup_palette()
        self._setup_coordinates()
        self._setup_background()
        self._setup_stars()
        self._setup_sea()
        self._setup_orb()
        self._setup_particles()
        self._setup_equalizer_peaks()
        self._setup_hud()
        self._setup_grain()

    # ------------------------------------------------------------------ utils
    def _setup_palette(self):
        xs = np.linspace(0, 1, W, dtype=np.float32)
        rgb = np.stack(
            [np.interp(xs, PALETTE_STOPS, PALETTE_RGB[:, c]) for c in range(3)], axis=-1
        )
        self.grad_x = rgb[:, ::-1][None, :, :].astype(np.float32)  # BGR, 1 x W x 3
        self.grad_x = np.ascontiguousarray(self.grad_x)
        self.grad_u8 = np.ascontiguousarray(np.clip(self.grad_x, 0, 255).astype(np.uint8))
        self.white_u8 = np.full((1, W, 3), 255, dtype=np.uint8)

    def _tint(self, mask: np.ndarray, x0: int, x1: int, gain: float = 1.0, white: float = 0.0) -> np.ndarray:
        """Colour a single-channel mask using the horizontal palette."""
        grad = self.grad_u8[:, x0:x1, :]
        if white:
            grad = cv2.addWeighted(
                np.ascontiguousarray(grad), 1.0 - white,
                np.ascontiguousarray(self.white_u8[:, x0:x1, :]), white, 0.0,
            )
        m3 = cv2.merge((mask, mask, mask)) if mask.ndim == 2 else mask
        return cv2.multiply(m3, np.ascontiguousarray(grad), scale=max(0.0, gain) / 255.0)

    def _add_mask(self, frame: np.ndarray, mask: np.ndarray, x0: int, x1: int, gain: float,
                  white: float = 0.0) -> None:
        if mask.size == 0 or gain <= 0:
            return
        tint = self._tint(mask, x0, x1, gain, white)
        frame[...] = cv2.add(frame, tint)

    def _add_glow_mask(self, frame: np.ndarray, mask: np.ndarray, x0: int, x1: int,
                       gain: float, sigma: float, white: float = 0.0) -> None:
        if mask.size == 0 or gain <= 0:
            return
        blurred = cv2.GaussianBlur(mask, (0, 0), sigma)
        self._add_mask(frame, blurred, x0, x1, gain, white)

    # ------------------------------------------------------------- geometry
    def _setup_coordinates(self):
        self.cx = W // 2
        self.cy = 438
        self.R_ORB = 130
        self.R_RING1 = 141
        self.R_RING2 = 150
        self.R_BAR_START = 160
        self.R_BAR_MAX = 108
        self.R_OUTER = 279
        self.R_TICK = 290
        self.ROI_R = 350
        self.ROI_W = self.ROI_R * 2
        self.ox0 = self.cx - self.ROI_R
        self.oy0 = self.cy - self.ROI_R
        self.ox1 = self.ox0 + self.ROI_W
        self.oy1 = self.oy0 + self.ROI_W

        yy, xx = np.mgrid[0:self.ROI_W, 0:self.ROI_W].astype(np.float32)
        self.roi_dx = xx - self.ROI_R
        self.roi_dy = yy - self.ROI_R
        self.roi_r = np.sqrt(self.roi_dx ** 2 + self.roi_dy ** 2)
        self.roi_theta = np.arctan2(self.roi_dx, -self.roi_dy)  # 0 at top, clockwise
        self.disc_matte = np.clip((self.R_ORB - self.roi_r + 0.8) / 1.6, 0.0, 1.0).astype(np.float32)

    # ------------------------------------------------------------- background
    def _setup_background(self):
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        u = xx / (W - 1)
        v = yy / (H - 1)

        stops_v = np.array([0.0, 0.42, 0.69, 1.0], dtype=np.float32)
        stops_c = np.array(
            [[0.010, 0.016, 0.043], [0.017, 0.031, 0.075], [0.014, 0.029, 0.058], [0.004, 0.009, 0.022]],
            dtype=np.float32,
        )
        rgb = np.stack([np.interp(v, stops_v, stops_c[:, c]) for c in range(3)], axis=-1).astype(np.float32)

        def blob(cx, cy, sx, sy, colour, strength):
            g = np.exp(-0.5 * (((u - cx) / sx) ** 2 + ((v - cy) / sy) ** 2)).astype(np.float32)
            rgb[...] += g[..., None] * np.asarray(colour, np.float32) * strength
            return g

        blob(0.195, 0.37, 0.29, 0.27, [0.025, 0.23, 0.34], 0.82)
        blob(0.805, 0.31, 0.27, 0.29, [0.23, 0.07, 0.40], 0.76)
        blob(0.50, 0.41, 0.21, 0.22, [0.10, 0.21, 0.42], 0.50)
        blob(0.50, 0.63, 0.42, 0.07, [0.28, 0.065, 0.20], 0.48)

        # Soft aurora curtains, kept low contrast so the orb remains the star.
        beam1 = np.exp(-((u - (0.17 + 0.055 * np.sin(v * 8.5 + 0.6))) / 0.060) ** 2)
        beam1 *= np.exp(-0.5 * ((v - 0.38) / 0.27) ** 2)
        rgb += beam1[..., None] * np.array([0.012, 0.105, 0.145], dtype=np.float32) * 0.62
        beam2 = np.exp(-((u - (0.82 + 0.05 * np.sin(v * 9.0 + 2.0))) / 0.055) ** 2)
        beam2 *= np.exp(-0.5 * ((v - 0.33) / 0.25) ** 2)
        rgb += beam2[..., None] * np.array([0.19, 0.035, 0.23], dtype=np.float32) * 0.55

        # Large-scale texture breaks up gradient banding.
        rng = np.random.default_rng(11)
        low = cv2.resize(rng.random((12, 20), dtype=np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
        midn = cv2.resize(rng.random((43, 76), dtype=np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
        tex = 0.88 + 0.15 * low + 0.05 * midn
        rgb *= tex[..., None]

        # Vignette.
        r = np.sqrt(((u - 0.5) * 1.10) ** 2 + ((v - 0.5) * 1.00) ** 2)
        vig = 1.0 - 0.50 * np.clip((r - 0.46) / 0.40, 0, 1) ** 1.6
        rgb *= vig[..., None]
        rgb = np.clip(rgb, 0.0, 1.0)
        self.bg = np.ascontiguousarray((rgb[..., ::-1] * 255.0).astype(np.uint8))

        # Additive environmental layers. Their weights follow the music.
        def amb(colour, cx, cy, sx, sy):
            g = np.exp(-0.5 * (((u - cx) / sx) ** 2 + ((v - cy) / sy) ** 2)).astype(np.float32)
            return np.clip(g[..., None] * np.asarray(colour, np.float32)[None, None, ::-1] * 255.0, 0, 255).astype(np.uint8)

        self.amb_cyan = amb([0.03, 0.23, 0.36], 0.22, 0.36, 0.26, 0.24)
        self.amb_violet = amb([0.23, 0.07, 0.39], 0.79, 0.30, 0.25, 0.27)
        self.amb_warm = amb([0.40, 0.11, 0.15], 0.50, 0.62, 0.37, 0.085)

    def _setup_stars(self):
        rng = np.random.default_rng(212)
        layers = []
        for li in range(2):
            core = np.zeros((760, W, 3), np.uint8)
            glow = np.zeros_like(core)
            for _ in range(170):
                x = int(rng.uniform(20, W - 20))
                y = int(rng.uniform(12, 630))
                if (x - self.cx) ** 2 + (y - self.cy) ** 2 < 335 ** 2:
                    continue
                b = float(0.18 + 0.65 * rng.random() ** 2)
                palette_x = self.grad_x[0, x] / 255.0
                col = (0.55 * np.array([1.0, 0.95, 0.86]) + 0.45 * palette_x) * b * 255.0
                col = np.clip(col, 0, 255).astype(int).tolist()
                r = 1 if rng.random() < 0.86 else 2
                cv2.circle(core, (x, y), r, col, -1, cv2.LINE_AA)
                if rng.random() < 0.10:
                    cv2.line(core, (x - 4, y), (x + 4, y), [int(c * 0.55) for c in col], 1, cv2.LINE_AA)
                    cv2.line(core, (x, y - 4), (x, y + 4), [int(c * 0.55) for c in col], 1, cv2.LINE_AA)
                cv2.circle(glow, (x, y), max(2, r + 2), col, -1, cv2.LINE_AA)
            glow = cv2.GaussianBlur(glow, (0, 0), 4.0)
            layers.append(np.clip(core.astype(np.int16) + glow.astype(np.int16) // 2, 0, 255).astype(np.uint8))
        self.star_layers = layers

    # ------------------------------------------------------------------- sea
    def _setup_sea(self):
        self.sea_y0 = 626
        self.sea_h = H - self.sea_y0
        self.sea_x = np.linspace(0.0, W - 1.0, 385, dtype=np.float32)
        specs = [
            (688.0, 5.0, 148.0, 0.90, 0.35, 0.50, 12),
            (698.0, 7.0, 181.0, 1.03, 2.10, 0.56, 14),
            (711.0, 10.0, 218.0, 1.16, 4.25, 0.62, 15),
            (728.0, 14.0, 258.0, 1.29, 1.05, 0.68, 18),
            (750.0, 19.0, 305.0, 1.40, 5.20, 0.74, 20),
            (778.0, 26.0, 366.0, 1.54, 2.80, 0.81, 22),
            (814.0, 34.0, 440.0, 1.69, 0.20, 0.88, 24),
            (860.0, 43.0, 530.0, 1.84, 3.70, 0.94, 26),
            (915.0, 52.0, 640.0, 1.98, 1.60, 1.00, 28),
        ]
        self.layers = []
        for i, (base, amp, wavelength, speed, phase, glow, foam_n) in enumerate(specs):
            self.layers.append(
                dict(base=base, amp=amp, wave=wavelength, speed=speed, phase=phase, glow=glow,
                     k=2.0 * np.pi / wavelength, foam_n=foam_n, index=i)
            )

        # Fill colours: midnight navy with a low-chroma wash from the palette.
        depth = np.linspace(0.0, 1.0, self.sea_h, dtype=np.float32)[:, None, None]
        dgrad = np.clip(1.16 - 0.66 * depth, 0.0, 1.2)
        dark_rgb = np.array([4.0, 10.0, 21.0], dtype=np.float32)  # BGR
        self.sea_fill = []
        for i in range(len(specs)):
            t = i / (len(specs) - 1)
            lf = 1.10 - 0.26 * t
            wash = self.grad_x[0, :, :] * (0.115 - 0.020 * t)
            base = dark_rgb[None, None, :] * lf + wash[None, :, :]
            # horizontal subtle variation to avoid flat fills
            xx = np.linspace(0, 1, W, dtype=np.float32)[None, :, None]
            base = base * (0.82 + 0.26 * np.sin(xx * np.pi + i * 0.41) ** 2)
            fill = dgrad * base
            self.sea_fill.append(np.clip(fill, 0, 255).astype(np.uint8))

        rng = np.random.default_rng(731)
        self.foam = []
        for layer in self.layers:
            n = layer["foam_n"]
            self.foam.append(
                dict(
                    x0=rng.uniform(18, W - 20, n).astype(np.float32),
                    ph=rng.random(n).astype(np.float32),
                    rate=rng.uniform(0.48, 1.05, n).astype(np.float32),
                    drift=rng.uniform(-36, 36, n).astype(np.float32),
                    rise=rng.uniform(7, 20, n).astype(np.float32),
                    size=rng.integers(1, 3, n).astype(np.int32),
                )
            )

        # A broken column of reflected light on the water under the orb.
        self.shimmer_n = 24
        self.shimmer_y = (705.0 + 11.2 * np.arange(self.shimmer_n)).astype(np.float32)
        self.shimmer_halfw = (34.0 + 12.5 * np.arange(self.shimmer_n)).astype(np.float32)
        self.shimmer_phase = rng.uniform(0, 2 * np.pi, (self.shimmer_n, 4)).astype(np.float32)
        self.shimmer_rate = rng.uniform(0.85, 2.15, (self.shimmer_n, 4)).astype(np.float32)

    def _wave(self, layer: dict, t: float, f: int):
        i = layer["index"]
        x = self.sea_x
        # Two scales of swell envelope make the crests travel unevenly.
        swell = 0.82 + 0.16 * np.sin(0.0031 * x + 0.31 * t + i * 1.71)
        swell += 0.07 * np.sin(0.0011 * x - 0.23 * t + i * 0.83)
        surge = 0.72 + 0.36 * float(self.bass_abs[f]) + 0.12 * float(self.onset_raw[f])
        surge += 0.22 * float(self.beat_pulse_at(t))
        amp = layer["amp"] * np.clip(swell * surge, 0.45, 1.36)
        p = layer["k"] * x + layer["speed"] * t + layer["phase"]
        p2 = 1.83 * p + 0.90 + 0.17 * t + i * 0.31
        p3 = 2.93 * p - 0.35 + 0.30 * np.sin(0.0018 * x + 0.21 * t + i)
        surf = 0.56 * np.sin(p) + 0.25 * np.sin(p2) + 0.14 * np.sin(p3) + 0.05 * np.sin(4.6 * p + 0.7 * t)
        y = layer["base"] - amp * surf
        return y, surf

    def _draw_sea_layer(self, frame: np.ndarray, i: int, t: float, f: int):
        layer = self.layers[i]
        y, surf = self._wave(layer, t, f)
        y0 = self.sea_y0
        roi = frame[y0:, :]
        h = self.sea_h

        # Fill the water body under the surface with an alpha-composited gradient.
        mask = np.zeros((h, W), np.uint8)
        xi = self.sea_x.astype(np.int32)
        yi = np.rint(y - y0).astype(np.int32)
        pts = np.stack([xi, yi], axis=1)
        poly = np.vstack([pts, np.array([[W - 1, h - 1], [0, h - 1]], dtype=np.int32)])
        cv2.fillPoly(mask, [poly], 255)
        m = (mask.astype(np.float32) * (0.93 / 255.0))[..., None]
        roi_f = roi.astype(np.float32)
        roi[...] = np.clip(roi_f * (1.0 - m) + self.sea_fill[i].astype(np.float32) * m, 0, 255).astype(np.uint8)

        # Luminous crest, rendered as a mask so one horizontal palette lights it.
        crest = np.zeros((h, W), np.uint8)
        cv2.polylines(crest, [pts], False, 255, thickness=2, lineType=cv2.LINE_AA)
        energy = float(self.energy[f])
        onset = float(self.onset[f])
        pulse = float(self.beat_pulse_at(t))
        gain = layer["glow"] * (0.58 + 0.17 * energy + 0.14 * onset + 0.16 * pulse)
        blue_white = 0.14 + 0.20 * (1.0 - layer["glow"])  # distant crests are hazier
        self._add_mask(roi, crest, 0, W, gain=gain, white=blue_white)
        self._add_glow_mask(roi, crest, 0, W, gain=gain * 0.62, sigma=8.5, white=0.08)
        self._add_glow_mask(roi, crest, 0, W, gain=gain * 0.32, sigma=2.4, white=0.18)

        # Sea spray / foam: tiny particles riding the crests, phase-animated.
        fp = self.foam[i]
        foam_mask = np.zeros((h, W), np.uint8)
        for j in range(len(fp["x0"])):
            phase = (t * float(fp["rate"][j]) + float(fp["ph"][j])) % 1.0
            xx = float(fp["x0"][j]) + float(fp["drift"][j]) * (phase - 0.5)
            xi0 = int(np.clip(round(xx), 1, W - 2))
            # Evaluate swell at the particle position; spray only on upper crests.
            sx = np.array([xi0], dtype=np.float32)
            p = layer["k"] * sx + layer["speed"] * t + layer["phase"]
            s = 0.56 * np.sin(p) + 0.25 * np.sin(1.83 * p + 0.9 + 0.17 * t + i * 0.31)
            s += 0.14 * np.sin(2.93 * p - 0.35 + 0.30 * np.sin(0.0018 * sx + 0.21 * t + i))
            s = float(s[0])
            crestness = float(np.clip((s - 0.15) / 0.65, 0.0, 1.0))
            if crestness <= 0.0:
                continue
            y_here = float(np.interp(xx, self.sea_x, y))
            py = y_here - y0 - 2.0 - float(fp["rise"][j]) * (phase ** 1.2)
            if py < -3 or py >= h - 1:
                continue
            alpha = math.sin(math.pi * phase) ** 1.4
            alpha *= crestness * (0.30 + 0.75 * onset + 0.38 * pulse) * (0.50 + 0.50 * layer["glow"])
            if alpha <= 0.02:
                continue
            cv2.circle(
                foam_mask,
                (xi0, int(py)),
                int(fp["size"][j]),
                int(np.clip(alpha * 255, 0, 255)),
                -1,
                cv2.LINE_AA,
            )
        if foam_mask.any():
            self._add_mask(roi, foam_mask, 0, W, gain=0.78, white=0.62)
            self._add_glow_mask(roi, foam_mask, 0, W, gain=0.48, sigma=2.2, white=0.45)

    def _draw_water_shimmer(self, frame: np.ndarray, t: float, f: int) -> None:
        """Broken light column reflected from the orb across the swell."""
        y0 = 700
        h = H - y0
        mask = np.zeros((h, W), np.uint8)
        energy = float(self.energy[f])
        bass = float(self.bass_abs[f])
        pulse = float(self.beat_pulse_at(t))
        for i in range(self.shimmer_n):
            decay = (1.0 - i / self.shimmer_n) ** 0.85
            halfw = float(self.shimmer_halfw[i])
            cx = self.cx + 28.0 * math.sin(0.55 * t + i * 0.74) + 10.0 * math.sin(1.1 * t + i * 1.83)
            y = float(self.shimmer_y[i]) + 2.5 * math.sin(1.25 * t + i * 1.31)
            for j in range(4):
                ph = float(self.shimmer_phase[i, j])
                rate = float(self.shimmer_rate[i, j])
                cyc = (t * rate + ph) % (2.0 * math.pi)
                visible = 0.5 + 0.5 * math.sin(cyc - 1.1)
                if visible < 0.22:
                    continue
                xoff = (-1.5 + j) * halfw * 0.42 + 13.0 * math.sin(0.8 * t + ph * 1.3)
                length = halfw * (0.22 + 0.30 * (0.5 + 0.5 * math.sin(cyc * 0.7 + j * 1.9)))
                xa = int(round(cx + xoff - length * 0.5))
                xb = int(round(cx + xoff + length * 0.5))
                alpha = decay * (visible ** 1.7) * (0.30 + 0.45 * energy + 0.25 * bass + 0.38 * pulse)
                alpha *= 0.74 - 0.018 * i
                val = int(np.clip(alpha * 255.0, 0, 255))
                if xb - xa < 3 or val < 3:
                    continue
                cv2.line(mask, (xa, int(round(y - y0))), (xb, int(round(y - y0))),
                         val, 2 if i < 12 else 3, cv2.LINE_AA)
        if mask.any():
            glow = cv2.GaussianBlur(mask, (0, 0), 4.0)
            roi = frame[y0:, :]
            self._add_mask(roi, mask, 0, W, gain=0.33, white=0.56)
            self._add_mask(roi, glow, 0, W, gain=0.20, white=0.35)

    # ------------------------------------------------------------------ orb
    def _setup_orb(self):
        R = self.ROI_R
        dx, dy, rr = self.roi_dx, self.roi_dy, self.roi_r

        # Halo masks.
        halo_wide = np.exp(-0.5 * (rr / 205.0) ** 2) * np.clip((rr - 80.0) / 50.0, 0.0, 1.0)
        halo_tight = np.exp(-0.5 * ((rr - self.R_ORB - 24.0) / 34.0) ** 2)
        edge_fade = np.clip((self.ROI_R - 1.0 - rr) / 86.0, 0.0, 1.0) ** 1.6
        halo_wide *= edge_fade
        halo_tight *= edge_fade
        self.halo_wide = np.clip(halo_wide * 255, 0, 255).astype(np.uint8)
        self.halo_tight = np.clip(halo_tight * 255, 0, 255).astype(np.uint8)

        # Interior of the glass disc: deep ink with a soft asymmetric sheen.
        u = dx / self.R_ORB
        v = dy / self.R_ORB
        inside = np.clip(rr / self.R_ORB, 0.0, 1.3)
        base_rgb = np.zeros((self.ROI_W, self.ROI_W, 3), np.float32)
        base_rgb += np.array([0.020, 0.030, 0.072], np.float32)
        top_sheen = np.exp(-(((u + 0.36) / 0.60) ** 2 + ((v + 0.42) / 0.46) ** 2))
        bottom_sheen = np.exp(-(((u - 0.30) / 0.62) ** 2 + ((v - 0.46) / 0.43) ** 2))
        base_rgb += top_sheen[..., None] * np.array([0.020, 0.135, 0.185], np.float32)
        base_rgb += bottom_sheen[..., None] * np.array([0.145, 0.035, 0.155], np.float32)
        rim = np.exp(-((inside - 0.93) / 0.055) ** 2) * (0.20 + 0.80 * np.clip(-v + 0.15, 0, 1))
        base_rgb += rim[..., None] * np.array([0.12, 0.16, 0.22], np.float32)
        base_rgb *= (1.0 - 0.30 * inside[..., None] ** 2)
        self.disc_base_bgr = np.clip(base_rgb[..., ::-1] * 255.0, 0, 255).astype(np.uint8)

        # Distance to glyph centre in the glass: inner caustic subgrid.
        self.c_rad = self.R_ORB + 12
        cw = 2 * self.c_rad + 1
        cyy, cxx = np.mgrid[0:cw, 0:cw].astype(np.float32)
        self.c_dx = cxx - self.c_rad
        self.c_dy = cyy - self.c_rad
        self.c_r = np.sqrt(self.c_dx ** 2 + self.c_dy ** 2)
        self.c_th = np.arctan2(self.c_dy, self.c_dx)
        self.c_matte = np.clip((self.R_ORB - 2.0 - self.c_r) / 12.0, 0.0, 1.0).astype(np.float32)
        self.c_edge = np.clip((self.R_ORB - self.c_r) / 30.0, 0.0, 1.0).astype(np.float32)

        # Glyph alpha mask.
        glyph_canvas = Image.new("L", (self.ROI_W, self.ROI_W), 0)
        gd = ImageDraw.Draw(glyph_canvas)
        gfont = ImageFont.truetype(SONGTI, 184, index=1)
        bbox = gd.textbbox((0, 0), "極", font=gfont)
        gw, gh = bbox[2] - bbox[0], bbox[3] - bbox[1]
        gx = (self.ROI_W - gw) / 2 - bbox[0]
        gy = (self.ROI_W - gh) / 2 - bbox[1] - 3
        gd.text((gx, gy), "極", font=gfont, fill=255)
        self.glyph_mask = np.asarray(glyph_canvas, dtype=np.uint8)
        self.glyph_glow = cv2.GaussianBlur(self.glyph_mask, (0, 0), 13.0)
        self.glyph_color = np.array([225, 247, 255], np.uint8)  # BGR warm white

        # Static masks: inner rings, outer orbit ring, tick marks.
        geo = np.zeros((self.ROI_W, self.ROI_W), np.uint8)
        cv2.circle(geo, (R, R), self.R_RING1, 255, 2, cv2.LINE_AA)
        cv2.circle(geo, (R, R), self.R_RING2, 140, 1, cv2.LINE_AA)
        self.inner_ring_mask = geo

        ticks = np.zeros((self.ROI_W, self.ROI_W), np.uint8)
        for k in range(96):
            a = 2.0 * np.pi * k / 96.0
            r0 = self.R_TICK
            r1 = self.R_TICK + (12 if k % 4 == 0 else 6)
            p0 = (int(round(R + np.sin(a) * r0)), int(round(R - np.cos(a) * r0)))
            p1 = (int(round(R + np.sin(a) * r1)), int(round(R - np.cos(a) * r1)))
            cv2.line(ticks, p0, p1, 255 if k % 4 == 0 else 155, 2 if k % 4 == 0 else 1, cv2.LINE_AA)
        self.tick_mask = ticks
        outer = np.zeros((self.ROI_W, self.ROI_W), np.uint8)
        cv2.circle(outer, (R, R), self.R_OUTER, 155, 1, cv2.LINE_AA)
        self.outer_ring_mask = outer

        # 128 radial bars, mirrored about the vertical axis. Frequency grows
        # from low (top) to high (bottom) along each side.
        nbars = 128
        self.nbars = nbars
        angles = (2.0 * np.pi * np.arange(nbars) / nbars).astype(np.float32)
        self.bar_angles = angles
        self.bar_u = np.abs(wrap_pi(angles)) / np.pi
        self.bar_bands = np.clip(np.rint(self.bar_u * 63.0).astype(np.int32), 0, 63)
        self.bar_sin = np.sin(angles).astype(np.float32)
        self.bar_cos = np.cos(angles).astype(np.float32)

        self.orb_roi = np.zeros((self.ROI_W, self.ROI_W, 3), np.uint8)

    def beat_pulse_at(self, t: float) -> float:
        idx = int(np.searchsorted(self.beats, t, side="right")) - 1
        if idx < 0:
            return 0.0
        dt = max(0.0, t - float(self.beats[idx]))
        return float(self.beat_strength[idx] * math.exp(-dt / 0.105))

    def _draw_orb(self, frame: np.ndarray, t: float, f: int) -> None:
        roi = frame[self.oy0 : self.oy1, self.ox0 : self.ox1]
        c = self.ROI_R
        energy = float(self.energy[f])
        bass = float(self.bass_abs[f])
        mid = float(self.mid_abs[f])
        pulse = float(self.beat_pulse_at(t))

        # 1. Atmospheric halo behind the instrument.
        self._add_mask(roi, self.halo_wide, self.ox0, self.ox1, gain=0.17 + 0.16 * energy + 0.10 * pulse)
        self._add_mask(roi, self.halo_tight, self.ox0, self.ox1, gain=0.15 + 0.23 * bass + 0.20 * pulse)

        # 2. Glass disc.
        a = self.disc_matte[..., None]
        roi[...] = np.clip(roi.astype(np.float32) * (1.0 - a) + self.disc_base_bgr.astype(np.float32) * a, 0, 255).astype(np.uint8)

        # 3. Moving caustic plasma inside the disc.
        cr, cth = self.c_r, self.c_th
        th1 = 2.5 * cth + 0.58 * t + 0.55 * np.sin(cr * 0.039 + 0.7 * t)
        th2 = 4.2 * cth - 0.42 * t
        f1 = np.sin(15.5 * cr + 2.2 * np.sin(th1) + 0.70 * np.sin(th2) + 0.85 * t)
        f2 = np.sin(10.3 * cr + 3.1 * cth + 1.55 * np.sin(th1) - 0.65 * t + 1.2)
        caustic = np.exp(-(f1 / 0.17) ** 2) * 0.56 + np.exp(-(f2 / 0.24) ** 2) * 0.44
        caustic = caustic * self.c_matte * self.c_edge
        cmask = np.clip(caustic * 255.0, 0, 255).astype(np.uint8)
        c0 = c - self.c_rad
        c1 = c + self.c_rad + 1
        cgain = 0.33 + 0.21 * energy + 0.16 * mid
        self._add_mask(roi[c0:c1, c0:c1], cmask, self.ox0 + c0, self.ox0 + c1, gain=cgain)

        # 4. Glyph: soft additive halo plus opaque warm-white letterform.
        self._add_mask(roi, self.glyph_glow, self.ox0, self.ox1, gain=0.09 + 0.10 * energy + 0.08 * pulse, white=0.30)
        gm = np.clip(self.glyph_mask.astype(np.float32) * (0.88 + 0.10 * energy) / 255.0, 0, 1)[..., None]
        glyph_layer = np.zeros_like(roi)
        glyph_layer[...] = self.glyph_color
        roi[...] = np.clip(roi.astype(np.float32) * (1.0 - gm) + glyph_layer.astype(np.float32) * gm, 0, 255).astype(np.uint8)

        # 5. Inner rings + slow arcs.
        self._add_mask(roi, self.inner_ring_mask, self.ox0, self.ox1, gain=0.62 + 0.20 * pulse, white=0.18)
        masks = np.zeros((self.ROI_W, self.ROI_W), np.uint8)
        # Two counter-rotating broken arcs between the glass and the bars.
        for k in range(2):
            start = (t * (24.0 if k == 0 else -16.0) + k * 180.0) % 360.0
            cv2.ellipse(masks, (c, c), (self.R_RING1 + 4, self.R_RING1 + 4), 0, start, start + 56, 255, 1, cv2.LINE_AA)
            cv2.ellipse(masks, (c, c), (self.R_RING2 - 2, self.R_RING2 - 2), 0, start + 90, start + 118, 210, 2, cv2.LINE_AA)
        self._add_mask(roi, masks, self.ox0, self.ox1, gain=0.52 + 0.25 * float(self.onset[f]), white=0.20)

        # 6. Radial FFT bars.
        bar_mask = np.zeros((self.ROI_W, self.ROI_W), np.uint8)
        tip_mask = np.zeros_like(bar_mask)
        vis = np.clip((self.v64[self.bar_bands, f] - 0.12) / 0.80, 0.0, 1.0) ** 0.90
        lengths = 5.0 + self.R_BAR_MAX * vis + 5.0 * pulse
        for k in range(self.nbars):
            dx = float(self.bar_sin[k])
            dy = -float(self.bar_cos[k])
            r1 = self.R_BAR_START
            r2 = r1 + float(lengths[k])
            p1 = (int(round(c + dx * r1)), int(round(c + dy * r1)))
            p2 = (int(round(c + dx * r2)), int(round(c + dy * r2)))
            cv2.line(bar_mask, p1, p2, 255, 4, cv2.LINE_AA)
            cv2.circle(bar_mask, p2, 2, 255, -1, cv2.LINE_AA)
            cv2.circle(tip_mask, p2, 3, 255, -1, cv2.LINE_AA)
        self._add_glow_mask(roi, bar_mask, self.ox0, self.ox1, gain=0.62 + 0.20 * energy, sigma=9.0, white=0.05)
        self._add_mask(roi, bar_mask, self.ox0, self.ox1, gain=0.97, white=0.02)
        self._add_mask(roi, tip_mask, self.ox0, self.ox1, gain=0.96, white=0.62)

        # 7. Outer orbit, ticks and a travelling glint.
        self._add_mask(roi, self.outer_ring_mask, self.ox0, self.ox1, gain=0.56 + 0.18 * energy, white=0.22)
        self._add_mask(roi, self.tick_mask, self.ox0, self.ox1, gain=0.70 + 0.15 * pulse, white=0.18)
        dyn = np.zeros_like(bar_mask)
        for k in range(3):
            start = (t * 13.0 + k * 120.0) % 360.0
            cv2.ellipse(dyn, (c, c), (self.R_TICK + 23, self.R_TICK + 23), 0, start, start + 24, 255, 3, cv2.LINE_AA)
            cv2.ellipse(dyn, (c, c), (self.R_TICK + 28, self.R_TICK + 28), 0, start + 46, start + 58, 170, 2, cv2.LINE_AA)
        orbit_a = (t * 0.92 - 0.80) % (2.0 * np.pi)
        op = (int(round(c + math.sin(orbit_a) * (self.R_TICK + 23))),
              int(round(c - math.cos(orbit_a) * (self.R_TICK + 23))))
        cv2.circle(dyn, op, 4, 255, -1, cv2.LINE_AA)
        cv2.circle(dyn, op, 8, 130, 1, cv2.LINE_AA)
        self._add_mask(roi, dyn, self.ox0, self.ox1, gain=0.78 + 0.15 * pulse, white=0.30)
        self._add_glow_mask(roi, dyn, self.ox0, self.ox1, gain=0.45, sigma=5.0, white=0.15)

        # 8. Beat shockwaves, drawn outside the main crop.
        self._draw_shockwaves(frame, t)

    def _draw_shockwaves(self, frame: np.ndarray, t: float) -> None:
        active = []
        for beat, strength in zip(self.beats, self.beat_strength):
            dt = t - float(beat)
            if 0.0 <= dt <= 1.25:
                u = dt / 1.25
                radius = self.R_ORB + 156.0 + 224.0 * (u ** 0.78)
                alpha = (1.0 - u) ** 2.0 * float(strength) * 0.70
                if alpha > 0.015:
                    active.append((radius, alpha, dt))
        if not active:
            return
        maxr = int(math.ceil(max(r for r, _, _ in active))) + 8
        x0 = max(0, self.cx - maxr)
        x1 = min(W, self.cx + maxr + 1)
        y0 = max(0, self.cy - maxr)
        y1 = min(H, self.cy + maxr + 1)
        bw, bh = x1 - x0, y1 - y0
        acc = np.zeros((bh, bw), np.float32)
        for radius, alpha, dt in active:
            tmp = np.zeros((bh, bw), np.uint8)
            cv2.circle(
                tmp,
                (self.cx - x0, self.cy - y0),
                int(round(radius)),
                255,
                3 if dt < 0.35 else 2,
                cv2.LINE_AA,
            )
            acc += tmp.astype(np.float32) * (alpha / 255.0)
        m = np.clip(acc * 255.0, 0, 255).astype(np.uint8)
        region = frame[y0:y1, x0:x1]
        self._add_mask(region, m, x0, x1, gain=0.62, white=0.30)
        self._add_glow_mask(region, m, x0, x1, gain=0.46, sigma=7.0, white=0.08)

    # -------------------------------------------------------------- particles
    def _setup_particles(self):
        rng = np.random.default_rng(944)
        self.events = []
        for beat, strength in zip(self.beats, self.beat_strength):
            if float(strength) < 0.46:
                continue
            n = int(round(4 + 10 * float(strength)))
            angles = rng.uniform(-np.pi, np.pi, n)
            radii = rng.uniform(self.R_BAR_START + self.R_BAR_MAX - 8, self.R_BAR_START + self.R_BAR_MAX + 18, n)
            speeds = rng.uniform(85, 340, n)
            lives = rng.uniform(0.65, 1.85, n)
            sizes = rng.uniform(0.8, 2.5, n)
            delays = rng.uniform(0.0, 0.05, n)
            self.events.append(
                dict(
                    beat=float(beat), strength=float(strength), angles=angles, radii=radii,
                    speeds=speeds, lives=lives, sizes=sizes, delays=delays,
                )
            )

    def _draw_particles(self, frame: np.ndarray, t: float) -> None:
        mask = np.zeros((H, W), np.uint8)
        any_on = False
        for ev in self.events:
            dt = t - ev["beat"]
            if dt <= 0.0 or dt > 1.90:
                continue
            for j in range(len(ev["angles"])):
                d = dt - float(ev["delays"][j])
                life = float(ev["lives"][j])
                if d <= 0.0 or d >= life:
                    continue
                prog = d / life
                a = float(ev["angles"][j])
                v = float(ev["speeds"][j])
                r0 = float(ev["radii"][j])
                x0 = self.cx + math.cos(a) * r0
                y0 = self.cy + math.sin(a) * r0
                x = x0 + math.cos(a) * v * d
                y = y0 + math.sin(a) * v * d + 52.0 * d * d
                xp = x0 + math.cos(a) * v * (d - 0.035)
                yp = y0 + math.sin(a) * v * (d - 0.035) + 52.0 * (d - 0.035) ** 2
                alpha = (1.0 - prog) ** 1.6 * float(ev["strength"])
                if alpha < 0.04:
                    continue
                if not (2 <= x < W - 2 and 2 <= y < H - 2):
                    continue
                size = max(1, int(round(float(ev["sizes"][j]) * (1.0 - 0.45 * prog))))
                val = int(np.clip(alpha * 255.0, 0, 255))
                cv2.line(mask, (int(xp), int(yp)), (int(x), int(y)), int(val * 0.62), size, cv2.LINE_AA)
                cv2.circle(mask, (int(x), int(y)), size, val, -1, cv2.LINE_AA)
                any_on = True
        if not any_on:
            return
        self._add_mask(frame, mask, 0, W, gain=0.96, white=0.22)
        self._add_glow_mask(frame, mask, 0, W, gain=0.76, sigma=5.5, white=0.08)

    # -------------------------------------------------------------- equaliser
    def _draw_equalizer(self, frame: np.ndarray, t: float, f: int) -> None:
        base = 976
        max_h = 146
        x0, x1 = 250, 1670
        n = 64
        slot = (x1 - x0) / n
        halfw = 5.25
        top_y = base - max_h - 24
        roi_y0 = top_y
        roi = frame[roi_y0:, :]
        rh = H - roi_y0
        core = np.zeros((rh, W, 3), np.uint8)
        tips = np.zeros((rh, W), np.uint8)
        refl = np.zeros((rh, W), np.uint8)
        peaks = self._peaks_for_frame(f)
        pulse = float(self.beat_pulse_at(t))
        energy = float(self.energy[f])
        for k in range(n):
            val = float(self.v64[k, f])
            vis = float(np.clip((val - 0.10) / 0.82, 0.0, 1.0) ** 0.95)
            h = 6.0 + (max_h - 6.0) * vis * (0.90 + 0.12 * energy) + 4.0 * pulse
            x = int(round(x0 + slot * (k + 0.5)))
            yt = int(round(base - h))
            yb = base
            # Clip into the cropped coordinate system.
            yt_r = max(0, yt - roi_y0)
            yb_r = min(rh - 1, yb - roi_y0)
            colour = self.grad_x[0, x]
            # Three vertical bands: deep base, saturated body, bright shoulder.
            y_mid = int(round(yb - h * 0.58))
            y_hi = int(round(yb - h * 0.84))
            cbase = np.clip(colour * 0.35, 0, 255).astype(int).tolist()
            cmain = np.clip(colour * 0.92, 0, 255).astype(int).tolist()
            chi = np.clip(colour * 0.80 + 255 * 0.20, 0, 255).astype(int).tolist()
            cv2.line(core, (x, yb_r), (x, max(0, y_mid - roi_y0)), cbase, 10, cv2.LINE_AA)
            cv2.line(core, (x, y_mid - roi_y0), (x, max(0, y_hi - roi_y0)), cmain, 10, cv2.LINE_AA)
            cv2.line(core, (x, y_hi - roi_y0), (x, yt_r + 5), chi, 10, cv2.LINE_AA)
            cv2.circle(core, (x, yt_r + 5), 5, chi, -1, cv2.LINE_AA)

            # Peak cap: only drawn when it has fallen far enough to read clearly.
            peak_vis = float(peaks[k])
            ph = 6.0 + (max_h - 6.0) * peak_vis
            if ph > h + 7.0:
                pty = base - ph - 4
                pt_r = pty - roi_y0
                if pt_r > 1 and pt_r < rh - 2:
                    cv2.line(tips, (x - 4, int(pt_r)), (x + 4, int(pt_r)), 170, 2, cv2.LINE_AA)

            # Reflection, painted in a separate one-channel mask then blurred.
            rl = int(h * 0.26)
            if rl > 2:
                cv2.line(refl, (x, base + 3 - roi_y0), (x, min(rh - 1, base + 3 + rl - roi_y0)),
                         int(np.clip(90 + 100 * vis, 0, 255)), 9, cv2.LINE_AA)

        # The colored core is already RGB-weighed; build glow from its luminance.
        lum = cv2.cvtColor(core, cv2.COLOR_BGR2GRAY)
        glow = cv2.GaussianBlur(lum, (0, 0), 8.0)
        glow_col = self._tint(glow, 0, W, gain=0.70)
        roi[...] = cv2.add(roi, glow_col)
        roi[...] = cv2.add(roi, core)
        self._add_mask(roi, tips, 0, W, gain=0.46, white=0.35)
        if refl.any():
            refl_blur = cv2.GaussianBlur(refl, (0, 0), 2.0)
            refl_col = self._tint(refl_blur, 0, W, gain=0.29)
            roi[...] = cv2.add(roi, refl_col)

    def _peaks_for_frame(self, f: int) -> np.ndarray:
        return self.eq_peaks[:, f]

    def _setup_equalizer_peaks(self):
        vis = np.clip((self.v64 - 0.10) / 0.82, 0.0, 1.0) ** 0.95
        height = vis * (0.90 + 0.12 * self.energy)
        peaks = np.zeros_like(height, dtype=np.float32)
        cur = np.zeros(64, dtype=np.float32)
        for i in range(self.n_frames):
            cur = np.maximum(cur - 0.0065, height[:, i])
            peaks[:, i] = cur
        self.eq_peaks = peaks

    # -------------------------------------------------------------------- HUD
    def _setup_hud(self):
        self.f_title = ImageFont.truetype(SONGTI, 94, index=1)
        self.f_label = ImageFont.truetype(AVENIR, 19, index=2)
        self.f_label_sm = ImageFont.truetype(AVENIR, 16, index=2)
        self.f_micro = ImageFont.truetype(AVENIR, 15, index=5)
        self.f_time = ImageFont.truetype(DIN, 27)
        self.f_slash = ImageFont.truetype(AVENIR, 17, index=2)

        hud = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(hud)
        warm = (247, 243, 231, 255)
        soft = (187, 208, 230, 222)
        dim = (128, 153, 183, 186)
        accent = (123, 236, 255, 255)
        gold = (255, 200, 117, 255)

        def tracked(xy, text, font, fill, tracking=0.0, align="left"):
            x, y = xy
            chars = list(text)
            widths = [d.textlength(ch, font=font) for ch in chars]
            total = sum(widths) + tracking * max(0, len(chars) - 1)
            if align == "right":
                x -= total
            elif align == "center":
                x -= total / 2.0
            for ch, cw in zip(chars, widths):
                d.text((x, y), ch, font=font, fill=fill, anchor="la")
                x += cw + tracking
            return total

        # Top-left title block.
        d.rectangle((84, 57, 124, 59), fill=accent)
        tracked((136, 47), "GARNiDELiA   /   LIVE ARCHIVE", self.f_micro, soft, 2.1)
        tracked((80, 59), "極楽浄土", self.f_title, warm, 0.5)
        d.line((86, 187, 224, 187), fill=(221, 235, 244, 105), width=1)
        d.polygon([(238, 187), (242, 183), (246, 187), (242, 191)], fill=gold)
        tracked((86, 195), "GOKURAKU JODO", self.f_label, (223, 231, 238, 236), 3.5)
        tracked((86, 222), "ABYSSAL BLOOM   ·   TIDAL FREQUENCY STUDY / 01", self.f_micro, accent, 1.8)

        # Top-right metadata.
        tracked((1836, 48), "CLIMAX CUT   /   40 SECONDS", self.f_label, accent, 2.0, "right")
        tracked((1836, 78), "129.2 BPM   ·   02:55 — 03:35", self.f_label_sm, soft, 1.15, "right")
        tracked((1836, 104), "LIVE EXCERPT   ·   STEREO 48 kHz", self.f_micro, dim, 1.8, "right")

        # Footer (left).
        tracked((84, 1035), "NIGHT TIDE EDITION   /   STEREO", self.f_micro, dim, 1.7)
        # Footer (right): the changing digits are added per frame.
        self.hud_static = hud
        self._hud_colors = dict(warm=warm, soft=soft, dim=dim, accent=accent, gold=gold)

    def _compose_hud(self, frame: np.ndarray, t: float, f: int) -> np.ndarray:
        hud = self.hud_static.copy()
        d = ImageDraw.Draw(hud)
        c = self._hud_colors
        total = self.selection["clip_seconds"]
        mm, ss = divmod(int(t + 1e-6), 60)
        now = f"{mm:02d}:{ss:02d}"
        slash = f" / 00:{int(total):02d}"
        w_now = d.textlength(now, font=self.f_time)
        w_slash = d.textlength(slash, font=self.f_slash)
        group_x = 1836 - (w_now + w_slash)
        # Timecode baseline aligned to footer micro text.
        d.text((group_x, 1029), now, font=self.f_time, fill=c["warm"], anchor="la")
        d.text((group_x + w_now, 1034), slash, font=self.f_slash, fill=c["dim"], anchor="la")

        rgba = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)).convert("RGBA")
        rgba.alpha_composite(hud)
        return cv2.cvtColor(np.asarray(rgba.convert("RGB")), cv2.COLOR_RGB2BGR)

    def _draw_progress(self, frame: np.ndarray, t: float) -> None:
        y = 1069
        x0, x1 = 84, 1836
        cv2.line(frame, (x0, y), (x1, y), (46, 55, 66), 1, cv2.LINE_AA)
        xh = int(round(x0 + (x1 - x0) * np.clip(t / DURATION, 0, 1)))
        # Draw the active rail as a warm-to-cyan gradient in 12 segments.
        for k in range(12):
            xa = int(round(x0 + (xh - x0) * k / 12))
            xb = int(round(x0 + (xh - x0) * (k + 1) / 12))
            if xb > xa:
                colour = self.grad_x[0, min(W - 1, xa)]
                cv2.line(frame, (xa, y), (xb, y), tuple(int(v) for v in colour), 2, cv2.LINE_AA)
        cv2.circle(frame, (xh, y), 4, (255, 246, 228), -1, cv2.LINE_AA)
        cv2.circle(frame, (xh, y), 7, (112, 207, 236), 1, cv2.LINE_AA)

    # -------------------------------------------------------------- grain
    def _setup_grain(self):
        rng = np.random.default_rng(51)
        self.grain = [
            rng.normal(128.0, 18.0, (H // 2, W // 2, 1)).astype(np.float32).repeat(3, axis=2)
            for _ in range(4)
        ]

    # --------------------------------------------------------------- frame API
    def frame(self, f: int) -> np.ndarray:
        f = int(np.clip(f, 0, self.n_frames - 1))
        t = f / FPS
        e = float(self.energy[f])
        bass = float(self.bass_abs[f])
        mid = float(self.mid_abs[f])
        pulse = float(self.beat_pulse_at(t))

        frame = self.bg.copy()

        # Twinkling star field (only the upper 760 rows are populated).
        w0 = 0.54 + 0.24 * math.sin(2 * math.pi * 0.10 * t + 0.3) + 0.10 * e
        w1 = 0.52 + 0.24 * math.sin(2 * math.pi * 0.073 * t + 1.9) + 0.10 * float(self.high[f])
        frame[:760] = cv2.addWeighted(frame[:760], 1.0, self.star_layers[0], w0, 0)
        frame[:760] = cv2.addWeighted(frame[:760], 1.0, self.star_layers[1], w1, 0)
        frame = cv2.addWeighted(frame, 1.0, self.amb_cyan, 0.16 + 0.24 * e, 0)
        frame = cv2.addWeighted(frame, 1.0, self.amb_violet, 0.14 + 0.23 * mid, 0)
        frame = cv2.addWeighted(frame, 1.0, self.amb_warm, 0.03 + 0.22 * bass + 0.15 * pulse, 0)

        # Far and middle sea first, then the orb, then near water over its base.
        for i in range(5):
            self._draw_sea_layer(frame, i, t, f)
        self._draw_orb(frame, t, f)
        for i in range(5, len(self.layers)):
            self._draw_sea_layer(frame, i, t, f)
        self._draw_water_shimmer(frame, t, f)
        self._draw_particles(frame, t)
        self._draw_equalizer(frame, t, f)

        # Subtle animated grain, before the HUD.
        g = cv2.resize(self.grain[(f // 2) % len(self.grain)], (W, H), interpolation=cv2.INTER_LINEAR)
        frame = cv2.addWeighted(frame, 1.0, g, 0.025, -128.0 * 0.025)

        frame = self._compose_hud(frame, t, f)
        self._draw_progress(frame, t)

        # Opening / closing fades are matched to the audio's 350/1300 ms fades.
        fade_in = float(smoothstep(t / 0.36)) if t < 0.36 else 1.0
        fade_out = float(smoothstep((DURATION - 0.08 - t) / 1.22)) if t > DURATION - 1.30 else 1.0
        fade = min(fade_in, fade_out)
        if fade < 0.9999:
            frame = cv2.convertScaleAbs(frame, alpha=fade)
        return frame


def save_still(frame: np.ndarray, path: str | Path) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), frame, [cv2.IMWRITE_PNG_COMPRESSION, 3])
