#!/usr/bin/env python3
"""Clean, song-neutral visualiser scenes for the split deliverables.

Two independent scenes share the same FFT / beat features as the original
ABYSSAL BLOOM film:

* OceanScene    — a full-frame, fourteen-layer surge field; no bars, no orb,
                   no lettering, no song-specific symbol.
* SpectrumScene — a 96-column logarithmic frequency analyser; no waves, no orb,
                   no lettering, no song-specific symbol.

Both deliberately use a restrained dark backdrop.  Neither scene draws any
song title, artist name, 極 emblem, BPM card or theme text.
"""

from __future__ import annotations

import math
import types

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from tidal_renderer import (
    AVENIR,
    DURATION,
    FPS,
    H,
    N_FRAMES,
    W,
    TidalRenderer,
    smoothstep,
)


def add_gaussian_mask(colour_rgb, cx, cy, sx, sy, strength=1.0):
    """Return a uint8 BGR additive mask for a soft elliptical light."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    u = xx / (W - 1)
    v = yy / (H - 1)
    g = np.exp(-0.5 * (((u - cx) / sx) ** 2 + ((v - cy) / sy) ** 2)).astype(np.float32)
    rgb = np.asarray(colour_rgb, dtype=np.float32)
    return np.clip(g[..., None] * rgb[None, None, ::-1] * 255.0 * strength, 0, 255).astype(np.uint8)


def make_vignette(strength=0.48, inner=0.45, outer=0.93):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    u = xx / (W - 1)
    v = yy / (H - 1)
    r = np.sqrt(((u - 0.5) * 1.06) ** 2 + ((v - 0.5) * 1.0) ** 2)
    factor = 1.0 - strength * np.clip((r - inner) / (outer - inner), 0.0, 1.0) ** 1.55
    return np.clip(factor * 255.0, 0, 255).astype(np.uint8)[..., None].repeat(3, axis=2)


def base_gradient(stops_v, stops_rgb, extra_blobs=()):
    """Build a noise-textured dark background (returns RGB float array)."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    u = xx / (W - 1)
    v = yy / (H - 1)
    sv = np.asarray(stops_v, dtype=np.float32)
    sc = np.asarray(stops_rgb, dtype=np.float32)
    rgb = np.stack([np.interp(v, sv, sc[:, c]) for c in range(3)], axis=-1).astype(np.float32)
    for colour, cx, cy, sx, sy, strength in extra_blobs:
        g = np.exp(-0.5 * (((u - cx) / sx) ** 2 + ((v - cy) / sy) ** 2)).astype(np.float32)
        rgb += g[..., None] * np.asarray(colour, dtype=np.float32) * strength
    rng = np.random.default_rng(809)
    low = cv2.resize(rng.random((13, 23), dtype=np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
    mid = cv2.resize(rng.random((51, 87), dtype=np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
    rgb *= (0.89 + 0.15 * low + 0.04 * mid)[..., None]
    rgb = np.clip(rgb, 0.0, 1.0)
    return rgb, u, v


class SoloBase:
    def __init__(self, features_path=None):
        # Reuse the feature loader, palette and high-quality drawing helpers.
        self.lib = TidalRenderer(features_path) if features_path else TidalRenderer()
        self.v64 = self.lib.v64
        self.energy = self.lib.energy
        self.bass_abs = self.lib.bass_abs
        self.mid_abs = self.lib.mid_abs
        self.high = self.lib.high
        self.onset = self.lib.onset
        self.onset_raw = self.lib.onset_raw
        self.beats = self.lib.beats
        self.beat_strength = self.lib.beat_strength
        self.n_frames = self.lib.n_frames
        self.grad_x = self.lib.grad_x
        self.grad_u8 = self.lib.grad_u8
        self.vignette = make_vignette()
        # Pre-upscaled film grain tiles.
        self.grain_full = [
            cv2.resize(g.astype(np.float32), (W, H), interpolation=cv2.INTER_LINEAR).astype(np.float32)
            for g in self.lib.grain
        ]

    def beat_pulse(self, t: float) -> float:
        return float(self.lib.beat_pulse_at(t))

    def add_grain(self, frame, f, strength=0.017):
        g = self.grain_full[(f // 2) % len(self.grain_full)]
        return cv2.addWeighted(frame, 1.0, g, strength, -128.0 * strength)

    def finish_fades(self, frame, t):
        fade_in = float(smoothstep(t / 0.36)) if t < 0.36 else 1.0
        fade_out = float(smoothstep((DURATION - 0.08 - t) / 1.22)) if t > DURATION - 1.30 else 1.0
        fade = min(fade_in, fade_out)
        if fade < 0.9999:
            frame = cv2.convertScaleAbs(frame, alpha=fade)
        return frame


# ---------------------------------------------------------------------------
# Scene 1: pure ocean field
# ---------------------------------------------------------------------------


OCEAN_Y0 = 350
OCEAN_SPECS = [
    # base y, amplitude, wavelength px, angular speed, phase, glow, foam count
    (360.0, 4.5, 108.0, 0.82, 0.30, 0.46, 12),
    (371.0, 6.5, 134.0, 0.95, 2.10, 0.51, 14),
    (385.0, 9.0, 164.0, 1.08, 4.30, 0.56, 16),
    (402.0, 12.0, 198.0, 1.22, 1.00, 0.61, 18),
    (424.0, 16.0, 238.0, 1.36, 5.20, 0.67, 20),
    (450.0, 21.0, 286.0, 1.50, 2.80, 0.73, 22),
    (482.0, 27.0, 342.0, 1.64, 0.20, 0.79, 24),
    (521.0, 34.0, 408.0, 1.78, 3.70, 0.85, 26),
    (568.0, 42.0, 484.0, 1.93, 1.60, 0.91, 28),
    (626.0, 51.0, 574.0, 2.08, 4.40, 0.96, 30),
    (698.0, 61.0, 682.0, 2.24, 2.20, 1.00, 32),
    (787.0, 71.0, 810.0, 2.40, 0.60, 1.04, 34),
    (895.0, 81.0, 958.0, 2.56, 3.00, 1.06, 36),
    (1017.0, 46.0, 1110.0, 2.74, 1.40, 1.04, 28),
]


def configure_ocean(lib: TidalRenderer, y0: int, specs):
    """Re-geometry the proven wave engine for a taller, horizon-free sea."""
    lib.sea_y0 = y0
    lib.sea_h = H - y0
    lib.sea_x = np.linspace(0.0, W - 1.0, 385, dtype=np.float32)
    lib.layers = []
    for i, (base, amp, wave, speed, phase, glow, foam_n) in enumerate(specs):
        lib.layers.append(
            dict(
                base=base, amp=amp, wave=wave, speed=speed, phase=phase, glow=glow,
                k=2.0 * np.pi / wave, foam_n=foam_n, index=i,
            )
        )
    depth = np.linspace(0.0, 1.0, lib.sea_h, dtype=np.float32)[:, None, None]
    dgrad = np.clip(1.16 - 0.66 * depth, 0.0, 1.2)
    dark_rgb = np.array([4.0, 10.0, 21.0], dtype=np.float32)
    lib.sea_fill = []
    for i in range(len(specs)):
        t = i / (len(specs) - 1)
        lf = 1.10 - 0.26 * t
        wash = lib.grad_x[0, :, :] * (0.115 - 0.020 * t)
        base = dark_rgb[None, None, :] * lf + wash[None, :, :]
        xx = np.linspace(0, 1, W, dtype=np.float32)[None, :, None]
        base = base * (0.82 + 0.26 * np.sin(xx * np.pi + i * 0.41) ** 2)
        lib.sea_fill.append(np.clip(dgrad * base, 0, 255).astype(np.uint8))
    rng = np.random.default_rng(731)
    lib.foam = []
    for layer in lib.layers:
        n = layer["foam_n"]
        lib.foam.append(
            dict(
                x0=rng.uniform(18, W - 20, n).astype(np.float32),
                ph=rng.random(n).astype(np.float32),
                rate=rng.uniform(0.48, 1.05, n).astype(np.float32),
                drift=rng.uniform(-36, 36, n).astype(np.float32),
                rise=rng.uniform(7, 20, n).astype(np.float32),
                size=rng.integers(1, 3, n).astype(np.int32),
            )
        )


def ocean_surge_wave(self: TidalRenderer, layer: dict, t: float, f: int):
    """A much more violent swell: bass + onset + beat drive large crests.

    The first split version used a gentle 0.72–1.36 amplitude envelope.  This
    one lets a strong kick lift the surface by up to ~1.9× and adds a
    cross-swell that arrives with the transient, so crests visibly jack up
    and re-shape instead of only gliding sideways.
    """
    i = layer["index"]
    x = self.sea_x
    b = float(self.bass_abs[f])
    on = float(self.onset_raw[f])
    pulse = float(self.beat_pulse_at(t))
    surge = np.clip(0.54 + 0.62 * b + 0.30 * on + 0.55 * pulse, 0.55, 1.95)
    swell = 0.78 + 0.22 * np.sin(0.0035 * x + 0.55 * t + i * 1.73)
    swell += 0.12 * np.sin(0.0015 * x - 0.43 * t + i * 0.91)
    swell = np.clip(swell, 0.48, 1.22)
    amp = layer["amp"] * surge * swell
    flow = 1.0 + 0.20 * (b - 0.7) + 0.16 * pulse
    p = layer["k"] * x + layer["speed"] * flow * t + layer["phase"]
    p2 = 1.83 * p + 0.90 + 0.25 * t + i * 0.31
    p3 = 2.93 * p - 0.35 + 0.38 * np.sin(0.0018 * x + 0.31 * t + i)
    cross = 0.12 * np.sin(
        0.0074 * x - 1.9 * t + i * 0.77 + 1.8 * np.sin(0.0013 * x + 0.4 * t)
    ) * (0.45 + 0.35 * on + 0.55 * pulse)
    surf = (
        0.54 * np.sin(p)
        + 0.28 * np.sin(p2)
        + 0.16 * np.sin(p3)
        + 0.07 * np.sin(4.6 * p + 0.7 * t)
        + cross
    )
    y = layer["base"] - amp * surf
    return y, surf


class OceanScene(SoloBase):
    def __init__(self):
        super().__init__()
        self.lib._wave = types.MethodType(ocean_surge_wave, self.lib)
        configure_ocean(self.lib, OCEAN_Y0, OCEAN_SPECS)
        self._setup_background()
        self._setup_shimmer()
        self._setup_spray()

    def _setup_background(self):
        horizon = OCEAN_Y0 / (H - 1)
        rgb, u, v = base_gradient(
            [0.0, horizon * 0.62, horizon, 1.0],
            [
                [0.004, 0.007, 0.021],
                [0.009, 0.022, 0.054],
                [0.015, 0.036, 0.074],
                [0.004, 0.010, 0.024],
            ],
            extra_blobs=[
                ([0.018, 0.23, 0.33], 0.20, horizon * 0.57, 0.25, 0.20, 0.82),
                ([0.20, 0.055, 0.35], 0.81, horizon * 0.48, 0.24, 0.20, 0.76),
                ([0.20, 0.12, 0.24], 0.50, horizon * 0.99, 0.34, 0.060, 0.64),
            ],
        )
        # Soft aurora ribbons, low contrast, no iconography.
        beam1 = np.exp(-((u - (0.16 + 0.06 * np.sin(v * 13.0 + 0.8))) / 0.055) ** 2)
        beam1 *= np.exp(-0.5 * ((v - horizon * 0.55) / (horizon * 0.62)) ** 2)
        rgb += beam1[..., None] * np.array([0.008, 0.085, 0.12], np.float32) * 0.55
        beam2 = np.exp(-((u - (0.84 + 0.05 * np.sin(v * 14.0 + 2.3))) / 0.050) ** 2)
        beam2 *= np.exp(-0.5 * ((v - horizon * 0.50) / (horizon * 0.58)) ** 2)
        rgb += beam2[..., None] * np.array([0.14, 0.03, 0.19], np.float32) * 0.48

        # Thin luminous horizon haze.
        haze = np.exp(-0.5 * ((v - horizon) / 0.012) ** 2) * (0.55 + 0.45 * np.exp(-((u - 0.5) / 0.36) ** 2))
        rgb += haze[..., None] * np.array([0.055, 0.17, 0.23], np.float32) * 0.68
        rgb = np.clip(rgb, 0.0, 1.0)
        self.bg = np.ascontiguousarray((rgb[..., ::-1] * 255.0).astype(np.uint8))
        self.amb_teal = add_gaussian_mask([0.02, 0.25, 0.34], 0.20, horizon * 0.68, 0.25, 0.22, 1.0)
        self.amb_violet = add_gaussian_mask([0.20, 0.06, 0.34], 0.80, horizon * 0.58, 0.25, 0.23, 1.0)
        self.amb_haze = add_gaussian_mask([0.22, 0.11, 0.24], 0.50, horizon, 0.35, 0.060, 1.0)

    def _setup_shimmer(self):
        rng = np.random.default_rng(1217)
        self.shimmer_n = 30
        self.shimmer_y = (OCEAN_Y0 + 55.0 + 14.0 * np.arange(self.shimmer_n)).astype(np.float32)
        self.shimmer_halfw = (34.0 + 12.2 * np.arange(self.shimmer_n)).astype(np.float32)
        self.shimmer_phase = rng.uniform(0, 2 * np.pi, (self.shimmer_n, 4)).astype(np.float32)
        self.shimmer_rate = rng.uniform(0.85, 2.15, (self.shimmer_n, 4)).astype(np.float32)

    def _setup_spray(self):
        """Salt-spray bursts thrown off crests on every beat."""
        rng = np.random.default_rng(4417)
        self.sprays = []
        nlayers = len(self.lib.layers)
        for beat, strength in zip(self.beats, self.beat_strength):
            f = int(np.clip(round(float(beat) * FPS), 0, self.n_frames - 1))
            n = int(round(10 + 18 * float(strength)))
            layer_ids = rng.integers(6, nlayers, n)
            xs = []
            ys = []
            lids = []
            for j in range(n):
                li = int(layer_ids[j])
                layer = self.lib.layers[li]
                y_be, surf_be = self.lib._wave(layer, float(beat), f)
                # Spawn only from the upper part of a crest.
                valid = np.where(surf_be > 0.24)[0]
                if len(valid) == 0:
                    continue
                idx = int(valid[rng.integers(0, len(valid))])
                xs.append(float(self.lib.sea_x[idx]))
                ys.append(float(y_be[idx]) - 3.0)
                lids.append(li)
            npn = len(xs)
            if npn == 0:
                continue
            xs = np.asarray(xs, np.float32)
            ys = np.asarray(ys, np.float32)
            lids = np.asarray(lids, np.int32)
            vx = rng.uniform(-115.0, 115.0, npn).astype(np.float32)
            vy = rng.uniform(-285.0, -90.0, npn).astype(np.float32)
            life = rng.uniform(0.45, 1.15, npn).astype(np.float32)
            delay = rng.uniform(0.0, 0.05, npn).astype(np.float32)
            size = rng.integers(1, 4, npn).astype(np.int32)
            self.sprays.append((float(beat), float(strength), xs, ys, lids, vx, vy, life, delay, size))

    def _draw_spray(self, frame, t):
        mask = np.zeros((H, W), np.uint8)
        any_on = False
        for beat, strength, xs, ys, lids, vx, vy, life, delay, size in self.sprays:
            elapsed = t - beat
            if elapsed <= 0.0 or elapsed > 1.25:
                continue
            for j in range(len(xs)):
                d = elapsed - float(delay[j])
                lf = float(life[j])
                if d <= 0.0 or d >= lf:
                    continue
                prog = d / lf
                x = float(xs[j]) + float(vx[j]) * d
                y = float(ys[j]) + float(vy[j]) * d + 140.0 * d * d
                xp = float(xs[j]) + float(vx[j]) * max(0.0, d - 0.04)
                yp = float(ys[j]) + float(vy[j]) * max(0.0, d - 0.04) + 140.0 * max(0.0, d - 0.04) ** 2
                alpha = (1.0 - prog) ** 1.35 * (0.30 + 0.70 * strength)
                if alpha < 0.035 or not (2 <= x < W - 2 and 2 <= y < H - 2):
                    continue
                val = int(np.clip(alpha * 255.0, 0, 255))
                thick = int(size[j])
                cv2.line(mask, (int(xp), int(yp)), (int(x), int(y)), int(val * 0.65),
                         thick, cv2.LINE_AA)
                cv2.circle(mask, (int(x), int(y)), max(1, thick - 1), val, -1, cv2.LINE_AA)
                any_on = True
        if any_on:
            self.lib._add_mask(frame, mask, 0, W, gain=0.90, white=0.42)
            self.lib._add_glow_mask(frame, mask, 0, W, gain=0.62, sigma=4.0, white=0.14)

    def _camera_surge(self, frame, t, f):
        """A restrained, beat-driven push-in + drift gives the swell force."""
        pulse = self.beat_pulse(t)
        bass = float(self.bass_abs[f])
        zoom = 1.018 + 0.010 * bass + 0.032 * pulse
        angle = 0.22 * math.sin(0.70 * t) + 0.09 * math.sin(1.33 * t)
        dx = 5.0 * math.sin(1.9 * t) + 15.0 * pulse * math.sin(6.2 * t + 1.1)
        dy = 3.0 * math.cos(1.3 * t) + 9.0 * pulse * math.sin(7.4 * t + 0.3)
        matrix = cv2.getRotationMatrix2D((W / 2, H / 2), angle, zoom)
        matrix[0, 2] += dx
        matrix[1, 2] += dy
        return cv2.warpAffine(
            frame, matrix, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT
        )

    def _draw_shimmer(self, frame, t, f):
        y0 = OCEAN_Y0 + 35
        h = H - y0
        mask = np.zeros((h, W), np.uint8)
        energy = float(self.energy[f])
        bass = float(self.bass_abs[f])
        pulse = self.beat_pulse(t)
        for i in range(self.shimmer_n):
            decay = (1.0 - i / self.shimmer_n) ** 0.85
            halfw = float(self.shimmer_halfw[i])
            cx = W / 2 + 28.0 * math.sin(0.55 * t + i * 0.74) + 10.0 * math.sin(1.1 * t + i * 1.83)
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
                         val, 2 if i < 15 else 3, cv2.LINE_AA)
        if mask.any():
            glow = cv2.GaussianBlur(mask, (0, 0), 4.0)
            roi = frame[y0:, :]
            self.lib._add_mask(roi, mask, 0, W, gain=0.32, white=0.56)
            self.lib._add_mask(roi, glow, 0, W, gain=0.18, white=0.35)

    def frame(self, f: int) -> np.ndarray:
        f = int(np.clip(f, 0, self.n_frames - 1))
        t = f / FPS
        e = float(self.energy[f])
        bass = float(self.bass_abs[f])
        mid = float(self.mid_abs[f])
        pulse = self.beat_pulse(t)
        frame = self.bg.copy()
        frame = cv2.addWeighted(frame, 1.0, self.amb_teal, 0.13 + 0.20 * e, 0)
        frame = cv2.addWeighted(frame, 1.0, self.amb_violet, 0.10 + 0.18 * mid, 0)
        frame = cv2.addWeighted(frame, 1.0, self.amb_haze, 0.10 + 0.14 * bass + 0.32 * pulse, 0)
        # The full-screen sea: far crests first, near swells last.
        for i in range(len(self.lib.layers)):
            self.lib._draw_sea_layer(frame, i, t, f)
        self._draw_shimmer(frame, t, f)
        self._draw_spray(frame, t)
        if pulse > 0.02:
            frame = cv2.convertScaleAbs(frame, alpha=1.0 + 0.035 * pulse)
        frame = cv2.multiply(frame, self.vignette, scale=1.0 / 255.0)
        frame = self.add_grain(frame, f, 0.016)
        frame = self._camera_surge(frame, t, f)
        return self.finish_fades(frame, t)


# ---------------------------------------------------------------------------
# Scene 2: pure logarithmic spectrum columns
# ---------------------------------------------------------------------------


class SpectrumScene(SoloBase):
    NBARS = 96
    X0, X1 = 150, 1770
    BASE_Y = 856
    MAX_H = 490

    def __init__(self):
        super().__init__()
        self._setup_features()
        self._setup_background()
        self._setup_grid_and_labels()
        self._setup_sparks()

    def _setup_features(self):
        # 64 log bands -> 96 evenly spaced visual columns.
        src = np.arange(64, dtype=np.float32)
        dst = np.linspace(0.0, 63.0, self.NBARS, dtype=np.float32)
        self.v96 = np.empty((self.NBARS, self.n_frames), dtype=np.float32)
        for f in range(self.n_frames):
            self.v96[:, f] = np.interp(dst, src, self.v64[:, f])
        vis = np.clip((self.v96 - 0.10) / 0.82, 0.0, 1.0) ** 0.95
        height = vis * (0.90 + 0.12 * self.energy)
        peaks = np.empty_like(height)
        cur = np.zeros(self.NBARS, np.float32)
        for i in range(self.n_frames):
            cur = np.maximum(cur - 0.0100, height[:, i])
            peaks[:, i] = cur
        self.peaks = peaks
        self.slot = (self.X1 - self.X0) / self.NBARS
        self.bar_x = self.X0 + (np.arange(self.NBARS) + 0.5) * self.slot
        self.roi_y0 = self.BASE_Y - self.MAX_H - 20

    def _setup_background(self):
        rgb, u, v = base_gradient(
            [0.0, 0.45, 0.79, 1.0],
            [
                [0.005, 0.008, 0.024],
                [0.010, 0.014, 0.040],
                [0.016, 0.023, 0.060],
                [0.004, 0.006, 0.018],
            ],
            extra_blobs=[
                ([0.02, 0.15, 0.26], 0.23, 0.76, 0.30, 0.30, 0.85),
                ([0.20, 0.045, 0.28], 0.79, 0.72, 0.29, 0.30, 0.80),
                ([0.075, 0.085, 0.27], 0.50, 0.67, 0.31, 0.34, 0.62),
                ([0.055, 0.08, 0.17], 0.50, 0.16, 0.38, 0.18, 0.44),
            ],
        )
        rgb = np.clip(rgb, 0.0, 1.0)
        self.bg = np.ascontiguousarray((rgb[..., ::-1] * 255.0).astype(np.uint8))
        self.amb_teal = add_gaussian_mask([0.02, 0.18, 0.28], 0.23, 0.78, 0.29, 0.30, 1.0)
        self.amb_rose = add_gaussian_mask([0.22, 0.055, 0.28], 0.79, 0.73, 0.29, 0.30, 1.0)
        self.amb_core = add_gaussian_mask([0.075, 0.085, 0.27], 0.50, 0.72, 0.30, 0.31, 1.0)

    def _freq_x(self, freq):
        return self.X0 + math.log(freq / 35.0) / math.log(16000.0 / 35.0) * (self.X1 - self.X0)

    def _setup_grid_and_labels(self):
        grid = np.zeros((H, W), np.uint8)
        for y in (370, 440, 510, 580, 650, 720, 790):
            cv2.line(grid, (self.X0, y), (self.X1, y), 60, 1, cv2.LINE_AA)
        freqs = [50, 100, 200, 400, 800, 1600, 3200, 6400, 12800]
        labels = ["50", "100", "200", "400", "800", "1.6k", "3.2k", "6.4k", "12.8k"]
        label_xy = []
        for freq, text in zip(freqs, labels):
            x = int(round(self._freq_x(freq)))
            for ya in range(360, self.BASE_Y, 18):
                cv2.line(grid, (x, ya), (x, ya + 8), 38, 1, cv2.LINE_AA)
            cv2.line(grid, (x, self.BASE_Y + 4), (x, self.BASE_Y + 14), 150, 2, cv2.LINE_AA)
            label_xy.append((x, text))
        cv2.line(grid, (self.X0, self.BASE_Y), (self.X1, self.BASE_Y), 115, 1, cv2.LINE_AA)
        self.grid_mask = grid

        # RGBA label strip for the bottom 140 px, composited cheaply with numpy.
        strip_y0 = H - 140
        lab = Image.new("RGBA", (W, 140), (0, 0, 0, 0))
        d = ImageDraw.Draw(lab)
        small = ImageFont.truetype(AVENIR, 15, index=5)
        for x, text in label_xy:
            d.text((x, 1009 - strip_y0), text, font=small, fill=(164, 192, 216, 190), anchor="ms")
        tiny = ImageFont.truetype(AVENIR, 12, index=5)
        d.text((W // 2, 1046 - strip_y0), "F R E Q U E N C Y   /   H z", font=tiny,
               fill=(108, 134, 161, 160), anchor="ms")
        arr = np.asarray(lab, dtype=np.float32)
        self.label_rgb_bgr = np.ascontiguousarray(arr[..., :3][..., ::-1].astype(np.uint8))
        self.label_alpha = np.ascontiguousarray((arr[..., 3:4] / 255.0).astype(np.float32))
        self.label_y0 = strip_y0

    def _overlay_labels(self, frame):
        y0 = self.label_y0
        roi = frame[y0:].astype(np.float32)
        a = self.label_alpha
        roi = roi * (1.0 - a) + self.label_rgb_bgr.astype(np.float32) * a
        frame[y0:] = np.clip(roi, 0, 255).astype(np.uint8)

    def _height(self, f, k):
        vis = float(np.clip((float(self.v96[k, f]) - 0.10) / 0.82, 0.0, 1.0) ** 0.95)
        return 8.0 + (self.MAX_H - 8.0) * vis * (0.90 + 0.12 * float(self.energy[f]))

    def _setup_sparks(self):
        rng = np.random.default_rng(606)
        self.spark_events = []
        for beat, strength in zip(self.beats, self.beat_strength):
            f = int(np.clip(round(float(beat) * FPS), 0, self.n_frames - 1))
            n = int(round(4 + 7 * float(strength)))
            ks = rng.integers(0, self.NBARS, n)
            x0 = self.bar_x[ks].astype(np.float32)
            y0 = np.array([self.BASE_Y - self._height(f, int(k)) - 8.0 for k in ks], dtype=np.float32)
            vx = rng.uniform(-80.0, 80.0, n).astype(np.float32)
            vy = rng.uniform(-235.0, -80.0, n).astype(np.float32)
            lives = rng.uniform(0.45, 1.15, n).astype(np.float32)
            delays = rng.uniform(0.0, 0.045, n).astype(np.float32)
            sizes = rng.integers(1, 3, n).astype(np.int32)
            self.spark_events.append((float(beat), float(strength), x0, y0, vx, vy, lives, delays, sizes))

    def _draw_sparks(self, frame, t):
        mask = np.zeros((H, W), np.uint8)
        any_on = False
        for (beat, strength, x0s, y0s, vxs, vys, lives, delays, sizes) in self.spark_events:
            elapsed = t - beat
            if elapsed <= 0.0 or elapsed > 1.25:
                continue
            for j in range(len(x0s)):
                d = elapsed - float(delays[j])
                life = float(lives[j])
                if d <= 0.0 or d >= life:
                    continue
                prog = d / life
                x = float(x0s[j]) + float(vxs[j]) * d
                y = float(y0s[j]) + float(vys[j]) * d + 105.0 * d * d
                xp = float(x0s[j]) + float(vxs[j]) * max(0.0, d - 0.04)
                yp = float(y0s[j]) + float(vys[j]) * max(0.0, d - 0.04) + 105.0 * max(0.0, d - 0.04) ** 2
                alpha = (1.0 - prog) ** 1.6 * strength
                if alpha < 0.04 or not (0 <= x < W - 2 and 0 <= y < H - 2):
                    continue
                val = int(np.clip(alpha * 255.0, 0, 255))
                cv2.line(mask, (int(xp), int(yp)), (int(x), int(y)), int(val * 0.58),
                         int(sizes[j]), cv2.LINE_AA)
                cv2.circle(mask, (int(x), int(y)), int(sizes[j]), val, -1, cv2.LINE_AA)
                any_on = True
        if any_on:
            self.lib._add_mask(frame, mask, 0, W, gain=0.86, white=0.25)
            self.lib._add_glow_mask(frame, mask, 0, W, gain=0.62, sigma=4.5, white=0.08)

    def _draw_bars(self, frame, t, f):
        base_rel = self.BASE_Y - self.roi_y0
        rh = H - self.roi_y0
        roi = frame[self.roi_y0:]
        core = np.zeros((rh, W, 3), np.uint8)
        tips = np.zeros((rh, W), np.uint8)
        pulse = self.beat_pulse(t)
        energy = float(self.energy[f])
        for k in range(self.NBARS):
            val = float(self.v96[k, f])
            vis = float(np.clip((val - 0.10) / 0.82, 0.0, 1.0) ** 0.95)
            h = 8.0 + (self.MAX_H - 8.0) * vis * (0.90 + 0.12 * energy) + 7.0 * pulse
            h = min(h, self.MAX_H + 18.0)
            x = int(round(float(self.bar_x[k])))
            yt = int(round(self.BASE_Y - h))
            yt_r = max(0, yt - self.roi_y0)
            yb_r = base_rel
            color = self.grad_x[0, x]
            y_mid = int(round(self.BASE_Y - h * 0.60))
            y_hi = int(round(self.BASE_Y - h * 0.84))
            y_tip = int(round(self.BASE_Y - h * 0.95))
            cbase = np.clip(color * 0.30, 0, 255).astype(int).tolist()
            cmain = np.clip(color * 0.89, 0, 255).astype(int).tolist()
            chi = np.clip(color * 0.84 + 255 * 0.16, 0, 255).astype(int).tolist()
            ctip = np.clip(color * 0.70 + 255 * 0.30, 0, 255).astype(int).tolist()
            cv2.line(core, (x, yb_r), (x, y_mid - self.roi_y0), cbase, 9, cv2.LINE_AA)
            cv2.line(core, (x, y_mid - self.roi_y0), (x, y_hi - self.roi_y0), cmain, 9, cv2.LINE_AA)
            cv2.line(core, (x, y_hi - self.roi_y0), (x, yt_r + 5), chi, 9, cv2.LINE_AA)
            cv2.line(core, (x, yt_r + 8), (x, yt_r + 5), ctip, 9, cv2.LINE_AA)
            cv2.circle(core, (x, yt_r + 5), 4, ctip, -1, cv2.LINE_AA)

            peak = float(self.peaks[k, f])
            ph = 8.0 + (self.MAX_H - 8.0) * peak
            if ph > h + 10.0:
                pty = int(round(self.BASE_Y - ph - 5)) - self.roi_y0
                if 2 < pty < rh - 2:
                    cv2.line(tips, (x - 5, pty), (x + 5, pty), 155, 2, cv2.LINE_AA)

        lum = cv2.cvtColor(core, cv2.COLOR_BGR2GRAY)
        near_glow = cv2.GaussianBlur(lum, (0, 0), 9.0)
        far_glow = cv2.GaussianBlur(lum, (0, 0), 24.0)
        roi[...] = cv2.add(roi, self.lib._tint(far_glow, 0, W, gain=0.30))
        roi[...] = cv2.add(roi, self.lib._tint(near_glow, 0, W, gain=0.62))
        roi[...] = cv2.add(roi, core)
        self.lib._add_mask(roi, tips, 0, W, gain=0.38, white=0.35)

        # Mirror reflection of the most recent bars, faded and softly blurred.
        ref_h = min(int(self.MAX_H * 0.24), H - (self.BASE_Y + 4))
        src = cv2.flip(core[:base_rel], 0)[:ref_h].astype(np.float32)
        fade = (np.linspace(1.0, 0.08, ref_h, dtype=np.float32) ** 1.25)[:, None, None]
        refl = np.clip(cv2.GaussianBlur(src, (0, 0), 1.6) * fade * 0.38, 0, 255).astype(np.uint8)
        d0 = base_rel + 4
        d1 = d0 + ref_h
        if d0 < rh:
            cropped = refl[: max(0, rh - d0)]
            if cropped.size:
                roi[d0:d1] = cv2.add(roi[d0:d1], cropped)

    def frame(self, f: int) -> np.ndarray:
        f = int(np.clip(f, 0, self.n_frames - 1))
        t = f / FPS
        e = float(self.energy[f])
        bass = float(self.bass_abs[f])
        mid = float(self.mid_abs[f])
        pulse = self.beat_pulse(t)
        frame = self.bg.copy()
        frame = cv2.addWeighted(frame, 1.0, self.amb_teal, 0.13 + 0.19 * e, 0)
        frame = cv2.addWeighted(frame, 1.0, self.amb_rose, 0.11 + 0.17 * mid, 0)
        frame = cv2.addWeighted(frame, 1.0, self.amb_core, 0.09 + 0.14 * bass + 0.16 * pulse, 0)
        self.lib._add_mask(frame, self.grid_mask, 0, W, gain=0.36 + 0.12 * pulse, white=0.30)
        self._draw_bars(frame, t, f)
        self._draw_sparks(frame, t)
        frame = cv2.multiply(frame, self.vignette, scale=1.0 / 255.0)
        frame = self.add_grain(frame, f, 0.016)
        self._overlay_labels(frame)
        return self.finish_fades(frame, t)


def save_still(frame, path):
    cv2.imwrite(str(path), frame, [cv2.IMWRITE_PNG_COMPRESSION, 3])
