#!/usr/bin/env python3
"""LED SPECTRUM — a glowing LED-wall equaliser, inspired by the reference clip.

The look borrows the reference video's visual grammar (a long LED spectrum
panel on a dark stage, colour-by-height "thermal" fills, rainbow columns and
an ice-blue phase, plus a glossy mirror reflection), while all pixels are
generated procedurally.  No recording watermark, clock, colour number or
song-specific text is drawn.

It reads its own feature file through SoloBase(features_path=...), so the
original 极乐净土 assets remain untouched when this scene is rendered for a
different song.
"""

from __future__ import annotations

import math
import os

import cv2
import numpy as np
from scipy.signal import find_peaks

from solo_renderer import SoloBase, add_gaussian_mask, base_gradient
from tidal_renderer import FPS, H, W, smoothstep


class LedSpectrumScene(SoloBase):
    NBARS = 256
    X0, X1 = 120, 1800
    BASE_Y = 690
    MAX_H = 380
    ROI_Y0 = BASE_Y - MAX_H - 8
    ROI_H = BASE_Y - ROI_Y0
    BAR_GAP = 1.4

    def __init__(self, features_path: str | None = None, monochrome: bool = False,
                 lively_dots: bool = False, fireflies: bool = False,
                 bars: int = 256, rhythm_fall: bool = False,
                 walkers: bool = False, high_density: bool = False,
                 dense_v2: bool = False, rainstorm: bool = False):
        self.monochrome = monochrome
        self.lively_dots = lively_dots
        self.fireflies = fireflies
        self.rhythm_fall = rhythm_fall
        self.walkers = walkers
        self.high_density = high_density
        self.dense_v2 = dense_v2
        self.rainstorm = rainstorm
        super().__init__(features_path=features_path)
        self.duration = self.n_frames / float(FPS)
        self.NBARS = int(bars)
        self.BAR_GAP = 0.8 if self.NBARS >= 512 else 1.4
        self.peak_half = 1.1 if self.NBARS >= 512 else 2.5
        self.slot = (self.X1 - self.X0) / self.NBARS
        self.bar_x = self.X0 + (np.arange(self.NBARS, dtype=np.float32) + 0.5) * self.slot
        self._setup_features()
        self._setup_background()
        self._setup_colours()
        if self.lively_dots:
            self._setup_lively_sparks()
            if self.fireflies:
                self._setup_field_sparks()
        else:
            self._setup_sparks()
        if self.high_density:
            self._setup_high_density_sparks()
        if self.rhythm_fall:
            self._setup_rhythm_clock()
            self._setup_rhythm_falls()
        if self.walkers:
            self._setup_walkers()
        if self.dense_v2:
            self._setup_dense_v2_sparks()
        if self.rainstorm:
            self._setup_rainstorm()

    # --------------------------------------------------------------- features
    def _setup_features(self):
        n = self.n_frames
        dst = np.linspace(0.0, 63.0, self.NBARS, dtype=np.float32)
        src = np.arange(64, dtype=np.float32)
        self.v160 = np.empty((self.NBARS, n), dtype=np.float32)
        for fi in range(n):
            self.v160[:, fi] = np.interp(dst, src, self.v64[:, fi])
        self.vis160 = np.clip((self.v160 - 0.06) / 0.90, 0.0, 1.0) ** 0.92
        self.peaks = np.empty_like(self.vis160)
        cur = np.zeros(self.NBARS, dtype=np.float32)
        for fi in range(n):
            cur = np.maximum(cur - 0.0085,
                             self.vis160[:, fi] * (0.90 + 0.12 * float(self.energy[fi])))
            self.peaks[:, fi] = cur
        self.yc = (self.BASE_Y - np.arange(self.ROI_Y0, self.BASE_Y,
                                           dtype=np.float32))[:, None]  # [ROI_H,1]
        self.yfrac = np.clip(self.yc / float(self.MAX_H), 0.0, 1.0)
        xs = np.arange(W, dtype=np.float32) + 0.5
        u = (xs - self.X0) / self.slot
        self.kx = np.clip(np.floor(u).astype(np.int32), 0, self.NBARS - 1)
        self.xvalid = (u >= 0.0) & (u < self.NBARS)
        in_bar = (u - np.floor(u)) * self.slot
        self.x_on_cols = self.xvalid & (in_bar < self.slot - self.BAR_GAP)
        self.x_norm = np.clip((xs - self.X0) / (self.X1 - self.X0), 0.0, 1.0)

    # ------------------------------------------------------------- background
    def _setup_background(self):
        rgb, u, v = base_gradient(
            [0.0, 0.40, 0.67, 0.85, 1.0],
            [
                [0.002, 0.003, 0.007],
                [0.004, 0.007, 0.014],
                [0.007, 0.012, 0.026],
                [0.009, 0.015, 0.028],
                [0.003, 0.004, 0.009],
            ],
            extra_blobs=[
                ([0.006, 0.040, 0.065], 0.50, 0.65, 0.37, 0.14, 0.88),
                ([0.026, 0.010, 0.045], 0.18, 0.48, 0.24, 0.27, 0.62),
                ([0.008, 0.028, 0.042], 0.82, 0.48, 0.24, 0.27, 0.62),
            ],
        )
        rgb = np.clip(rgb, 0.0, 1.0)
        self.bg = np.ascontiguousarray((rgb[..., ::-1] * 255.0).astype(np.uint8))
        self.amb_lh = add_gaussian_mask([0.020, 0.110, 0.150], 0.50, 0.655, 0.46, 0.085, 1.0)
        self.amb_lw = add_gaussian_mask([0.110, 0.035, 0.140], 0.18, 0.48, 0.26, 0.24, 1.0)
        self.amb_rw = add_gaussian_mask([0.030, 0.065, 0.130], 0.82, 0.48, 0.26, 0.24, 1.0)

        # A quiet glossy-throat band below the panel, like the illuminated
        # shelf in the reference.
        self.amb_floor = add_gaussian_mask([0.090, 0.045, 0.095], 0.50, 0.86,
                                          0.30, 0.075, 1.0)

    # ---------------------------------------------------------------- palettes
    @staticmethod
    def _rows_from_stops(yfrac, stops, colours_rgb):
        cols = np.asarray(colours_rgb, dtype=np.float32) / 255.0
        out = np.empty((yfrac.shape[0], 3), dtype=np.float32)
        for c in range(3):
            out[:, c] = np.interp(yfrac[:, 0], stops, cols[:, c])
        # RGB -> BGR once; interp needs the RGB stops above.
        return out[:, ::-1].copy() * 255.0

    def _setup_colours(self):
        # Theme 0: thermal / height-coloured "colour 4" look.
        stops0 = [0.0, 0.10, 0.23, 0.40, 0.56, 0.70, 0.84, 0.93, 1.0]
        cols0 = [
            [4, 10, 52], [12, 42, 160], [8, 115, 235], [0, 190, 238],
            [65, 220, 160], [190, 232, 70], [255, 203, 54],
            [255, 140, 42], [255, 228, 175],
        ]
        self.thermal_rows = self._rows_from_stops(self.yfrac, stops0, cols0)

        # Theme 2: ice / magenta-tipped columns, like "colour 2".
        stops2 = [0.0, 0.16, 0.34, 0.50, 0.64, 0.77, 0.88, 0.96, 1.0]
        cols2 = [
            [8, 13, 60], [20, 45, 170], [20, 90, 235], [15, 160, 255],
            [80, 200, 255], [185, 150, 255], [255, 105, 215],
            [255, 185, 235], [255, 246, 252],
        ]
        self.ice_rows = self._rows_from_stops(self.yfrac, stops2, cols2)

        # Monochrome projection palette: dark base → mid grey → white-hot
        # peak.  No hue is needed to read the bar height.
        stops_m = [0.0, 0.12, 0.28, 0.48, 0.66, 0.80, 0.90, 0.96, 1.0]
        grey_m = [16, 30, 58, 96, 142, 192, 228, 248, 255]
        cols_m = [[v, v, v] for v in grey_m]
        self.mono_rows = self._rows_from_stops(self.yfrac, stops_m, cols_m)

        # With 256 narrow LED columns, use subtle row scanlines only: a 4px
        # vertical grid would carve uneven gaps inside the 5px wide bars.
        yy = np.arange(self.ROI_H, dtype=np.int32)[:, None]
        self.led_gain = np.where(yy % 4 == 0, 0.88, 1.0).astype(np.float32)
        # Vertical shading: gently brighter at the top of every column.
        self.vshade = (0.82 + 0.24 * self.yfrac).astype(np.float32)  # [ROI_H,1]

    # ------------------------------------------------------------- rainbow x
    def _rainbow_bgr(self, t: float) -> np.ndarray:
        # Fast, smooth 12-ish-colour rainbow; the slow phase shift keeps it alive.
        hue = (self.x_norm * 0.96 + 0.015 + 0.012 * t) % 1.0
        hsv = np.empty((W, 1, 3), dtype=np.uint8)
        hsv[:, 0, 0] = np.round(hue * 179.0).astype(np.uint8)
        hsv[:, 0, 1] = 238
        hsv[:, 0, 2] = 255
        return cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)[:, 0, :].astype(np.float32)

    def _theme_weights(self, t: float) -> np.ndarray:
        # The same 26 / 25.5 / 25.5 / 23 percent colour arc as the 40s clips,
        # stretched over the whole song.  A 40s clip maps to the original
        # 0–10.4 / –20.6 / –30.8 / –40.0 schedule, so old renders are intact.
        dur = max(1.0, self.n_frames / float(FPS))
        sections = [(0.0, dur * 0.26, 0), (dur * 0.26, dur * 0.515, 1),
                    (dur * 0.515, dur * 0.77, 2), (dur * 0.77, dur, 0)]
        blend = 1.0
        w = np.zeros(3, dtype=np.float32)
        for i, (a, b, theme) in enumerate(sections):
            lo = a - blend * 0.5 if i > 0 else -1.0
            hi = b + blend * 0.5 if i < len(sections) - 1 else 1e9
            ramp_in = np.clip((t - lo) / blend, 0.0, 1.0)
            ramp_out = np.clip((hi - t) / blend, 0.0, 1.0)
            w[theme] += float(smoothstep(ramp_in) * smoothstep(ramp_out))
        total = float(w.sum())
        if total > 0:
            w /= total
        return w

    # ----------------------------------------------------------------- sparks
    def _setup_sparks(self):
        rng = np.random.default_rng(20261223)
        self.spark_events = []
        for beat, strength in zip(self.beats, self.beat_strength):
            f0 = int(np.clip(round(float(beat) * FPS), 0, self.n_frames - 1))
            n = int(round(5 + 12 * float(strength)))
            ks = rng.integers(0, self.NBARS, n)
            x0 = self.bar_x[ks].astype(np.float32) + rng.uniform(-3.0, 3.0, n).astype(np.float32)
            h0 = (8.0 + (self.MAX_H - 8.0) * self.vis160[ks, f0] *
                  (0.90 + 0.12 * float(self.energy[f0])) + 9.0 * float(strength))
            y0 = self.BASE_Y - h0 - rng.uniform(4.0, 14.0, n).astype(np.float32)
            vx = rng.uniform(-38.0, 38.0, n).astype(np.float32)
            vy = rng.uniform(-155.0, -42.0, n).astype(np.float32)
            lives = rng.uniform(0.45, 1.25, n).astype(np.float32)
            delays = rng.uniform(0.0, 0.08, n).astype(np.float32)
            sizes = rng.integers(1, 4, n).astype(np.int32)
            self.spark_events.append(
                (float(beat), float(strength), x0, y0, vx, vy, lives, delays, sizes)
            )

    def _draw_sparks(self, frame, t):
        mask = np.zeros((H, W), np.uint8)
        any_on = False
        for beat, strength, x0s, y0s, vxs, vys, lives, delays, sizes in self.spark_events:
            elapsed = t - beat
            if elapsed <= 0.0 or elapsed > 1.4:
                continue
            for j in range(len(x0s)):
                d = elapsed - float(delays[j])
                life = float(lives[j])
                if d <= 0.0 or d >= life:
                    continue
                prog = d / life
                x = float(x0s[j]) + float(vxs[j]) * d
                y = float(y0s[j]) + float(vys[j]) * d + 58.0 * d * d
                dp = max(0.0, d - 0.035)
                xp = float(x0s[j]) + float(vxs[j]) * dp
                yp = float(y0s[j]) + float(vys[j]) * dp + 58.0 * dp * dp
                alpha = (1.0 - prog) ** 1.5 * strength
                if alpha < 0.04 or not (2 <= x < W - 2 and 2 <= y < H - 2):
                    continue
                val = int(np.clip(alpha * 255.0, 0, 255))
                cv2.line(mask, (int(xp), int(yp)), (int(x), int(y)), int(val * 0.55),
                         int(sizes[j]), cv2.LINE_AA)
                cv2.circle(mask, (int(x), int(y)), int(sizes[j]), val, -1, cv2.LINE_AA)
                any_on = True
        if any_on:
            self.lib._add_mask(frame, mask, 0, W, gain=0.86, white=0.38)
            self.lib._add_glow_mask(frame, mask, 0, W, gain=0.56, sigma=4.5, white=0.12)

    def _setup_lively_sparks(self):
        """Richer wandering fireflies for the lively monochrome variant.

        Each particle has a small sine sway (gives a firefly-like wander), a
        brightness twinkle and a gravity arc.  Extra "ambient" particles are
        emitted between beats so the upper part never feels frozen.
        """
        rng = np.random.default_rng(20261224)
        self.spark_events = []
        # Extra shape per particle: sway_amp / sway_freq / phase / tw_freq /
        # tw_phase / gravity.  strengths is per-particle so ambient and beat
        # emitters can share one draw loop.

        def append(t0, strength_vec, ks, f0, source_scale):
            n = len(ks)
            x0 = (self.bar_x[ks].astype(np.float32) +
                  rng.uniform(-3.0, 3.0, n).astype(np.float32))
            h0 = (8.0 + (self.MAX_H - 8.0) * self.vis160[ks, f0] *
                  (0.90 + 0.12 * float(self.energy[f0])) + 9.0 * source_scale)
            y0 = (self.BASE_Y - h0 - rng.uniform(4.0, 18.0, n)).astype(np.float32)
            vx = rng.uniform(-44.0, 44.0, n).astype(np.float32)
            vy = rng.uniform(-175.0, -46.0, n).astype(np.float32)
            lives = rng.uniform(0.52, 1.38, n).astype(np.float32)
            delays = rng.uniform(0.0, 0.08, n).astype(np.float32)
            sizes = rng.integers(1, 4, n).astype(np.int32)
            sway_amp = rng.uniform(3.0, 15.0, n).astype(np.float32)
            sway_freq = rng.uniform(1.4, 4.2, n).astype(np.float32)
            phase = rng.uniform(0.0, 2.0 * math.pi, n).astype(np.float32)
            tw_freq = rng.uniform(5.0, 13.0, n).astype(np.float32)
            tw_phase = rng.uniform(0.0, 2.0 * math.pi, n).astype(np.float32)
            gravity = rng.uniform(28.0, 82.0, n).astype(np.float32)
            self.spark_events.append(
                (float(t0), strength_vec.astype(np.float32), x0, y0, vx, vy,
                 lives, delays, sizes, sway_amp, sway_freq, phase, tw_freq,
                 tw_phase, gravity)
            )

        for beat, strength in zip(self.beats, self.beat_strength):
            f0 = int(np.clip(round(float(beat) * FPS), 0, self.n_frames - 1))
            n = int(round(8 + 17 * float(strength)))
            ks = rng.integers(0, self.NBARS, n)
            append(float(beat), np.full(n, float(strength)), ks, f0, float(strength))

        # Quiet between-beat shimmer: 1–2 small emitters every 4 frames,
        # biased to bars that are currently tall.
        for fi in range(2, self.n_frames, 4):
            n = 1 + (1 if float(self.energy[fi]) > 0.62 else 0)
            weights = self.vis160[:, fi].astype(np.float64) ** 1.4 + 0.025
            weights /= weights.sum()
            ks = rng.choice(self.NBARS, size=n, replace=True, p=weights)
            amps = rng.uniform(0.26, 0.60, n)
            append(fi / FPS, amps, ks, fi, 0.35)

    def _setup_field_sparks(self):
        """Random popping sparks in the dark space above the LED wall.

        Two extra sub-populations are appended to the same stateless particle
        list as the lively sparks: short twinkle puffs at every frame, and
        larger beat-scattered jumping points across the upper screen.  They
        use the same tuple layout, so _draw_lively_sparks handles them with
        no extra per-frame guesswork.
        """
        rng = np.random.default_rng(20261225)
        Wf = float(W)

        def append(t0, strengths, x0, y0, vx, vy, lives, delays, sizes,
                   sway_amp, sway_freq, phase, tw_freq, tw_phase, gravity):
            self.spark_events.append(
                (float(t0), strengths.astype(np.float32), x0.astype(np.float32),
                 y0.astype(np.float32), vx.astype(np.float32), vy.astype(np.float32),
                 lives.astype(np.float32), delays.astype(np.float32), sizes.astype(np.int32),
                 sway_amp.astype(np.float32), sway_freq.astype(np.float32),
                 phase.astype(np.float32), tw_freq.astype(np.float32),
                 tw_phase.astype(np.float32), gravity.astype(np.float32))
            )

        # Short quick twinkle puffs: one per frame, occasionally two around
        # louder passages.  They hop and blink, then disappear quickly.
        for fi in range(self.n_frames):
            n = 1 + (1 if rng.random() < (0.30 + 0.30 * float(self.energy[fi])) else 0)
            ks = rng.integers(0, self.NBARS, n)
            x0 = np.clip(self.bar_x[ks] + rng.uniform(-22.0, 22.0, n), 24.0, Wf - 24.0)
            e = float(self.energy[fi])
            htop = (8.0 + (self.MAX_H - 8.0) * self.vis160[ks, fi] *
                    (0.90 + 0.12 * e))
            y0 = np.clip(self.BASE_Y - htop - rng.uniform(14.0, 250.0, n), 18.0, 640.0)
            # half of them live freely in the upper dark void
            free = rng.random(n) < 0.50
            x0 = np.where(free, rng.uniform(24.0, Wf - 24.0, n), x0)
            y0 = np.where(free, rng.uniform(22.0, 310.0, n), y0)
            vx = rng.uniform(-34.0, 34.0, n)
            vy = rng.uniform(-115.0, -12.0, n)
            lives = rng.uniform(0.13, 0.54, n)
            delays = rng.uniform(0.0, 0.04, n)
            sizes = rng.integers(1, 3, n)
            sway_amp = rng.uniform(1.5, 7.5, n)
            sway_freq = rng.uniform(3.0, 8.5, n)
            phase = rng.uniform(0.0, 2.0 * math.pi, n)
            tw_freq = rng.uniform(9.0, 26.0, n)
            tw_phase = rng.uniform(0.0, 2.0 * math.pi, n)
            gravity = rng.uniform(55.0, 155.0, n)
            strengths = rng.uniform(0.34, 0.80, n)
            append(fi / FPS, strengths, x0, y0, vx, vy, lives, delays, sizes,
                   sway_amp, sway_freq, phase, tw_freq, tw_phase, gravity)

        # Beat-scattered points across the upper video area — these are the
        # most visible "jumping random" dots.
        for beat, strength in zip(self.beats, self.beat_strength):
            n = int(round(8 + 16 * float(strength)))
            x0 = rng.uniform(28.0, Wf - 28.0, n)
            y0 = rng.uniform(24.0, 450.0, n)
            vx = rng.uniform(-65.0, 65.0, n)
            vy = rng.uniform(-165.0, -32.0, n)
            lives = rng.uniform(0.34, 1.02, n)
            delays = rng.uniform(0.0, 0.09, n)
            sizes = rng.integers(1, 4, n)
            sway_amp = rng.uniform(4.0, 18.0, n)
            sway_freq = rng.uniform(1.5, 5.0, n)
            phase = rng.uniform(0.0, 2.0 * math.pi, n)
            tw_freq = rng.uniform(5.0, 14.0, n)
            tw_phase = rng.uniform(0.0, 2.0 * math.pi, n)
            gravity = rng.uniform(28.0, 92.0, n)
            strengths = rng.uniform(0.36, 0.85, n) * (0.72 + 0.28 * float(strength))
            append(float(beat), strengths, x0, y0, vx, vy, lives, delays, sizes,
                   sway_amp, sway_freq, phase, tw_freq, tw_phase, gravity)

    def _setup_rhythm_clock(self):
        """A cumulative 'fall clock' whose rate rises with beats and energy.

        All existing lively dots use this clock for their gravity term: they
        fall at the same base pace between beats, then visibly speed up when
        the beat pulse arrives.  Per-particle gravity and the new falling
        sparks keep the individual fall speeds different.
        """
        n = self.n_frames
        pulse_arr = np.array([self.beat_pulse(i / FPS) for i in range(n)],
                             dtype=np.float32)
        rate = (0.68 + 0.22 * self.energy + 0.18 * self.bass_abs +
                0.72 * pulse_arr).astype(np.float32)
        self.fall_rate = rate
        clock = np.empty(n, dtype=np.float32)
        clock[0] = 0.0
        if n > 1:
            clock[1:] = np.cumsum(rate[:-1], dtype=np.float64).astype(np.float32) / FPS
        self.fall_clock = clock
        tgrid = np.arange(n, dtype=np.float32) / FPS
        self.spark_clock0 = np.interp(
            np.array([ev[0] for ev in self.spark_events], dtype=np.float32),
            tgrid, clock
        ).astype(np.float32)

    def _setup_rhythm_falls(self):
        """New falling points: random speed per dot, beat-driven clock.

        Each particle's fall speed is drawn from a log-normal distribution
        (wide spread), then scaled by the strength of the beat that released
        it.  The integrated rhythm clock adds a shared acceleration on every
        beat, so the field of falling dots is both random and musical.
        """
        rng = np.random.default_rng(20261226)
        self.fall_events = []
        self.fall_beat_gain = []
        for beat, strength in zip(self.beats, self.beat_strength):
            n = int(round(10 + 18 * float(strength)))
            x0 = rng.uniform(18.0, W - 18.0, n).astype(np.float32)
            y0 = rng.uniform(18.0, 330.0, n).astype(np.float32)
            vx = rng.uniform(-22.0, 22.0, n).astype(np.float32)
            if self.walkers:
                # Wider heavy-tailed speed spread + a per-particle beat
                # sensitivity: some drift slowly, some dart past; a strong
                # beat accelerates some much more than others.
                base_speed = rng.lognormal(mean=math.log(74.0), sigma=0.84, size=n)
                speed_jitter = rng.uniform(0.72, 1.30, n)
                fall_speed = np.clip(
                    base_speed * (0.55 + 0.75 * float(strength)) * speed_jitter,
                    9.0, 540.0
                ).astype(np.float32)
                beat_gain = rng.uniform(0.22, 1.90, n).astype(np.float32)
            else:
                base_speed = rng.lognormal(mean=math.log(80.0), sigma=0.52, size=n)
                fall_speed = np.clip(
                    base_speed * (0.55 + 0.65 * float(strength)), 18.0, 310.0
                ).astype(np.float32)
                beat_gain = np.ones(n, dtype=np.float32)
            lives = rng.uniform(0.65, 1.70, n).astype(np.float32)
            delays = rng.uniform(0.0, 0.16, n).astype(np.float32)
            sizes = rng.integers(1, 4, n).astype(np.int32)
            sway_amp = rng.uniform(2.0, 16.0, n).astype(np.float32)
            sway_freq = rng.uniform(1.0, 4.0, n).astype(np.float32)
            phase = rng.uniform(0.0, 2.0 * math.pi, n).astype(np.float32)
            tw_freq = rng.uniform(4.5, 11.0, n).astype(np.float32)
            tw_phase = rng.uniform(0.0, 2.0 * math.pi, n).astype(np.float32)
            self.fall_events.append(
                (float(beat), float(strength), x0, y0, vx, fall_speed, lives,
                 delays, sizes, sway_amp, sway_freq, phase, tw_freq, tw_phase)
            )
            self.fall_beat_gain.append(beat_gain)
        tgrid = np.arange(self.n_frames, dtype=np.float32) / FPS
        self.fall_clock0 = np.interp(
            np.array([ev[0] for ev in self.fall_events], dtype=np.float32),
            tgrid, self.fall_clock
        ).astype(np.float32)

    def _setup_walkers(self):
        """Precompute persistent random-walk fireflies for the new 256 scenes.

        Each walker turns by a random amount every frame and changes speed
        with the beat pulse.  Beats also add a bigger random turn and a
        forward lunge, so the wandering is clearly tied to rhythm without
        making every walker follow the same path.
        """
        rng = np.random.default_rng(20261227)
        n = self.n_frames
        nw = 24
        x = rng.uniform(60.0, W - 60.0, nw).astype(np.float32)
        y = rng.uniform(60.0, 470.0, nw).astype(np.float32)
        ang = rng.uniform(0.0, 2.0 * math.pi, nw).astype(np.float32)
        speed = rng.uniform(16.0, 85.0, nw).astype(np.float32)
        turn = rng.uniform(0.10, 0.30, nw).astype(np.float32)
        tw_freq = rng.uniform(1.0, 3.0, nw).astype(np.float32)
        tw_phase = rng.uniform(0.0, 2.0 * math.pi, nw).astype(np.float32)
        size = rng.integers(2, 4, nw).astype(np.int32)
        xs = np.empty((n, nw), dtype=np.float32)
        ys = np.empty((n, nw), dtype=np.float32)
        x_lo, x_hi = 40.0, W - 40.0
        y_lo, y_hi = 42.0, 520.0

        for f in range(n):
            xs[f] = x
            ys[f] = y
            pulse = float(self.beat_pulse(f / FPS))
            e = float(self.energy[f])
            b = float(self.bass_abs[f])
            ang += rng.normal(0.0, turn) + pulse * rng.normal(0.0, 0.26, nw)
            step = (speed * (0.68 + 0.25 * e + 1.05 * pulse + 0.08 * b) /
                    FPS).astype(np.float32)
            x += np.cos(ang) * step
            y += np.sin(ang) * step * 0.72

            # Reflecting edges keep the walkers on the dark upper stage.
            low = x < x_lo
            if low.any():
                x[low] = 2.0 * x_lo - x[low]
                ang[low] = math.pi - ang[low]
            high = x > x_hi
            if high.any():
                x[high] = 2.0 * x_hi - x[high]
                ang[high] = math.pi - ang[high]
            low = y < y_lo
            if low.any():
                y[low] = 2.0 * y_lo - y[low]
                ang[low] = -ang[low]
            high = y > y_hi
            if high.any():
                y[high] = 2.0 * y_hi - y[high]
                ang[high] = -ang[high]

        self.walker_x = xs
        self.walker_y = ys
        self.walker_tw_freq = tw_freq
        self.walker_tw_phase = tw_phase
        self.walker_size = size

    def _setup_high_density_sparks(self):
        """Treble-driven sparkle dust: more points where high frequencies live.

        Extra sparks are sampled independently from the bars (so the point
        count is not tied 1:1 to the 256 columns), weighted towards the
        right/high-frequency side.  The number grows sharply with the
        normalised high-band envelope and gets another lift on beat pulses.
        """
        rng = np.random.default_rng(20261229)
        boost = np.clip((self.high.astype(np.float32) - 0.30) / 0.65,
                        0.0, 1.0)
        counts = np.zeros(self.n_frames, dtype=np.int32)
        right_start = int(self.NBARS * 0.55)
        for fi in range(self.n_frames):
            pulse = float(self.beat_pulse(fi / FPS))
            mean = 0.20 + 9.0 * float(boost[fi]) ** 1.9 * (0.65 + 0.65 * pulse)
            n = int(rng.poisson(mean))
            counts[fi] = n
            if n == 0:
                continue
            right = rng.random(n) < 0.62
            ks = rng.integers(right_start, self.NBARS, n)
            hs = self._bar_heights(fi, pulse)[ks]
            x_side = (self.bar_x[ks] +
                      rng.uniform(-self.slot, self.slot, n)).astype(np.float32)
            y_side = (self.BASE_Y - hs -
                      rng.uniform(4.0, 105.0, n)).astype(np.float32)
            x_sky = rng.uniform(24.0, W - 24.0, n).astype(np.float32)
            y_sky = rng.uniform(24.0, 360.0, n).astype(np.float32)
            x0 = np.where(right, x_side, x_sky).astype(np.float32)
            y0 = np.where(right, y_side, y_sky).astype(np.float32)
            vx = rng.uniform(-32.0, 32.0, n).astype(np.float32)
            vy = rng.uniform(-95.0, -8.0, n).astype(np.float32)
            lives = rng.uniform(0.28, 0.95, n).astype(np.float32)
            delays = rng.uniform(0.0, 0.06, n).astype(np.float32)
            sizes = rng.integers(1, 4, n).astype(np.int32)
            sway_amp = rng.uniform(2.0, 14.0, n).astype(np.float32)
            sway_freq = rng.uniform(1.8, 4.8, n).astype(np.float32)
            phase = rng.uniform(0.0, 2.0 * math.pi, n).astype(np.float32)
            tw_freq = rng.uniform(5.0, 14.0, n).astype(np.float32)
            tw_phase = rng.uniform(0.0, 2.0 * math.pi, n).astype(np.float32)
            gravity = rng.uniform(30.0, 92.0, n).astype(np.float32)
            strengths = (rng.uniform(0.34, 0.82, n) *
                         (0.62 + 0.38 * float(boost[fi]))).astype(np.float32)
            self.spark_events.append(
                (fi / FPS, strengths, x0, y0, vx, vy, lives, delays, sizes,
                 sway_amp, sway_freq, phase, tw_freq, tw_phase, gravity)
            )
        self.high_spark_counts = counts

    def _setup_dense_v2_sparks(self):
        """Heavy treble sparkle version: 20–100 new sparks per frame.

        Counts are a loudness/high-frequency driven random process: a linear
        ramp from 20 to 100 scaled by the normalised high-band envelope, plus
        calibrated Gaussian jitter.  The draw is bucketed by spawn frame so
        the much larger number of particles stays cheap to render.
        """
        h = self.high.astype(np.float64)
        noise_seed = int(os.environ.get("MUSICVIZ_DENSE_V2_SEED", "17"))
        noise_sigma = float(os.environ.get("MUSICVIZ_DENSE_V2_SIGMA", "10.5"))
        noise = np.random.default_rng(noise_seed).normal(
            0.0, noise_sigma, self.n_frames)
        counts = np.clip(np.rint(20.0 + 80.0 * h + noise), 20, 100).astype(np.int32)
        self.dense_v2_counts = counts
        self.dense_v2_high_corr = float(np.corrcoef(counts, h)[0, 1])
        self.dense_v2_buckets = [None] * self.n_frames
        self.dense_v2_maxlife = 0.0
        rng = np.random.default_rng(20261230)
        right_start = int(self.NBARS * 0.55)
        for fi in range(self.n_frames):
            n = int(counts[fi])
            pulse = float(self.beat_pulse(fi / FPS))
            boost = float(np.clip((self.high[fi] - 0.30) / 0.65, 0.0, 1.0))
            right = rng.random(n) < 0.62
            ks = rng.integers(right_start, self.NBARS, n)
            hs = self._bar_heights(fi, pulse)[ks]
            x_side = (self.bar_x[ks] +
                      rng.uniform(-self.slot, self.slot, n)).astype(np.float32)
            y_side = (self.BASE_Y - hs -
                      rng.uniform(4.0, 105.0, n)).astype(np.float32)
            x_sky = rng.uniform(24.0, W - 24.0, n).astype(np.float32)
            y_sky = rng.uniform(24.0, 360.0, n).astype(np.float32)
            x0 = np.where(right, x_side, x_sky).astype(np.float32)
            y0 = np.where(right, y_side, y_sky).astype(np.float32)
            vx = rng.uniform(-32.0, 32.0, n).astype(np.float32)
            vy = rng.uniform(-95.0, -8.0, n).astype(np.float32)
            lives = rng.uniform(0.14, 0.48, n).astype(np.float32)
            delays = rng.uniform(0.0, 0.04, n).astype(np.float32)
            sizes = rng.integers(1, 4, n).astype(np.int32)
            sway_amp = rng.uniform(2.0, 14.0, n).astype(np.float32)
            sway_freq = rng.uniform(1.8, 4.8, n).astype(np.float32)
            phase = rng.uniform(0.0, 2.0 * math.pi, n).astype(np.float32)
            tw_freq = rng.uniform(5.0, 14.0, n).astype(np.float32)
            tw_phase = rng.uniform(0.0, 2.0 * math.pi, n).astype(np.float32)
            gravity = rng.uniform(30.0, 92.0, n).astype(np.float32)
            strengths = (rng.uniform(0.22, 0.62, n) *
                         (0.65 + 0.35 * boost)).astype(np.float32)
            self.dense_v2_buckets[fi] = (
                strengths, x0, y0, vx, vy, lives, delays, sizes, sway_amp,
                sway_freq, phase, tw_freq, tw_phase, gravity
            )
            self.dense_v2_maxlife = max(self.dense_v2_maxlife, float(lives.max()))

    def _draw_walkers(self, frame, t):
        fi = int(round(t * FPS))
        fi = max(0, min(self.n_frames - 1, fi))
        mask = np.zeros((H, W), np.uint8)
        any_on = False
        pulse = float(self.beat_pulse(t))
        e = float(self.energy[fi])
        for i in range(self.walker_x.shape[1]):
            x = float(self.walker_x[fi, i])
            y = float(self.walker_y[fi, i])
            if not (2.0 <= x < W - 2.0 and 2.0 <= y < H - 2.0):
                continue
            tw = 0.5 + 0.5 * math.sin(
                2.0 * math.pi * float(self.walker_tw_freq[i]) * t +
                float(self.walker_tw_phase[i]))
            val = int(np.clip(
                255.0 * (0.38 + 0.34 * tw) * (0.85 + 0.65 * pulse) *
                (0.90 + 0.10 * e), 0, 255))
            if val < 12:
                continue
            size = int(self.walker_size[i])
            if fi > 0:
                xp = float(self.walker_x[fi - 1, i])
                yp = float(self.walker_y[fi - 1, i])
                if abs(xp - x) + abs(yp - y) < 40.0:
                    cv2.line(mask, (int(xp), int(yp)), (int(x), int(y)),
                             int(val * 0.42), 1, cv2.LINE_AA)
            cv2.circle(mask, (int(round(x)), int(round(y))), size, val,
                       -1, cv2.LINE_AA)
            if tw > 0.86:
                gv = int(val * 0.36)
                cv2.line(mask, (int(x) - size - 1, int(y)),
                         (int(x) + size + 1, int(y)), gv, 1, cv2.LINE_AA)
                cv2.line(mask, (int(x), int(y) - size - 1),
                         (int(x), int(y) + size + 1), gv, 1, cv2.LINE_AA)
            any_on = True
        if any_on:
            self.lib._add_mask(frame, mask, 0, W, gain=0.80, white=0.54)
            self.lib._add_glow_mask(frame, mask, 0, W, gain=0.42, sigma=4.8,
                                    white=0.18)

    def _draw_dense_v2_sparks(self, frame, t):
        fi = int(round(t * FPS))
        fi = max(0, min(self.n_frames - 1, fi))
        lookback = int(math.ceil(self.dense_v2_maxlife * FPS)) + 2
        mask = np.zeros((H, W), np.uint8)
        any_on = False
        for f0 in range(max(0, fi - lookback), fi + 1):
            bucket = self.dense_v2_buckets[f0]
            if bucket is None:
                continue
            age = (fi - f0) / FPS
            (strengths, x0s, y0s, vxs, vys, lives, delays, sizes,
             sway_amp, sway_freq, phase, tw_freq, tw_phase, gravity) = bucket
            for j in range(len(strengths)):
                d = age - float(delays[j])
                life = float(lives[j])
                if d <= 0.0 or d >= life:
                    continue
                prog = d / life
                fade_sway = min(1.0, d * 2.5) * (1.0 - 0.35 * prog)
                sway = float(sway_amp[j]) * math.sin(
                    float(sway_freq[j]) * d + float(phase[j])) * fade_sway
                x = float(x0s[j]) + float(vxs[j]) * d + sway
                y = float(y0s[j]) + float(vys[j]) * d + float(gravity[j]) * d * d
                dp = max(0.0, d - 0.045)
                fade_dp = min(1.0, dp * 2.5) * (1.0 - 0.35 * (dp / life))
                sway_p = float(sway_amp[j]) * math.sin(
                    float(sway_freq[j]) * dp + float(phase[j])) * fade_dp
                xp = float(x0s[j]) + float(vxs[j]) * dp + sway_p
                yp = float(y0s[j]) + float(vys[j]) * dp + float(gravity[j]) * dp * dp
                tw = 0.58 + 0.42 * math.sin(
                    float(tw_freq[j]) * d + float(tw_phase[j]))
                alpha = (1.0 - prog) ** 1.35 * float(strengths[j]) * tw
                if alpha < 0.035 or not (2 <= x < W - 2 and 2 <= y < H - 2):
                    continue
                val = int(np.clip(alpha * 255.0, 0, 255))
                size = int(max(1, round(float(sizes[j]) *
                                        (0.62 + 0.38 * (1.0 - prog)))))
                cv2.line(mask, (int(xp), int(yp)), (int(x), int(y)),
                         int(val * 0.45), max(1, size - 1), cv2.LINE_AA)
                cv2.circle(mask, (int(round(x)), int(round(y))), size,
                           val, -1, cv2.LINE_AA)
                if tw > 0.86 and float(sizes[j]) >= 3:
                    gv = int(val * 0.35)
                    cv2.line(mask, (int(x) - 2, int(y)),
                             (int(x) + 2, int(y)), gv, 1, cv2.LINE_AA)
                    cv2.line(mask, (int(x), int(y) - 2),
                             (int(x), int(y) + 2), gv, 1, cv2.LINE_AA)
                any_on = True
        if any_on:
            self.lib._add_mask(frame, mask, 0, W, gain=0.64, white=0.50)
            self.lib._add_glow_mask(frame, mask, 0, W, gain=0.36, sigma=4.2,
                                    white=0.12)

    # ------------------------------------------------------------ rain storm
    def _setup_rainstorm(self):
        """Stateless three-layer rain system for the full-song storm scene.

        The rain drops are lines that fall to the LED floor at BASE_Y.  Their
        analytically computed landing times produce two extra populations:
        small upward splash particles and concentric ground ripples.  Bass
        drives density, mid drives the wind/slant/streak length, high drives
        the small splash sparks, onset peaks add local bursts of big drops,
        beats add large ground rings, and occasional bass peaks make thunder.
        """
        rng = np.random.default_rng(2026122601)
        n = self.n_frames
        ground = float(self.BASE_Y)
        self.rain_ground_y = ground
        bass = self.bass_abs.astype(np.float64)
        mid = self.mid_abs.astype(np.float64)
        high = self.high.astype(np.float64)
        onset = self.onset_raw.astype(np.float64)

        def slant_at(fi: int) -> float:
            return (float(mid[fi]) - 0.5) * 0.75 + 0.15 * math.sin(
                2.0 * math.pi * (fi / float(FPS)) / 11.0 + 0.6)

        drop_acc: list[list[tuple]] = [[] for _ in range(n)]
        expected = 0.8 + 9.0 * bass + 10.0 * onset
        for fi in range(n):
            count = min(34, int(rng.poisson(float(expected[fi]))))
            if count <= 0:
                continue
            sl = slant_at(fi)
            hf = float(high[fi])
            m = float(mid[fi])
            for _ in range(count):
                y0 = float(rng.uniform(-110.0, 20.0))
                vy = float(rng.uniform(520.0, 1080.0) * (0.88 + 0.18 * m))
                x0 = float(rng.uniform(24.0, W - 24.0))
                ln = float(18.0 + 46.0 * m + rng.uniform(0.0, 24.0))
                strength = float(rng.uniform(0.32, 0.78) * (0.78 + 0.32 * hf))
                drop_acc[fi].append((x0, y0, vy * sl, vy, ln, strength, 1))

        # Onset peaks become local heavy-rain bursts.  Only the strongest
        # peaks are used, otherwise the whole song would be a continuous
        # onset storm and the accent would lose meaning.
        peaks, props = find_peaks(onset, height=0.55, distance=18)
        selected = (np.argsort(props["peak_heights"])[-28:]
                    if len(peaks) else np.arange(0))
        burst_count = 0
        for pi in selected:
            fi0 = int(peaks[int(pi)])
            st = float(onset[fi0])
            center = float(rng.uniform(320.0, W - 320.0))
            half = float(rng.uniform(170.0, 290.0))
            nb = int(round(5.0 + 11.0 * st))
            for _ in range(nb):
                fi = int(min(n - 1, fi0 + int(rng.integers(0, 7))))
                x0 = float(np.clip(rng.normal(center, half * 0.55), 24.0, W - 24.0))
                y0 = float(rng.uniform(-150.0, 10.0))
                vy = float(rng.uniform(690.0, 1220.0))
                ln = float(rng.uniform(72.0, 152.0))
                strength = float(rng.uniform(0.82, 1.0))
                drop_acc[fi].append(
                    (x0, y0, vy * slant_at(fi), vy, ln, strength, int(rng.integers(2, 4))))
                burst_count += 1

        # Resolve every drop's collision with the floor once, at setup time.
        hit_acc: list[list[tuple]] = [[] for _ in range(n)]
        active_delta = np.zeros(n + 1, dtype=np.int32)
        total_drops = 0
        for fi, lst in enumerate(drop_acc):
            for x0, y0, vx, vy, ln, strength, width in lst:
                life = (ground - y0) / vy
                if life <= 0:
                    continue
                total_drops += 1
                active_delta[fi] += 1
                active_delta[min(n, fi + int(math.ceil(life * FPS)))] -= 1
                xland = x0 + vx * life
                if not (4.0 <= xland < W - 4.0):
                    continue
                tland = fi / float(FPS) + life
                bi = int(math.ceil(tland * FPS))
                if bi >= n:
                    continue
                hit_acc[bi].append((float(tland), float(xland), float(strength),
                                    int(width), float(high[bi])))

        splash_acc: list[list[tuple]] = [[] for _ in range(n)]
        ripple_acc: list[list[tuple]] = [[] for _ in range(n)]
        for bi, hits in enumerate(hit_acc):
            for tland, xland, strength, width, hi in hits:
                big = 1.0 if width >= 2 else 0.0
                ns = max(2, min(16, int(round(
                    2.0 + 6.0 * hi + 7.0 * big + 2.0 * strength))))
                for _ in range(ns):
                    ang = float(rng.uniform(0.06 * math.pi, 0.94 * math.pi))
                    spd = float(rng.uniform(55.0, 135.0) *
                                (0.78 + 0.42 * hi + 0.35 * big))
                    vx = math.cos(ang) * spd
                    vy = -math.sin(ang) * spd
                    life = float(rng.uniform(0.16, 0.34) * (1.0 + 0.35 * big))
                    size = int(rng.integers(1, 3)) + (1 if big > 0 else 0)
                    delay = float(rng.uniform(0.0, 0.018))
                    sstr = float(min(1.0, 0.36 + 0.32 * hi + 0.32 * strength))
                    twf = float(rng.uniform(8.0, 22.0))
                    twp = float(rng.uniform(0.0, 2.0 * math.pi))
                    splash_acc[bi].append(
                        (tland, xland, vx, vy, life, float(size), delay,
                         sstr, twf, twp))
                if big > 0 or rng.random() < 0.42:
                    maxr = float((22.0 + 55.0 * strength) * (1.9 if big else 1.0))
                    life = float((0.45 + 0.22 * strength) *
                                 (1.25 if big else 1.0))
                    ripple_acc[bi].append(
                        (tland, xland, maxr, life,
                         float(rng.uniform(0.0, 2.0 * math.pi)),
                         float(min(1.0, 0.45 + 0.4 * strength + 0.2 * hi))))

        # Every beat adds a large concentric ground ripple at the currently
        # tallest bar; these read as the beat's visible "impact".
        self.rain_beat_ripples = 0
        for bt, bs in zip(self.beats, self.beat_strength):
            fbi = int(round(float(bt) * FPS))
            if fbi < 0 or fbi >= n:
                continue
            k = int(np.argmax(self.vis160[:, fbi]))
            x = float(np.clip(self.bar_x[k], 320.0, W - 320.0))
            ripple_acc[fbi].append(
                (float(bt), x, float(150.0 + 180.0 * float(bs)),
                 float(0.85 + 0.26 * float(bs)),
                 float(rng.uniform(0.0, 2.0 * math.pi)), float(bs)))
            self.rain_beat_ripples += 1

        def packed(acc: list[list[tuple]]):
            out = [None] * n
            for fi, lst in enumerate(acc):
                if lst:
                    arr = np.asarray(lst, dtype=np.float32)
                    out[fi] = tuple(arr[:, j].copy() for j in range(arr.shape[1]))
            return out

        self.rain_drop_buckets = packed(drop_acc)
        self.rain_splash_buckets = packed(splash_acc)
        self.rain_ripple_buckets = packed(ripple_acc)

        # Bass peaks select occasional thunder events (decaying light pulse
        # plus a generated forked bolt).  Keep roughly one every 10 seconds.
        thr, _ = find_peaks(bass, height=np.percentile(bass, 99.5), distance=45)
        self.rain_thunder_env = np.zeros(n, dtype=np.float32)
        rngt = np.random.default_rng(2026122602)
        events = []
        low = float(bass[thr].min()) if len(thr) else 0.0
        highp = float(bass[thr].max()) if len(thr) else 1.0
        for fi0 in thr:
            st = float(np.clip(0.65 + 0.35 * (bass[fi0] - low) / (highp - low + 1e-9),
                               0.65, 1.0))
            for lag in range(int(0.5 * FPS) + 1):
                if fi0 + lag < n:
                    v = st * math.exp(-(lag / float(FPS)) / 0.105)
                    self.rain_thunder_env[fi0 + lag] = max(
                        float(self.rain_thunder_env[fi0 + lag]), float(v))
            bx = float(rngt.uniform(360.0, W - 360.0))
            path = []
            for j in range(17):
                yy = -4.0 + (ground - 44.0) * j / 16.0
                if 0 < j < 16:
                    bx = float(np.clip(bx + rngt.uniform(-27.0, 27.0), 20.0, W - 20.0))
                path.append((int(round(bx)), int(round(yy))))
            branches = []
            for anchor in (path[4], path[8], path[11]):
                bx0, by0 = anchor
                branch = [(bx0, by0)]
                for _ in range(4):
                    bx0 += int(rngt.integers(18, 55)) * (1 if rngt.random() < 0.5 else -1)
                    by0 += int(rngt.integers(22, 56))
                    branch.append((bx0, by0))
                branches.append(branch)
            events.append((float(fi0) / FPS, st, path, branches))
        self.rain_thunder_events = events
        self.rain_thunder_count = len(events)

        active = np.cumsum(active_delta[:-1])
        self.rain_drop_max_life = 1.7
        self.rain_splash_lookback = 20
        self.rain_ripple_lookback = 40
        self.rain_stats = {
            "total_drops": int(total_drops),
            "mean_active_drops_estimate": round(float(active.mean()), 1),
            "max_active_drops_estimate": int(active.max()),
            "onset_bursts": int(len(selected)),
            "onset_burst_drops": int(burst_count),
            "splash_particles": int(sum(len(a) for a in splash_acc)),
            "ripple_rings": int(sum(len(a) for a in ripple_acc)),
            "beat_ripples": int(self.rain_beat_ripples),
            "thunder_events": int(len(events)),
        }

    def _draw_rainstorm(self, frame, f, t):
        fi = max(0, min(self.n_frames - 1, int(f)))
        bass = float(self.bass_abs[fi])
        high = float(self.high[fi])
        ground = self.rain_ground_y
        rain_mask = np.zeros((H, W), np.uint8)
        splash_mask = np.zeros((H, W), np.uint8)
        ripple_mask = np.zeros((H, W), np.uint8)

        # Layer 1: slanted falling rain lines.  The tail uses the stored
        # velocity so the line angle follows the current mid-band wind.
        for f0 in range(max(0, fi - int(math.ceil(1.7 * FPS))), fi + 1):
            bucket = self.rain_drop_buckets[f0]
            if bucket is None:
                continue
            x0s, y0s, vxs, vys, lens, strgs, widths = bucket
            age = t - f0 / float(FPS)
            ys = y0s + vys * age
            act = np.flatnonzero((age > 0.0) & (ys < ground))
            if act.size == 0:
                continue
            for j in act:
                y = float(ys[j])
                x = float(x0s[j] + vxs[j] * age)
                ln = float(lens[j])
                vy = float(vys[j])
                vx = float(vxs[j])
                if not (3.0 <= x < W - 3.0):
                    continue
                val = int(255.0 * min(1.0, float(strgs[j]) * (0.82 + 0.30 * high)))
                if val < 12:
                    continue
                width = max(1, int(widths[j]))
                tip_x = int(round(x))
                tip_y = int(round(y))
                tail_x = int(round(x - vx / vy * ln))
                tail_y = int(round(y - ln))
                cv2.line(rain_mask, (tail_x, tail_y), (tip_x, tip_y),
                         int(val * 0.52), width, cv2.LINE_AA)
                short = min(10.0, ln)
                cv2.line(rain_mask,
                         (int(round(x - vx / vy * short)), int(round(y - short))),
                         (tip_x, tip_y), val, width, cv2.LINE_AA)
                cv2.circle(rain_mask, (tip_x, tip_y), 1, val, -1, cv2.LINE_AA)

        # Layer 2: tiny upward splash particles at each impact point.
        for f0 in range(max(0, fi - self.rain_splash_lookback), fi + 1):
            bucket = self.rain_splash_buckets[f0]
            if bucket is None:
                continue
            (t0s, x0s, vxs, vys, lifes, sizes, delays, strgs,
             twfs, twps) = bucket
            d = t - t0s - delays
            act = (d > 0.0) & (d < lifes)
            if not act.any():
                continue
            ids = np.flatnonzero(act)
            for j in ids:
                dj = float(d[j])
                life = float(lifes[j])
                u = dj / life
                y = ground + float(vys[j]) * dj + 250.0 * dj * dj
                if y > ground + 9.0:
                    continue
                x = float(x0s[j]) + float(vxs[j]) * dj
                tw = 0.55 + 0.45 * math.sin(float(twfs[j]) * dj + float(twps[j]))
                val = int(255.0 * max(0.0, (1.0 - u) ** 1.3) * float(strgs[j]) * tw)
                if val < 7 or not (2.0 <= x < W - 2.0):
                    continue
                size = max(1, int(round(float(sizes[j]) * (1.0 - 0.45 * u))))
                cv2.circle(splash_mask, (int(round(x)), int(round(y))), size,
                           val, -1, cv2.LINE_AA)

        # Layer 3: perspective concentric rings on the LED floor, plus dotted
        # outer rings on the larger (especially beat-driven) ripples.
        for f0 in range(max(0, fi - self.rain_ripple_lookback), fi + 1):
            bucket = self.rain_ripple_buckets[f0]
            if bucket is None:
                continue
            t0s, x0s, maxrs, lifes, phases, strgs = bucket
            age = t - t0s
            act = (age > 0.0) & (age < lifes)
            if not act.any():
                continue
            for j in np.flatnonzero(act):
                u = float(age[j] / lifes[j])
                rx = float(maxrs[j]) * (1.0 - (1.0 - u) ** 2.0)
                ry = max(1.0, rx * 0.29)
                fade = float((1.0 - u) ** 1.25) * float(strgs[j])
                val = int(max(5.0, 238.0 * fade))
                cx, cy = int(round(float(x0s[j]))), int(round(ground))
                rxi, ryi = max(1, int(round(rx))), max(1, int(round(ry)))
                cv2.ellipse(ripple_mask, (cx, cy), (rxi, ryi), 0, 0, 360,
                            int(val * 0.62), 1, cv2.LINE_AA)
                if maxrs[j] > 75.0:
                    cv2.ellipse(ripple_mask, (cx, cy), (rxi, ryi), 0, 0, 360,
                                val, 2, cv2.LINE_AA)
                    n_dots = max(18, min(56, int(rx / 7.0)))
                    ang = (np.linspace(0.0, 2.0 * math.pi, n_dots, endpoint=False) +
                           float(phases[j]) + 0.45 * u)
                    for ax, ay in zip(cx + rx * 1.16 * np.cos(ang),
                                      cy + ry * 1.16 * np.sin(ang)):
                        cv2.circle(ripple_mask, (int(round(ax)), int(round(ay))),
                                   1, val, -1, cv2.LINE_AA)

        if rain_mask.any():
            self.lib._add_mask(frame, rain_mask, 0, W, gain=0.78, white=0.42)
            self.lib._add_glow_mask(frame, rain_mask, 0, W, gain=0.32, sigma=2.4,
                                    white=0.14)
        if splash_mask.any():
            self.lib._add_mask(frame, splash_mask, 0, W, gain=0.86, white=0.60)
            self.lib._add_glow_mask(frame, splash_mask, 0, W, gain=0.28, sigma=3.0,
                                    white=0.18)
        if ripple_mask.any():
            self.lib._add_mask(frame, ripple_mask, 0, W, gain=0.86, white=0.48)
            self.lib._add_glow_mask(frame, ripple_mask, 0, W, gain=0.37, sigma=3.7,
                                    white=0.12)

        # Low-frequency thunder: a brief global light pulse plus the bolt.
        thunder = float(self.rain_thunder_env[fi])
        if thunder > 0.012:
            bolt_mask = np.zeros((H, W), np.uint8)
            for ev_t, ev_st, path, branches in self.rain_thunder_events:
                age = t - ev_t
                if 0.0 <= age < 0.5:
                    val = int(255.0 * min(1.0, ev_st * math.exp(
                        -age / 0.105)))
                    cv2.polylines(bolt_mask, [np.asarray(path, dtype=np.int32)],
                                  False, val, 2, cv2.LINE_AA)
                    for branch in branches:
                        cv2.polylines(bolt_mask, [np.asarray(branch, dtype=np.int32)],
                                      False, int(val * 0.72), 1, cv2.LINE_AA)
            if bolt_mask.any():
                self.lib._add_mask(frame, bolt_mask, 0, W, gain=0.90, white=0.72)
                self.lib._add_glow_mask(frame, bolt_mask, 0, W, gain=0.62,
                                        sigma=5.5, white=0.22)

        # Bass -> overall light level; thunder adds a short bright flash.
        gain = 0.93 + 0.12 * bass + 0.28 * thunder
        if abs(gain - 1.0) > 0.002:
            frame[:] = cv2.convertScaleAbs(frame, alpha=float(gain))

    def _draw_rhythm_falls(self, frame, t):
        fi = int(round(t * FPS))
        fi = max(0, min(self.n_frames - 1, fi))
        fi_prev = max(0, fi - 1)
        mask = np.zeros((H, W), np.uint8)
        any_on = False
        for ei, ev in enumerate(self.fall_events):
            (t0, strength, x0s, y0s, vxs, vfalls, lives, delays, sizes,
             sway_amp, sway_freq, phase, tw_freq, tw_phase) = ev
            elapsed = t - t0
            if elapsed <= 0.0 or elapsed > 1.95:
                continue
            ft = float(self.fall_clock[fi] - self.fall_clock0[ei])
            ft_prev = float(self.fall_clock[fi_prev] - self.fall_clock0[ei])
            if ft <= 0.0:
                continue
            bg = self.fall_beat_gain[ei] if self.walkers else None
            for j in range(len(x0s)):
                d = elapsed - float(delays[j])
                life = float(lives[j])
                if d <= 0.0 or d >= life:
                    continue
                prog = d / life
                sway = float(sway_amp[j]) * math.sin(
                    float(sway_freq[j]) * d + float(phase[j]))
                x = float(x0s[j]) + float(vxs[j]) * d + sway
                dp = max(0.0, d - 0.045)
                xp = float(x0s[j]) + float(vxs[j]) * dp + float(sway_amp[j]) * math.sin(
                    float(sway_freq[j]) * dp + float(phase[j]))
                if self.walkers:
                    adv = max(0.0, d + float(bg[j]) * (ft - d))
                    adv_prev = max(0.0, dp + float(bg[j]) * (ft_prev - dp))
                else:
                    adv = ft
                    adv_prev = max(0.0, ft_prev)
                y = float(y0s[j]) + float(vfalls[j]) * adv
                yp = float(y0s[j]) + float(vfalls[j]) * adv_prev
                tw = 0.58 + 0.42 * math.sin(float(tw_freq[j]) * d + float(tw_phase[j]))
                alpha = (1.0 - prog) ** 1.25 * (0.42 + 0.58 * strength) * tw
                if alpha < 0.035 or not (2 <= x < W - 2 and 2 <= y < H - 2):
                    continue
                val = int(np.clip(alpha * 255.0, 0, 255))
                size = int(max(1, round(float(sizes[j]) * (0.66 + 0.34 * (1.0 - prog)))))
                cv2.line(mask, (int(xp), int(yp)), (int(x), int(y)),
                         int(val * 0.45), max(1, size - 1), cv2.LINE_AA)
                cv2.circle(mask, (int(round(x)), int(round(y))), size, val, -1, cv2.LINE_AA)
                if tw > 0.82 and float(sizes[j]) >= 2:
                    gv = int(val * 0.40)
                    cv2.line(mask, (int(x) - 3, int(y)), (int(x) + 3, int(y)),
                             gv, 1, cv2.LINE_AA)
                    cv2.line(mask, (int(x), int(y) - 3), (int(x), int(y) + 3),
                             gv, 1, cv2.LINE_AA)
                any_on = True
        if any_on:
            self.lib._add_mask(frame, mask, 0, W, gain=0.85, white=0.56)
            self.lib._add_glow_mask(frame, mask, 0, W, gain=0.52, sigma=4.0, white=0.16)

    def _draw_lively_sparks(self, frame, t):
        mask = np.zeros((H, W), np.uint8)
        any_on = False
        fi = max(0, min(self.n_frames - 1, int(round(t * FPS))))
        fi_prev = max(0, fi - 1)
        for ei, ev in enumerate(self.spark_events):
            (t0, strengths, x0s, y0s, vxs, vys, lives, delays, sizes,
             sway_amp, sway_freq, phase, tw_freq, tw_phase, gravity) = ev
            elapsed = t - t0
            if elapsed <= 0.0 or elapsed > 1.6:
                continue
            if self.rhythm_fall:
                ft = max(0.0, float(self.fall_clock[fi] - self.spark_clock0[ei]))
                ft_prev = max(0.0, float(self.fall_clock[fi_prev] - self.spark_clock0[ei]))
            for j in range(len(x0s)):
                d = elapsed - float(delays[j])
                life = float(lives[j])
                if d <= 0.0 or d >= life:
                    continue
                prog = d / life
                # wandering sway grows in, then relaxes as the particle fades
                fade_sway = min(1.0, d * 2.5) * (1.0 - 0.35 * prog)
                sway = float(sway_amp[j]) * math.sin(
                    float(sway_freq[j]) * d + float(phase[j])) * fade_sway
                x = float(x0s[j]) + float(vxs[j]) * d + sway
                if self.rhythm_fall:
                    y = float(y0s[j]) + float(vys[j]) * d + float(gravity[j]) * ft * ft
                else:
                    y = float(y0s[j]) + float(vys[j]) * d + float(gravity[j]) * d * d
                dp = max(0.0, d - 0.045)
                fade_dp = min(1.0, dp * 2.5) * (1.0 - 0.35 * (dp / life))
                sway_p = float(sway_amp[j]) * math.sin(
                    float(sway_freq[j]) * dp + float(phase[j])) * fade_dp
                xp = float(x0s[j]) + float(vxs[j]) * dp + sway_p
                if self.rhythm_fall:
                    yp = float(y0s[j]) + float(vys[j]) * dp + float(gravity[j]) * ft_prev * ft_prev
                else:
                    yp = float(y0s[j]) + float(vys[j]) * dp + float(gravity[j]) * dp * dp
                tw = 0.58 + 0.42 * math.sin(float(tw_freq[j]) * d + float(tw_phase[j]))
                alpha = (1.0 - prog) ** 1.35 * float(strengths[j]) * tw
                if alpha < 0.035 or not (2 <= x < W - 2 and 2 <= y < H - 2):
                    continue
                val = int(np.clip(alpha * 255.0, 0, 255))
                size = int(max(1, round(float(sizes[j]) * (0.62 + 0.38 * (1.0 - prog)))))
                cv2.line(mask, (int(xp), int(yp)), (int(x), int(y)),
                         int(val * 0.48), max(1, size - 1), cv2.LINE_AA)
                cv2.circle(mask, (int(round(x)), int(round(y))), size, val,
                           -1, cv2.LINE_AA)
                if tw > 0.80 and float(sizes[j]) >= 2:
                    # occasional tiny four-point glint
                    gv = int(val * 0.42)
                    cv2.line(mask, (int(x) - 3, int(y)), (int(x) + 3, int(y)),
                             gv, 1, cv2.LINE_AA)
                    cv2.line(mask, (int(x), int(y) - 3), (int(x), int(y) + 3),
                             gv, 1, cv2.LINE_AA)
                any_on = True
        if any_on:
            self.lib._add_mask(frame, mask, 0, W, gain=0.90, white=0.46)
            self.lib._add_glow_mask(frame, mask, 0, W, gain=0.58, sigma=4.5, white=0.15)

    # ------------------------------------------------------------------ frame
    def finish_fades(self, frame, t):
        """Short fade-in/out using this scene's length, not the 40s default."""
        dur = self.n_frames / float(FPS)
        fade_in = float(smoothstep(t / 0.36)) if t < 0.36 else 1.0
        fade_out = (float(smoothstep((dur - 0.08 - t) / 1.22))
                    if t > dur - 1.30 else 1.0)
        fade = min(fade_in, fade_out)
        if fade < 0.9999:
            frame = cv2.convertScaleAbs(frame, alpha=fade)
        return frame

    def _bar_heights(self, f, pulse):
        return np.minimum(
            8.0 + (self.MAX_H - 8.0) * self.vis160[:, f] *
            (0.90 + 0.12 * float(self.energy[f])) + 9.0 * pulse,
            self.MAX_H + 4.0,
        ).astype(np.float32)

    def frame(self, f: int) -> np.ndarray:
        f = int(np.clip(f, 0, self.n_frames - 1))
        t = f / FPS
        e = float(self.energy[f])
        bass = float(self.bass_abs[f])
        mid = float(self.mid_abs[f])
        pulse = self.beat_pulse(t)
        frame = self.bg.copy()
        frame = cv2.addWeighted(frame, 1.0, self.amb_lh, 0.08 + 0.16 * e + 0.10 * pulse, 0)
        frame = cv2.addWeighted(frame, 1.0, self.amb_lw, 0.06 + 0.12 * mid, 0)
        frame = cv2.addWeighted(frame, 1.0, self.amb_rw, 0.06 + 0.12 * bass, 0)
        frame = cv2.addWeighted(frame, 1.0, self.amb_floor,
                                0.05 + 0.14 * e + 0.12 * pulse, 0)

        h = self._bar_heights(f, pulse)
        hx = np.where(self.xvalid, h[self.kx], 0.0).astype(np.float32)
        inside = self.yc <= hx[None, :]

        if self.monochrome:
            rgb = np.empty((self.ROI_H, W, 3), np.float32)
            rgb[:] = self.mono_rows[:, None, :]
            rainbow = None
        else:
            w = self._theme_weights(t)
            rainbow = self._rainbow_bgr(t)
            rgb = np.zeros((self.ROI_H, W, 3), np.float32)
            if w[0] > 0.001:
                rgb += w[0] * self.thermal_rows[:, None, :]
            if w[1] > 0.001:
                rgb += w[1] * rainbow[None, :, :]
            if w[2] > 0.001:
                rgb += w[2] * self.ice_rows[:, None, :]
        rgb *= self.vshade[..., None]
        # All colour modes now use the same narrow, separated LED columns.
        coverage = np.where(self.xvalid[None, :], self.x_on_cols[None, :], 0.0)
        coverage = coverage.astype(np.float32)
        inside_cov = inside.astype(np.float32) * coverage
        rgb *= inside_cov[..., None]
        core = np.clip(rgb, 0.0, 255.0).astype(np.uint8)
        core = (core.astype(np.float32) * self.led_gain[..., None]).astype(np.uint8)

        # White-hot top edge on each column, plus small detached peak dashes.
        depth = hx[None, :] - self.yc
        top_m = inside & (depth < 2.0) & (coverage > 0.25)
        if top_m.any():
            cf = core.astype(np.float32)
            cf[top_m] = np.clip(cf[top_m] * 0.30 + 255.0 * 0.70, 0, 255)
            core = cf.astype(np.uint8)
        peak_mask = np.zeros((self.ROI_H, W), np.uint8)
        for k in range(self.NBARS):
            ph = 8.0 + (self.MAX_H - 8.0) * float(self.peaks[k, f])
            if ph <= float(h[k]) + 10.0:
                continue
            bob = 0.0
            bob_x = 0.0
            peak_value = 255
            if self.lively_dots:
                if self.fireflies:
                    # Even more mobile peak spark: vertical bob + side sway,
                    # stronger twinkle, for the 512-bar "lively 2" variants.
                    bob = (2.9 * math.sin(2.0 * math.pi * (0.47 * t) + k * 0.37) +
                           0.9 * math.sin(2.0 * math.pi * (0.89 * t) + k * 0.13))
                    bob_x = 1.15 * math.sin(2.0 * math.pi * (0.34 * t) + k * 0.21)
                    tw = 0.50 + 0.50 * math.sin(2.0 * math.pi * (0.78 * t) + k * 0.63)
                    peak_value = int(round(100 + 155 * tw))
                else:
                    # Floating, twinkling peak sparks instead of a static dash.
                    bob = (2.4 * math.sin(2.0 * math.pi * (0.42 * t) + k * 0.37) +
                           0.7 * math.sin(2.0 * math.pi * (0.81 * t) + k * 0.11))
                    tw = 0.57 + 0.43 * math.sin(2.0 * math.pi * (0.62 * t) + k * 0.63)
                    peak_value = int(round(115 + 140 * tw))
            pty = int(round(self.BASE_Y - ph - 5.0 + bob)) - self.ROI_Y0
            if not (2 < pty < self.ROI_H - 2):
                continue
            xc_f = float(self.bar_x[k]) + bob_x
            xa = int(round(xc_f - self.peak_half))
            xb = int(round(xc_f + self.peak_half))
            cv2.line(peak_mask, (xa, pty), (xb, pty), peak_value, 2, cv2.LINE_AA)
            if self.lively_dots and tw > 0.74:
                xc = int(round(xc_f))
                cv2.circle(peak_mask, (xc, pty - 4), 1,
                           int(min(255, peak_value * 1.05)), -1, cv2.LINE_AA)
        if peak_mask.any():
            # Tint the cap with the current x/height colour, lifted to white.
            if self.monochrome:
                peak_rgb = np.empty((self.ROI_H, W, 3), np.float32)
                peak_rgb[:] = self.mono_rows[:, None, :]
            else:
                peak_rgb = np.zeros((self.ROI_H, W, 3), np.float32)
                peak_rgb += w[0] * self.thermal_rows[:, None, :]
                peak_rgb += w[1] * rainbow[None, :, :]
                peak_rgb += w[2] * self.ice_rows[:, None, :]
            p8 = np.clip(peak_rgb * 0.55 + 255.0 * 0.45, 0, 255).astype(np.uint8)
            if self.lively_dots:
                sel = peak_mask > 0
                factor = (0.50 + 0.50 * peak_mask[sel].astype(np.float32) / 255.0)
                core[sel] = np.clip(
                    p8[sel].astype(np.float32) * factor[:, None], 0, 255
                ).astype(np.uint8)
            else:
                core[peak_mask > 0] = p8[peak_mask > 0]

        # Full-frame layer localises all glow/blur work cleanly.
        layer = np.zeros((H, W, 3), np.uint8)
        layer[self.ROI_Y0:self.BASE_Y] = core
        glow1 = cv2.GaussianBlur(layer, (0, 0), 6.0)
        glow2 = cv2.GaussianBlur(layer, (0, 0), 22.0)
        frame = cv2.addWeighted(frame, 1.0, glow1, 0.50 + 0.10 * pulse, 0)
        frame = cv2.addWeighted(frame, 1.0, glow2, 0.42 + 0.08 * e, 0)
        frame[self.ROI_Y0:self.BASE_Y] = cv2.add(
            frame[self.ROI_Y0:self.BASE_Y], core
        )

        # Glossy-mirror reflection under the panel.
        # Mirror the whole height so tall bars never end in a horizontal cut.
        src = core[::-1]
        refl = cv2.GaussianBlur(src, (0, 0), 3.2).astype(np.float32)
        yy = np.linspace(1.0, 0.0, src.shape[0], dtype=np.float32)
        refl *= (yy ** 1.55 * 0.30)[:, None, None]
        refl = np.clip(refl, 0, 255).astype(np.uint8)
        y0 = self.BASE_Y + 8
        y1 = min(H, y0 + refl.shape[0])
        frame[y0:y1] = cv2.add(frame[y0:y1], refl[: y1 - y0])
        # Extra soft front edge / shelf glint, tinted by the energy.
        glitch = cv2.GaussianBlur(refl[: min(70, refl.shape[0])], (0, 0), 11.0)
        frame[y0:y0 + glitch.shape[0]] = cv2.add(frame[y0:y0 + glitch.shape[0]],
                                                   (glitch.astype(np.float32) * 0.32).astype(np.uint8))

        if self.lively_dots:
            self._draw_lively_sparks(frame, t)
        else:
            self._draw_sparks(frame, t)
        if self.rhythm_fall:
            self._draw_rhythm_falls(frame, t)
        if self.walkers:
            self._draw_walkers(frame, t)
        if self.dense_v2:
            self._draw_dense_v2_sparks(frame, t)
        if self.rainstorm:
            self._draw_rainstorm(frame, f, t)
        if self.monochrome:
            grey = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            # A small contrast lift keeps the LED top edges legible on a
            # greyscale projector, while the background stays deep black.
            grey = np.clip((grey.astype(np.float32) - 5.0) * 1.06, 0.0, 255.0).astype(np.uint8)
            frame = cv2.cvtColor(grey, cv2.COLOR_GRAY2BGR)
        frame = cv2.multiply(frame, self.vignette, scale=1.0 / 255.0)
        frame = self.add_grain(frame, f, 0.013)
        return self.finish_fades(frame, t)
