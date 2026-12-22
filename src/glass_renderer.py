#!/usr/bin/env python3
"""GLASS ORB — a song-neutral, audio-reactive centrepiece scene.

The visual is a large glass sphere suspended in a dark optical studio:
procedural plasma/caustic filaments are refracted inside it, while real
highlights, a dark glass edge, chromatic rim light and radial FFT columns
give it a physical, high-impact presence.  There is no on-screen song
title, artist name, 極 emblem, HUD or timecode.
"""

from __future__ import annotations

import math

import cv2
import numpy as np

from solo_renderer import SoloBase, add_gaussian_mask, base_gradient, make_vignette
from tidal_renderer import DURATION, FPS, H, N_FRAMES, W


class GlassSphereScene(SoloBase):
    CX = 960
    CY = 520
    R = 248
    ROI_R = 500
    NBARS = 128
    R_BAR_START = R + 32
    R_BAR_MAX = 124
    R_OUTER = 425
    R_TICK = 437
    R_ARC = 470

    def __init__(self):
        super().__init__()
        self._setup_background()
        self._setup_orbit()
        self._setup_sphere()
        self._setup_dust()
        self._setup_events()

    # ------------------------------------------------------------- background
    def _setup_background(self):
        rgb, u, v = base_gradient(
            [0.0, 0.42, 0.72, 1.0],
            [
                [0.004, 0.006, 0.019],
                [0.009, 0.015, 0.042],
                [0.020, 0.017, 0.060],
                [0.004, 0.004, 0.012],
            ],
            extra_blobs=[
                ([0.020, 0.20, 0.35], 0.25, 0.45, 0.26, 0.26, 0.86),
                ([0.22, 0.045, 0.31], 0.78, 0.47, 0.27, 0.26, 0.84),
                ([0.085, 0.095, 0.30], 0.50, 0.50, 0.29, 0.30, 0.66),
                ([0.20, 0.090, 0.17], 0.50, 0.83, 0.31, 0.12, 0.52),
            ],
        )
        # Two soft diagonal light shafts falling from above (studio softboxes).
        shaft1 = np.exp(-((u - (0.30 + 0.22 * v)) / 0.040) ** 2) * np.exp(-((v - 0.34) / 0.35) ** 2)
        shaft2 = np.exp(-((u - (0.70 - 0.18 * v)) / 0.035) ** 2) * np.exp(-((v - 0.33) / 0.34) ** 2)
        rgb += shaft1[..., None] * np.array([0.014, 0.060, 0.095], np.float32) * 0.55
        rgb += shaft2[..., None] * np.array([0.10, 0.025, 0.10], np.float32) * 0.48
        rgb = np.clip(rgb, 0.0, 1.0)
        self.bg = np.ascontiguousarray((rgb[..., ::-1] * 255.0).astype(np.uint8))

        self.amb_left = add_gaussian_mask([0.02, 0.22, 0.35], 0.24, 0.49, 0.27, 0.27, 1.0)
        self.amb_right = add_gaussian_mask([0.22, 0.05, 0.31], 0.78, 0.48, 0.27, 0.26, 1.0)
        self.amb_core = add_gaussian_mask([0.085, 0.095, 0.31], 0.50, 0.50, 0.27, 0.30, 1.0)
        self.amb_floor = add_gaussian_mask([0.19, 0.105, 0.18], 0.50, 0.84, 0.31, 0.11, 1.0)

    def _setup_dust(self):
        rng = np.random.default_rng(977)
        layers = []
        for layer_i in range(2):
            core = np.zeros((H, W, 3), np.uint8)
            glow = np.zeros_like(core)
            for _ in range(95):
                x = int(rng.uniform(42, W - 42))
                y = int(rng.uniform(34, H - 90))
                if (x - self.CX) ** 2 + (y - self.CY) ** 2 < (self.R + 130) ** 2:
                    continue
                b = float(0.12 + 0.65 * rng.random() ** 2)
                palette_x = self.grad_x[0, x] / 255.0
                col = (0.62 * np.array([1.0, 0.94, 0.86]) + 0.38 * palette_x) * b * 255.0
                col = np.clip(col, 0, 255).astype(int).tolist()
                rad = 1 if rng.random() < 0.85 else 2
                cv2.circle(core, (x, y), rad, col, -1, cv2.LINE_AA)
                if rad == 2:
                    cv2.circle(glow, (x, y), 5, col, -1, cv2.LINE_AA)
            glow = cv2.GaussianBlur(glow, (0, 0), 4.0)
            layers.append(
                np.clip(core.astype(np.int16) + glow.astype(np.int16) // 2, 0, 255).astype(np.uint8)
            )
        self.dust_layers = layers

    # ----------------------------------------------------------- orbit frame
    def _setup_orbit(self):
        rr = self.ROI_R
        w = rr * 2
        self.roi_w = w
        self.x0 = self.CX - rr
        self.y0 = self.CY - rr
        self.x1 = self.x0 + w
        self.y1 = self.y0 + w
        yy, xx = np.mgrid[0:w, 0:w].astype(np.float32)
        dx = xx - rr
        dy = yy - rr
        rad = np.sqrt(dx * dx + dy * dy)
        self.roi_r = rad
        edge_fade = np.clip((rr - 1.0 - rad) / 80.0, 0.0, 1.0) ** 1.5
        wide = np.exp(-0.5 * (rad / 190.0) ** 2) * np.clip((rad - 75.0) / 45.0, 0.0, 1.0)
        tight = np.exp(-0.5 * ((rad - self.R - 22.0) / 44.0) ** 2)
        back = np.exp(-0.5 * ((rad - self.R - 110.0) / 90.0) ** 2)
        self.halo_wide = np.clip(wide * edge_fade * 255, 0, 255).astype(np.uint8)
        self.halo_tight = np.clip(tight * edge_fade * 255, 0, 255).astype(np.uint8)
        self.halo_back = np.clip(back * edge_fade * 255, 0, 255).astype(np.uint8)

        ring = np.zeros((w, w), np.uint8)
        cv2.circle(ring, (rr, rr), self.R + 18, 235, 2, cv2.LINE_AA)
        cv2.circle(ring, (rr, rr), self.R + 24, 100, 1, cv2.LINE_AA)
        cv2.circle(ring, (rr, rr), self.R_OUTER, 205, 1, cv2.LINE_AA)
        self.ring_mask = ring

        ticks = np.zeros((w, w), np.uint8)
        for k in range(120):
            a = 2.0 * np.pi * k / 120.0
            r0 = self.R_TICK
            r1 = self.R_TICK + (18 if k % 5 == 0 else 9)
            p0 = (int(round(rr + math.sin(a) * r0)), int(round(rr - math.cos(a) * r0)))
            p1 = (int(round(rr + math.sin(a) * r1)), int(round(rr - math.cos(a) * r1)))
            cv2.line(ticks, p0, p1, 235 if k % 5 == 0 else 135, 2 if k % 5 == 0 else 1, cv2.LINE_AA)
        self.tick_mask = ticks

        angles = (2.0 * np.pi * np.arange(self.NBARS) / self.NBARS).astype(np.float32)
        self.bar_angles = angles
        wrapped = (angles + np.pi) % (2.0 * np.pi) - np.pi
        u = np.abs(wrapped) / np.pi
        self.bar_bands = np.clip(np.rint(u * 63.0).astype(np.int32), 0, 63)
        self.bar_sin = np.sin(angles).astype(np.float32)
        self.bar_cos = np.cos(angles).astype(np.float32)

    # ---------------------------------------------------------------- sphere
    def _setup_sphere(self):
        R = self.R
        ss = 2 * R + 1
        self.SS = ss
        idx = np.arange(ss, dtype=np.float32) - R
        ldx, ldy = np.meshgrid(idx, idx)
        lr = np.sqrt(ldx * ldx + ldy * ldy)
        lu = ldx / R
        lv = ldy / R
        self.lu, self.lv = lu, lv
        self.lr = lr
        self.disc_matte = np.clip((R - lr + 0.8) / 1.6, 0.0, 1.0).astype(np.float32)
        ring_shade = np.exp(-((lr - (R - 11.0)) / 7.0) ** 2)
        self.edge_shade = np.clip(1.0 - 0.43 * ring_shade, 0.0, 1.0).astype(np.float32)

        rgb = np.zeros((ss, ss, 3), np.float32)
        rgb += np.array([0.012, 0.020, 0.052], np.float32)
        top = np.exp(-(((lu + 0.36) / 0.58) ** 2 + ((lv + 0.42) / 0.48) ** 2))
        low = np.exp(-(((lu - 0.28) / 0.62) ** 2 + ((lv - 0.45) / 0.44) ** 2))
        rgb += top[..., None] * np.array([0.010, 0.090, 0.135], np.float32)
        rgb += low[..., None] * np.array([0.120, 0.024, 0.140], np.float32)
        rr = np.clip(lr / R, 0.0, 1.2)
        rgb *= (1.0 - 0.32 * rr[..., None] ** 2)
        self.disc_base_bgr = np.clip(rgb[..., ::-1] * 255.0, 0, 255).astype(np.uint8)

        # Local cyan → violet → pink gradient for the inner plasma.
        xs = np.linspace(0.0, 1.0, ss, dtype=np.float32)
        stops = np.array([0.0, 0.25, 0.50, 0.75, 1.0], np.float32)
        cols = np.array(
            [
                [12, 222, 255],
                [44, 150, 255],
                [97, 104, 255],
                [198, 76, 255],
                [255, 88, 173],
            ],
            np.float32,
        )
        inner = np.stack([np.interp(xs, stops, cols[:, c]) for c in range(3)], axis=-1)
        self.inner_grad = np.ascontiguousarray(inner[:, ::-1][None, :, :].astype(np.float32))

        # 320² polar field, resized to the full local disc each frame.
        ps = 320
        q = (np.arange(ps, dtype=np.float32) + 0.5) / ps * 2.0 - 1.0
        qy, qx = np.meshgrid(q, q)
        self.q_r = np.sqrt(qx * qx + qy * qy)
        self.q_th = np.arctan2(qy, qx)
        self.q_matte = np.clip((1.0 - self.q_r) / 0.035, 0.0, 1.0).astype(np.float32)
        self.ps = ps

        def blank():
            return np.zeros((ss, ss), np.uint8)

        # Glass rim outlines (two radii for a hint of chromatic thickness).
        rim = blank()
        cv2.circle(rim, (R, R), R - 1, 255, 2, cv2.LINE_AA)
        self.rim_outline = rim
        rim_outer = blank()
        cv2.circle(rim_outer, (R, R), R + 2, 190, 2, cv2.LINE_AA)
        self.rim_outer = rim_outer
        rim_glow = blank()
        cv2.circle(rim_glow, (R, R), R - 1, 255, 4, cv2.LINE_AA)
        self.rim_glow = cv2.GaussianBlur(rim_glow, (0, 0), 7.0)
        rim_soft = blank()
        cv2.circle(rim_soft, (R, R), R - 2, 255, 8, cv2.LINE_AA)
        self.rim_soft = cv2.GaussianBlur(rim_soft, (0, 0), 16.0)

        # Main softbox reflection: a tilted, tapered ellipse at upper-left.
        ang = math.radians(-36.0)
        ca, sa = math.cos(ang), math.sin(ang)
        xu = (lu + 0.34) * ca + (lv + 0.44) * sa
        yu = -(lu + 0.34) * sa + (lv + 0.44) * ca
        main = np.exp(-1.65 * ((xu / 0.270) ** 2 + (yu / 0.092) ** 2))
        stripe = np.exp(-1.0 * ((xu / 0.225) ** 2 + (yu / 0.030) ** 2))
        core = np.exp(-1.0 * ((((lu + 0.47) / 0.060) ** 2 + ((lv + 0.55) / 0.060) ** 2)))
        self.hl_main = np.clip((0.62 * main + 0.26 * stripe + 0.50 * core) * 255, 0, 255).astype(np.uint8)
        # Small cross flare at the glint position.
        flare = blank()
        gx = int(R - 0.47 * R)
        gy = int(R - 0.55 * R)
        cv2.line(flare, (gx - 32, gy), (gx + 32, gy), 135, 1, cv2.LINE_AA)
        cv2.line(flare, (gx, gy - 26), (gx, gy + 26), 135, 1, cv2.LINE_AA)
        self.hl_flare = cv2.GaussianBlur(flare, (0, 0), 2.0)

        # Lower-right narrow arc highlight, like a second reflection source.
        arc = blank()
        cv2.ellipse(arc, (R, R), (R - 10, R - 10), 0, 16, 76, 255, 5, cv2.LINE_AA)
        self.hl_arc = cv2.GaussianBlur(arc, (0, 0), 4.5)
        arc2 = blank()
        cv2.ellipse(arc2, (R, R), (R - 10, R - 10), 0, 26, 61, 195, 2, cv2.LINE_AA)
        self.hl_arc_core = cv2.GaussianBlur(arc2, (0, 0), 1.3)

        # A crisp crescent-shaped window reflection on the upper-left glass.
        crescent = blank()
        cv2.ellipse(crescent, (R, R), (R - 17, R - 17), 0, -171, -123, 255, 6, cv2.LINE_AA)
        self.hl_crescent = cv2.GaussianBlur(crescent, (0, 0), 2.3)
        crescent_core = blank()
        cv2.ellipse(crescent_core, (R, R), (R - 17, R - 17), 0, -158, -133, 255, 2, cv2.LINE_AA)
        self.hl_crescent_core = cv2.GaussianBlur(crescent_core, (0, 0), 0.9)

        # Precompute a soft inner caustic highlight near the bottom-right.
        caust = np.exp(-0.5 * (((lu - 0.25) / 0.17) ** 2 + ((lv - 0.33) / 0.11) ** 2))
        self.inner_caustic = np.clip(caust * 255, 0, 255).astype(np.uint8)

    def _plasma(self, t, f):
        rr = np.clip(self.q_r, 0.0, 1.0)
        th = self.q_th
        b = float(self.bass_abs[f])
        e = float(self.energy[f])
        mid = float(self.mid_abs[f])
        on = float(self.onset_raw[f])
        pulse = self.beat_pulse(t)
        T = t * (0.72 + 0.50 * b + 0.25 * pulse)
        rr_p = np.power(rr + 1e-4, 0.86)
        warp = th + 0.42 * np.sin(2.0 * rr - 0.55 * T) + 0.18 * np.sin(4.0 * rr + 0.4 * T)
        l1 = np.sin(8.6 * rr_p + 2.5 * np.sin(2.0 * warp + 0.38 * T) + 0.9 * T)
        l2 = np.sin(12.2 * rr - 3.0 * warp + 1.45 * np.sin(3.0 * warp - 0.45 * T) - 1.25 * T)
        l3 = np.sin(18.0 * rr + 4.0 * th + 1.15 * np.sin(2.3 * th + 0.85 * T) + 1.6 * T)
        lines = (
            0.55 * np.exp(-(l1 / 0.21) ** 2)
            + 0.47 * np.exp(-(l2 / 0.26) ** 2)
            + 0.18 * np.exp(-(l3 / 0.34) ** 2)
        )
        core = np.exp(-0.5 * (rr / 0.22) ** 2)
        a = lines * (0.84 + 0.22 * e + 0.14 * mid)
        a += core * (0.67 + 0.18 * b + 0.22 * pulse)
        a *= np.clip((1.0 - rr) / 0.025, 0.0, 1.0)
        a *= 1.0 - 0.42 * np.clip((rr - 0.80) / 0.20, 0.0, 1.0) ** 1.4
        a *= 1.02 + 0.12 * on + 0.16 * pulse
        a = np.clip(a, 0.0, 1.6)
        m8 = np.clip(a / 1.5 * 255.0, 0, 255).astype(np.uint8)
        m8 = cv2.resize(m8, (self.SS, self.SS), interpolation=cv2.INTER_CUBIC)
        c8 = np.clip(core * 255.0, 0, 255).astype(np.uint8)
        c8 = cv2.resize(c8, (self.SS, self.SS), interpolation=cv2.INTER_CUBIC)
        return m8, c8

    # ------------------------------------------------------------- events
    def _setup_events(self):
        rng = np.random.default_rng(9441)
        self.motes = []
        n = 42
        self.motes_r = (np.sqrt(rng.random(n)) * (self.R - 18)).astype(np.float32)
        self.motes_a = rng.uniform(0, 2 * np.pi, n).astype(np.float32)
        self.motes_w = rng.uniform(-0.42, 0.42, n).astype(np.float32)
        self.motes_ph = rng.uniform(0, 2 * np.pi, n).astype(np.float32)
        self.motes_size = rng.integers(1, 3, n).astype(np.int32)
        self.motes_rad = rng.uniform(0.35, 0.95, n).astype(np.float32)

        self.burst_events = []
        for beat, strength in zip(self.beats, self.beat_strength):
            n = int(round(8 + 12 * float(strength)))
            angles = rng.uniform(-np.pi, np.pi, n).astype(np.float32)
            radii = rng.uniform(self.R + 24, self.R + 86, n).astype(np.float32)
            speeds = rng.uniform(85, 380, n).astype(np.float32)
            lives = rng.uniform(0.65, 1.65, n).astype(np.float32)
            sizes = rng.uniform(0.8, 2.8, n).astype(np.float32)
            delays = rng.uniform(0.0, 0.05, n).astype(np.float32)
            self.burst_events.append(
                (float(beat), float(strength), angles, radii, speeds, lives, sizes, delays)
            )

    def _draw_shockwaves(self, frame, t):
        active = []
        life = 1.45
        for beat, strength in zip(self.beats, self.beat_strength):
            dt = t - float(beat)
            if 0.0 <= dt <= life:
                u = dt / life
                radius = 438.0 + 262.0 * (u ** 0.80)
                alpha = (1.0 - u) ** 2.0 * float(strength) * 0.64
                if alpha > 0.015:
                    active.append((radius, alpha, dt))
        if not active:
            return
        maxr = int(math.ceil(max(r for r, _, _ in active))) + 8
        x0 = max(0, self.CX - maxr)
        x1 = min(W, self.CX + maxr + 1)
        y0 = max(0, self.CY - maxr)
        y1 = min(H, self.CY + maxr + 1)
        bw, bh = x1 - x0, y1 - y0
        acc = np.zeros((bh, bw), np.float32)
        for radius, alpha, dt in active:
            tmp = np.zeros((bh, bw), np.uint8)
            cv2.circle(tmp, (self.CX - x0, self.CY - y0), int(round(radius)), 255,
                       3 if dt < 0.3 else 2, cv2.LINE_AA)
            acc += tmp.astype(np.float32) * (alpha / 255.0)
        m = np.clip(acc * 255.0, 0, 255).astype(np.uint8)
        region = frame[y0:y1, x0:x1]
        self.lib._add_mask(region, m, x0, x1, gain=0.58, white=0.32)
        self.lib._add_glow_mask(region, m, x0, x1, gain=0.42, sigma=7.0, white=0.10)

    def _draw_orb(self, frame, t, f):
        R = self.R
        rr = self.ROI_R
        ox0, ox1, oy0, oy1 = self.x0, self.x1, self.y0, self.y1
        roi = frame[oy0:oy1, ox0:ox1]
        e = float(self.energy[f])
        b = float(self.bass_abs[f])
        mid = float(self.mid_abs[f])
        on = float(self.onset_raw[f])
        pulse = self.beat_pulse(t)

        # Atmospheric halo behind the glass.
        self.lib._add_mask(roi, self.halo_back, ox0, ox1, gain=0.15 + 0.18 * e + 0.08 * pulse)
        self.lib._add_mask(roi, self.halo_wide, ox0, ox1, gain=0.15 + 0.18 * e + 0.08 * pulse)
        self.lib._add_mask(roi, self.halo_tight, ox0, ox1, gain=0.16 + 0.21 * b + 0.17 * pulse)

        # Local sphere pixels.
        local = frame[self.CY - R : self.CY + R + 1, self.CX - R : self.CX + R + 1]
        matte = self.disc_matte[..., None]
        local[...] = np.clip(
            local.astype(np.float32) * (1.0 - 0.72 * matte)
            + self.disc_base_bgr.astype(np.float32) * (0.72 * matte),
            0.0, 255.0,
        ).astype(np.uint8)
        local[...] = np.clip(local.astype(np.float32) * self.edge_shade[..., None], 0, 255).astype(np.uint8)

        # Moving inner plasma / caustic light.
        pm, cm = self._plasma(t, f)
        plasma = np.clip(
            (pm.astype(np.float32) / 255.0)[..., None] * self.inner_grad * (0.88 + 0.17 * e + 0.12 * pulse),
            0.0, 255.0,
        ).astype(np.uint8)
        local[...] = cv2.add(local, plasma)
        self.lib._add_mask(local, cm, self.CX - R, self.CX + R + 1,
                           gain=0.42 + 0.20 * e + 0.18 * pulse, white=0.62)
        self.lib._add_mask(local, self.inner_caustic, self.CX - R, self.CX + R + 1,
                           gain=0.16 + 0.14 * b + 0.14 * pulse, white=0.30)

        # Tiny luminous motes trapped inside the glass.
        mm = np.zeros((self.SS, self.SS), np.uint8)
        for j in range(len(self.motes_r)):
            a = float(self.motes_a[j]) + float(self.motes_w[j]) * t
            rad = float(self.motes_r[j])
            x = int(round(R + math.cos(a) * rad))
            y = int(round(R + math.sin(a) * rad))
            tw = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(t * 1.7 + float(self.motes_ph[j])))
            val = int(np.clip(255.0 * tw * (0.5 + 0.5 * e), 0, 255))
            cv2.circle(mm, (x, y), int(self.motes_size[j]), val, -1, cv2.LINE_AA)
        if mm.any():
            self.lib._add_mask(local, mm, self.CX - R, self.CX + R + 1, gain=0.72, white=0.45)
            self.lib._add_glow_mask(local, mm, self.CX - R, self.CX + R + 1, gain=0.40, sigma=3.2, white=0.2)

        # Reflections: main softbox shape, flare, lower-right arc.
        sx = int(round(2.0 * math.sin(0.61 * t)))
        sy = int(round(1.5 * math.sin(0.83 * t + 0.8)))
        hl = np.roll(self.hl_main, (sy, sx), axis=(0, 1))
        self.lib._add_mask(local, hl, self.CX - R, self.CX + R + 1,
                           gain=0.85 + 0.10 * e + 0.14 * pulse, white=0.86)
        self.lib._add_mask(local, self.hl_flare, self.CX - R, self.CX + R + 1,
                           gain=0.66 + 0.10 * e, white=0.90)
        self.lib._add_mask(local, self.hl_crescent, self.CX - R, self.CX + R + 1,
                           gain=0.48 + 0.12 * e + 0.12 * pulse, white=0.88)
        self.lib._add_mask(local, self.hl_crescent_core, self.CX - R, self.CX + R + 1,
                           gain=0.58 + 0.10 * pulse, white=0.95)
        self.lib._add_mask(local, self.hl_arc, self.CX - R, self.CX + R + 1,
                           gain=0.58 + 0.16 * mid + 0.10 * pulse, white=0.68)
        self.lib._add_mask(local, self.hl_arc_core, self.CX - R, self.CX + R + 1,
                           gain=0.66, white=0.86)

        # Glass rim, outer chromatic edge and inner soft bloom.
        self.lib._add_mask(local, self.rim_outer, self.CX - R, self.CX + R + 1,
                           gain=0.34 + 0.12 * pulse, white=0.22)
        self.lib._add_mask(local, self.rim_outline, self.CX - R, self.CX + R + 1,
                           gain=0.86 + 0.16 * pulse, white=0.35)
        self.lib._add_mask(local, self.rim_glow, self.CX - R, self.CX + R + 1,
                           gain=0.28 + 0.15 * e + 0.15 * pulse, white=0.15)
        self.lib._add_mask(local, self.rim_soft, self.CX - R, self.CX + R + 1,
                           gain=0.18 + 0.11 * e + 0.10 * pulse, white=0.12)

        # Outer geometric ring and tick marks.
        self.lib._add_mask(roi, self.ring_mask, ox0, ox1, gain=0.48 + 0.15 * e, white=0.20)
        self.lib._add_mask(roi, self.tick_mask, ox0, ox1, gain=0.66 + 0.15 * pulse, white=0.18)

        # Radial spectrum crown.
        bar_mask = np.zeros((self.roi_w, self.roi_w), np.uint8)
        tip_mask = np.zeros_like(bar_mask)
        vis = np.clip((self.v64[self.bar_bands, f] - 0.12) / 0.80, 0.0, 1.0) ** 0.90
        lengths = 6.0 + self.R_BAR_MAX * vis + 9.0 * pulse
        c = rr
        for k in range(self.NBARS):
            dx = float(self.bar_sin[k])
            dy = -float(self.bar_cos[k])
            r1 = self.R_BAR_START
            r2 = r1 + float(lengths[k])
            p1 = (int(round(c + dx * r1)), int(round(c + dy * r1)))
            p2 = (int(round(c + dx * r2)), int(round(c + dy * r2)))
            cv2.line(bar_mask, p1, p2, 255, 5, cv2.LINE_AA)
            cv2.circle(bar_mask, p2, 2, 255, -1, cv2.LINE_AA)
            cv2.circle(tip_mask, p2, 3, 255, -1, cv2.LINE_AA)
        self.lib._add_glow_mask(roi, bar_mask, ox0, ox1, gain=0.62 + 0.20 * e, sigma=11.0, white=0.05)
        self.lib._add_mask(roi, bar_mask, ox0, ox1, gain=0.96, white=0.02)
        self.lib._add_mask(roi, tip_mask, ox0, ox1, gain=0.96, white=0.62)

        # Rotating arcs and an orbiting glint on the outer orbit.
        dyn = np.zeros_like(bar_mask)
        for k in range(3):
            start = (t * 14.0 + k * 120.0) % 360.0
            cv2.ellipse(dyn, (rr, rr), (self.R_ARC, self.R_ARC), 0, start, start + 25, 255, 4, cv2.LINE_AA)
            cv2.ellipse(dyn, (rr, rr), (self.R_ARC + 7, self.R_ARC + 7), 0, start + 43, start + 55,
                        160, 2, cv2.LINE_AA)
        oa = (t * 0.86 - 0.75) % (2.0 * np.pi)
        op = (int(round(rr + math.sin(oa) * self.R_ARC)), int(round(rr - math.cos(oa) * self.R_ARC)))
        cv2.circle(dyn, op, 5, 255, -1, cv2.LINE_AA)
        cv2.circle(dyn, op, 10, 125, 1, cv2.LINE_AA)
        self.lib._add_mask(roi, dyn, ox0, ox1, gain=0.72 + 0.15 * pulse, white=0.30)
        self.lib._add_glow_mask(roi, dyn, ox0, ox1, gain=0.40, sigma=5.5, white=0.15)

    def _draw_particles(self, frame, t):
        mask = np.zeros((H, W), np.uint8)
        any_on = False
        for ev in self.burst_events:
            beat, strength, angles, radii, speeds, lives, sizes, delays = ev
            dt = t - beat
            if dt <= 0.0 or dt > 1.80:
                continue
            for j in range(len(angles)):
                d = dt - float(delays[j])
                life = float(lives[j])
                if d <= 0.0 or d >= life:
                    continue
                prog = d / life
                a = float(angles[j])
                v = float(speeds[j])
                r0 = float(radii[j])
                x0 = self.CX + math.cos(a) * r0
                y0 = self.CY + math.sin(a) * r0
                x = x0 + math.cos(a) * v * d
                y = y0 + math.sin(a) * v * d + 45.0 * d * d
                xp = x0 + math.cos(a) * v * max(0.0, d - 0.035)
                yp = y0 + math.sin(a) * v * max(0.0, d - 0.035) + 45.0 * max(0.0, d - 0.035) ** 2
                alpha = (1.0 - prog) ** 1.5 * strength
                if alpha < 0.04 or not (2 <= x < W - 2 and 2 <= y < H - 2):
                    continue
                size = max(1, int(round(float(sizes[j]) * (1.0 - 0.45 * prog))))
                val = int(np.clip(alpha * 255.0, 0, 255))
                cv2.line(mask, (int(xp), int(yp)), (int(x), int(y)), int(val * 0.62), size, cv2.LINE_AA)
                cv2.circle(mask, (int(x), int(y)), size, val, -1, cv2.LINE_AA)
                any_on = True
        if not any_on:
            return
        self.lib._add_mask(frame, mask, 0, W, gain=0.92, white=0.24)
        self.lib._add_glow_mask(frame, mask, 0, W, gain=0.72, sigma=5.5, white=0.08)

    # -------------------------------------------------------------- final
    def _camera_kick(self, frame, t, f):
        pulse = self.beat_pulse(t)
        bass = float(self.bass_abs[f])
        zoom = 1.015 + 0.008 * bass + 0.022 * pulse
        angle = 0.16 * math.sin(0.53 * t + 0.5)
        dx = 3.5 * math.sin(1.1 * t) + 7.0 * pulse * math.sin(6.1 * t + 0.4)
        dy = 2.5 * math.sin(1.4 * t + 1.1) + 5.0 * pulse * math.sin(7.2 * t + 1.2)
        matrix = cv2.getRotationMatrix2D((W / 2, H / 2), angle, zoom)
        matrix[0, 2] += dx
        matrix[1, 2] += dy
        return cv2.warpAffine(frame, matrix, (W, H), flags=cv2.INTER_LINEAR,
                              borderMode=cv2.BORDER_REFLECT)

    def frame(self, f: int) -> np.ndarray:
        f = int(np.clip(f, 0, self.n_frames - 1))
        t = f / FPS
        e = float(self.energy[f])
        b = float(self.bass_abs[f])
        mid = float(self.mid_abs[f])
        high = float(self.high[f])
        pulse = self.beat_pulse(t)
        frame = self.bg.copy()
        frame = cv2.addWeighted(frame, 1.0, self.amb_left, 0.12 + 0.19 * e, 0)
        frame = cv2.addWeighted(frame, 1.0, self.amb_right, 0.10 + 0.18 * mid, 0)
        frame = cv2.addWeighted(frame, 1.0, self.amb_core, 0.09 + 0.16 * b + 0.15 * pulse, 0)
        frame = cv2.addWeighted(frame, 1.0, self.amb_floor, 0.05 + 0.12 * b + 0.15 * pulse, 0)

        w0 = 0.52 + 0.22 * math.sin(2 * math.pi * 0.08 * t + 0.3) + 0.10 * high
        w1 = 0.50 + 0.22 * math.sin(2 * math.pi * 0.055 * t + 1.9) + 0.10 * e
        frame = cv2.addWeighted(frame, 1.0, self.dust_layers[0], w0, 0)
        frame = cv2.addWeighted(frame, 1.0, self.dust_layers[1], w1, 0)

        self._draw_shockwaves(frame, t)
        self._draw_orb(frame, t, f)
        self._draw_particles(frame, t)
        frame = cv2.multiply(frame, self.vignette, scale=1.0 / 255.0)
        frame = self.add_grain(frame, f, 0.016)
        frame = self._camera_kick(frame, t, f)
        return self.finish_fades(frame, t)
