#!/usr/bin/env python3
"""LIQUID CHROME — a ferrofluid mercury orb that spires up with the spectrum."""

from __future__ import annotations

import math

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter1d

from solo_renderer import SoloBase, add_gaussian_mask, base_gradient
from tidal_renderer import FPS, H, W


class LiquidChromeScene(SoloBase):
    CX, CY = 960, 530
    R0 = 176.0
    HR = 440
    NA = 720

    def __init__(self):
        super().__init__()
        self._setup_background()
        self._setup_blob()

    def _setup_background(self):
        rgb, u, v = base_gradient(
            [0.0, 0.42, 0.74, 1.0],
            [
                [0.004, 0.006, 0.019],
                [0.009, 0.014, 0.040],
                [0.018, 0.019, 0.057],
                [0.003, 0.004, 0.012],
            ],
            extra_blobs=[
                ([0.020, 0.19, 0.33], 0.25, 0.46, 0.26, 0.27, 0.86),
                ([0.23, 0.05, 0.30], 0.77, 0.48, 0.27, 0.28, 0.86),
                ([0.075, 0.08, 0.27], 0.50, 0.54, 0.29, 0.29, 0.56),
                ([0.20, 0.10, 0.16], 0.50, 0.86, 0.31, 0.11, 0.48),
            ],
        )
        self.bg = np.ascontiguousarray((np.clip(rgb, 0, 1)[..., ::-1] * 255).astype(np.uint8))
        self.amb_left = add_gaussian_mask([0.025, 0.19, 0.33], 0.25, 0.47, 0.26, 0.26, 1.0)
        self.amb_right = add_gaussian_mask([0.23, 0.05, 0.30], 0.77, 0.48, 0.27, 0.27, 1.0)
        self.amb_core = add_gaussian_mask([0.075, 0.08, 0.27], 0.50, 0.55, 0.29, 0.28, 1.0)
        self.amb_floor = add_gaussian_mask([0.20, 0.10, 0.16], 0.50, 0.86, 0.31, 0.11, 1.0)

    def _setup_blob(self):
        HR = self.HR
        self.roi_w = 2 * HR + 1
        self.x0, self.x1 = self.CX - HR, self.CX + HR + 1
        self.y0, self.y1 = self.CY - HR, self.CY + HR + 1
        yy, xx = np.mgrid[0:2 * HR + 1, 0:2 * HR + 1].astype(np.float32)
        self.ldx = xx - HR
        self.ldy = yy - HR
        self.lr = np.sqrt(self.ldx ** 2 + self.ldy ** 2)
        self.lphi = (np.arctan2(self.ldx, -self.ldy) + 2.0 * np.pi) % (2.0 * np.pi)
        self.lindex = np.floor(self.lphi / (2.0 * np.pi) * self.NA).astype(np.int32) % self.NA
        self.phi = np.linspace(0.0, 2.0 * np.pi, self.NA, endpoint=False).astype(np.float32)
        wrapped = (self.phi + np.pi) % (2.0 * np.pi) - np.pi
        uang = np.abs(wrapped) / np.pi
        self.phi_band = np.clip(np.rint(uang * 63.0).astype(np.int32), 0, 63)

        # Chrome environment gradient (0..1 → RGB).
        self.chrome_stops = np.array(
            [0.0, 0.08, 0.18, 0.30, 0.42, 0.49, 0.56, 0.63, 0.71, 0.80, 0.87, 0.93, 1.0],
            np.float32,
        )
        self.chrome_cols = np.array(
            [
                [5, 8, 20],
                [22, 48, 110],
                [43, 142, 230],
                [95, 222, 255],
                [220, 250, 255],
                [255, 255, 255],
                [210, 225, 255],
                [143, 69, 240],
                [255, 80, 190],
                [255, 162, 222],
                [255, 239, 249],
                [129, 211, 255],
                [8, 13, 35],
            ],
            np.float32,
        )

        # Glass-like / liquid-metal highlights on the orb.
        ux = self.ldx / self.R0
        uy = self.ldy / self.R0
        self.hl_main = np.clip(
            np.exp(-1.55 * ((ux + 0.42) ** 2 / 0.27 ** 2 + (uy + 0.48) ** 2 / 0.095 ** 2)) * 255,
            0, 255,
        ).astype(np.uint8)
        self.hl_core = np.clip(
            np.exp(-1.1 * (((ux + 0.52) / 0.068) ** 2 + ((uy + 0.58) / 0.068) ** 2)) * 255,
            0, 255,
        ).astype(np.uint8)
        self.hl_rim = np.zeros_like(self.hl_main)
        cv2.ellipse(self.hl_rim, (HR, HR), (int(self.R0 - 15), int(self.R0 - 15)), 0, 38, 84, 255, 5, cv2.LINE_AA)
        self.hl_rim = cv2.GaussianBlur(self.hl_rim, (0, 0), 4.0)
        # dark crescent on lower-right for optical weight
        self.hl_dark = np.clip(
            np.exp(-1.3 * (((ux - 0.42) / 0.32) ** 2 + ((uy - 0.43) / 0.22) ** 2)) * 255, 0, 255
        ).astype(np.uint8)

    def _profile(self, f, t):
        raw = np.clip((self.v64[self.phi_band, f] - 0.10) / 0.82, 0.0, 1.0)
        smooth = gaussian_filter1d(raw, sigma=5.0, mode="wrap")
        vis = np.clip((smooth - 0.35) / 0.44, 0.0, 1.0) ** 1.28
        e = float(self.energy[f])
        b = float(self.bass_abs[f])
        pulse = self.beat_pulse(t)
        phi = self.phi
        base = self.R0 * (
            1.0
            + 0.034 * np.sin(3.0 * phi - 0.62 * t + 0.4)
            + 0.018 * np.sin(5.0 * phi + 0.75 * t + 1.2)
        )
        spike = (8.0 + 195.0 * vis) * (0.84 + 0.22 * e + 0.20 * pulse)
        spike += 10.0 * b + 14.0 * pulse
        ripples = 1.2 * np.sin(11.0 * phi - 2.4 * t) + 0.8 * np.sin(17.0 * phi + 1.9 * t)
        return np.clip(base + spike + ripples, 118.0, self.HR - 6.0).astype(np.float32)

    def _draw_shocks(self, frame, t):
        active = []
        for beat, strength in zip(self.beats, self.beat_strength):
            dt = t - float(beat)
            if 0.0 <= dt <= 0.95:
                u = dt / 0.95
                active.append((self.R0 + 95.0 + 335.0 * (u ** 0.8), (1.0 - u) ** 2 * float(strength) * 0.55))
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
        self.lib._add_mask(region, m, x0, x1, gain=0.52, white=0.28)
        self.lib._add_glow_mask(region, m, x0, x1, gain=0.37, sigma=6.5, white=0.10)

    def frame(self, f: int) -> np.ndarray:
        f = int(np.clip(f, 0, self.n_frames - 1))
        t = f / FPS
        e = float(self.energy[f])
        b = float(self.bass_abs[f])
        mid = float(self.mid_abs[f])
        pulse = self.beat_pulse(t)
        frame = self.bg.copy()
        frame = cv2.addWeighted(frame, 1.0, self.amb_left, 0.12 + 0.18 * e, 0)
        frame = cv2.addWeighted(frame, 1.0, self.amb_right, 0.10 + 0.16 * mid, 0)
        frame = cv2.addWeighted(frame, 1.0, self.amb_core, 0.08 + 0.13 * b + 0.10 * pulse, 0)
        frame = cv2.addWeighted(frame, 1.0, self.amb_floor, 0.04 + 0.10 * b + 0.12 * pulse, 0)
        self._draw_shocks(frame, t)

        rprof = self._profile(f, t)
        rsil = rprof[self.lindex]
        delta = rsil - self.lr
        inside = np.clip((delta + 0.8) / 1.6, 0.0, 1.0).astype(np.float32)

        # Broad halo behind the chrome.
        halo = cv2.GaussianBlur(inside, (0, 0), 33.0)
        halo8 = np.clip(halo * 360.0, 0, 255).astype(np.uint8)
        roi = frame[self.y0:self.y1, self.x0:self.x1]
        self.lib._add_mask(roi, halo8, self.x0, self.x1,
                           gain=0.23 + 0.16 * e + 0.18 * pulse, white=0.07)

        # Pseudo-spherical chrome environment reflection.
        rs = np.maximum(rsil, 1.0)
        nx = self.ldx / rs
        ny = self.ldy / rs
        q = np.clip(self.lr / rs, 0.0, 1.0)
        nz = np.sqrt(np.clip(1.0 - q * q, 0.0, 1.0))
        phase = (
            3.9 * nx + 4.8 * ny + 1.05 * nz
            + 1.15 * np.sin(2.4 * nx + 0.55 * t)
            + 0.85 * np.sin(3.0 * ny - 0.67 * t)
            + 0.36 * t
        )
        env = 0.5 + 0.5 * np.sin(phase + 0.22 * np.sin(2.05 * phase + 0.35 * t))
        env = np.clip(env, 0.0, 1.0)
        rgb = np.stack([np.interp(env, self.chrome_stops, self.chrome_cols[:, c]) for c in range(3)], axis=-1)
        # Directional studio light: upper-left bright, lower-right in shadow.
        light = 0.62 + 0.50 * np.clip(-0.64 * nx - 0.74 * ny + 0.20, 0.0, 1.1)
        rgb = rgb * light[..., None]
        rgb = np.clip(rgb * (1.03 + 0.15 * e + 0.16 * pulse), 0.0, 255.0)
        # Bright specular softbox reflection and small glint.
        rgb += self.hl_main[..., None].astype(np.float32) * (0.04 + 0.34 * e + 0.16 * pulse)
        rgb += self.hl_core[..., None].astype(np.float32) * (0.10 + 0.18 * e + 0.12 * pulse)
        rgb += self.hl_rim[..., None].astype(np.float32) * (0.18 + 0.10 * pulse)
        rgb *= (1.0 - 0.30 * self.hl_dark[..., None].astype(np.float32) / 255.0)
        rgb = np.clip(rgb, 0.0, 255.0)
        # Composite opaque inside silhouette.
        rgb_bgr = rgb[..., ::-1]
        roi[...] = np.clip(
            roi.astype(np.float32) * (1.0 - inside[..., None])
            + rgb_bgr * inside[..., None],
            0.0, 255.0,
        ).astype(np.uint8)

        # Liquid-metal outline and its glow, derived from the actual silhouette.
        inside_bin = (delta > 0.0).astype(np.uint8)
        dist = cv2.distanceTransform(inside_bin, cv2.DIST_L2, 5)
        rim = np.exp(-(dist / 2.5) ** 2).astype(np.float32) * inside
        rim8 = np.clip(rim * 255.0, 0, 255).astype(np.uint8)
        self.lib._add_mask(roi, rim8, self.x0, self.x1, gain=0.74 + 0.16 * pulse, white=0.44)
        self.lib._add_glow_mask(roi, rim8, self.x0, self.x1, gain=0.52 + 0.14 * pulse,
                                sigma=8.0, white=0.14)
        self.lib._add_glow_mask(roi, rim8, self.x0, self.x1, gain=0.25, sigma=26.0, white=0.10)

        frame = cv2.multiply(frame, self.vignette, scale=1.0 / 255.0)
        frame = self.add_grain(frame, f, 0.016)
        zoom = 1.014 + 0.010 * b + 0.022 * pulse
        ang = 0.26 * math.sin(0.55 * t + 0.4)
        dx = 5.0 * math.sin(1.08 * t) + 12.0 * pulse * math.sin(6.4 * t + 0.7)
        dy = 3.0 * math.sin(1.4 * t + 0.7) + 7.0 * pulse * math.sin(7.0 * t + 1.3)
        mat = cv2.getRotationMatrix2D((W / 2, H / 2), ang, zoom)
        mat[0, 2] += dx
        mat[1, 2] += dy
        frame = cv2.warpAffine(frame, mat, (W, H), flags=cv2.INTER_LINEAR,
                               borderMode=cv2.BORDER_REFLECT)
        return self.finish_fades(frame, t)
