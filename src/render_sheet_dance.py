#!/usr/bin/env python3
"""CITY OF STARS — a vertical piano-sheet dance, inspired by a phone screen recording.

The score is the supplied 3-page piano PDF.  Each grand-staff system is cut out
and scrolled continuously while a little dancer silhouette rides the top staff.
Colour washes, a beat-driven spotlight and alternating light/dark moods turn the
score into a music video.  No social-app branding, account names or phone status
bars are reproduced.
"""
from __future__ import annotations

import argparse
import bisect
import json
import math
import os
import subprocess
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np
import pymupdf
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
PDF_DEFAULT = str(ROOT / "music/la_la_land_-_city_of_stars_for_piano.pdf")
FEATURES_DEFAULT = str(ROOT / "work/lalaland_dance_features.npz")
DANCER_MASK_DEFAULT = str(ROOT / "assets/lalaland_dancer_mask.png")
POSE_DIR_DEFAULT = str(ROOT / "assets/lalaland_dancer_poses")
AUDIO_DEFAULT = str(ROOT / "music/Lalaland_-_city_of_stars_(mp3.pm).m4a")
OUT_DEFAULT = str(ROOT / "deliverables/lalaland/city_of_stars_sheet_dance_1080x2336_30fps.mp4")

W, H = 1080, 2336
FPS = 30
BG_W, BG_H = 270, 584


def ease(x: float) -> float:
    x = 0.0 if x < 0.0 else 1.0 if x > 1.0 else x
    return x * x * (3.0 - 2.0 * x)


def hx(h: str) -> np.ndarray:
    """hex RGB -> float BGR array."""
    h = h.strip().lstrip("#")
    return np.array([int(h[4:6], 16), int(h[2:4], 16), int(h[0:2], 16)],
                    dtype=np.float32)


# A warm page turning into a violet/orange evening.
THEME_KEYS = np.array([0.00, 0.20, 0.40, 0.55, 0.63, 0.80, 1.00], dtype=np.float32)
THEME_TOP = np.stack([hx(c) for c in ["#FCF5E9", "#F9E8D6", "#F2E0E7", "#E6D7ED",
                                        "#49336C", "#4A326B", "#2F1B45"]])
THEME_BOTTOM = np.stack([hx(c) for c in ["#F4E1C8", "#F0D0BD", "#D7C6E4", "#B297CF",
                                           "#1C102C", "#190D27", "#0C0714"]])
THEME_GLOW = np.stack([hx(c) for c in ["#FFC27C", "#FFAD76", "#FF9C95", "#FF977D",
                                         "#FF9557", "#FF8A4D", "#FF7B42"]])
THEME_DARK = np.array([0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0], dtype=np.float32)

MEASURE_COLS = [hx(c) for c in ["#E85D54", "#F3A34A", "#EBD35A", "#5FB5D9",
                                 "#9B84E3", "#E58AB8", "#66C6A5"]]


def _ints(c: np.ndarray) -> tuple[int, int, int]:
    return tuple(int(round(float(v))) for v in c)


# --------------------------------------------------------------------------- score
def _group_runs(ids: np.ndarray, join_gap: int) -> list[tuple[int, int]]:
    out: list[tuple[int, int]] = []
    if len(ids) == 0:
        return out
    s = p = int(ids[0])
    for x in ids[1:]:
        x = int(x)
        if x > p + join_gap:
            out.append((s, p))
            s = x
        p = x
    out.append((s, p))
    return out


def build_systems(pdf_path: str, out_w: int = W) -> list[dict]:
    """Rasterize the PDF and cut its grand-staff systems into wide strips."""
    doc = pymupdf.open(pdf_path)
    systems: list[dict] = []
    for pi, page in enumerate(doc):
        pix = page.get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)
        rgb = np.frombuffer(pix.samples, dtype=np.uint8).reshape(
            pix.height, pix.width, pix.n).copy()
        gray = cv2.cvtColor(rgb[:, :, :3], cv2.COLOR_RGB2GRAY)
        h, w = gray.shape

        row_count = (gray < 200).sum(1)
        row_ids = np.where(row_count > 0.35 * w)[0]
        lines = _group_runs(row_ids, 25)
        sys_bands: list[list[int]] = []
        for a, b in lines:
            if sys_bands and a - sys_bands[-1][1] < 80:
                sys_bands[-1][1] = b
            else:
                sys_bands.append([a, b])

        # All pages use the same horizontal crop: full music block plus the
        # small printed measure number on the left.
        x0, x1 = 24, 1166
        for sy0, sy1 in sys_bands:
            # Long vertical dark runs = barlines.  A barline spans both staves.
            col = (gray[sy0:sy1] < 150).sum(0)
            run_ids = np.where(col > 0.90 * (sy1 - sy0))[0]
            runs = _group_runs(run_ids, 4)
            centers = [int(round((a + b) / 2.0)) for a, b in runs]
            merged: list[float] = []
            for c in centers:
                if merged and c - merged[-1] < 18:
                    merged[-1] = (merged[-1] + c) / 2.0
                else:
                    merged.append(float(c))
            bars = [float(v) for v in merged]

            cy0 = max(0, sy0 - 30)
            cy1 = min(h, sy1 + 30)
            crop = gray[cy0:cy1, x0:x1]
            scale = out_w / float(x1 - x0)
            nh = int(round(crop.shape[0] * scale))
            small = cv2.resize(crop, (out_w, nh), interpolation=cv2.INTER_AREA)
            ink = np.clip((255.0 - small.astype(np.float32)) / 255.0 * 1.12,
                          0.0, 1.0)
            systems.append({
                "page": pi + 1,
                "sy0": sy0, "sy1": sy1,
                "topline": (sy0 - cy0) * scale,
                "height": nh,
                "ink": ink.astype(np.float32),
                "bars": [(b - x0) * scale for b in bars],
                "count": max(1, len(bars) - 1),
            })
    doc.close()
    return systems


# --------------------------------------------------------------------------- title
def _font(path: str, size: int, index: int = 0) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(path, size=size, index=index)
    except Exception:
        return ImageFont.load_default(size=size)


FONT_SERIF = "/System/Library/Fonts/Supplemental/Baskerville.ttc"
FONT_DIDOT = "/System/Library/Fonts/Supplemental/Didot.ttc"
FONT_CHINESE = "/System/Library/Fonts/Supplemental/Songti.ttc"


def draw_tracked(draw: ImageDraw.ImageDraw, y: int, text: str, font,
                 fill, tracking: float = 0.0, center_x: float | None = None) -> None:
    widths = [draw.textlength(ch, font=font) for ch in text]
    total = sum(widths) + tracking * max(0, len(text) - 1)
    x = (W * 0.5 if center_x is None else center_x) - total / 2.0
    for ch, w in zip(text, widths):
        draw.text((x, y), ch, font=font, fill=fill, anchor="la")
        x += w + tracking


def build_title_alpha(width: int = W, height: int = H) -> np.ndarray:
    """RGBA title card used during the first seconds (portrait or landscape)."""
    w, h = width, height
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    dark = (42, 30, 33, 255)
    gold = (150, 92, 47, 255)
    soft = (103, 83, 74, 255)

    if w > h:
        # 1920×1080 landscape title: a compact, wide-screen version of the
        # portrait card, centred vertically.
        draw_tracked(d, 208, "LA LA LAND", _font(FONT_SERIF, 68, 4),
                     gold, tracking=4.0, center_x=w / 2)
        d.text((w / 2, 360), "City of Stars", font=_font(FONT_DIDOT, 148, 1),
               fill=dark, anchor="mm")
        d.line([(w / 2 - 240, 453), (w / 2 - 27, 453)], fill=gold, width=2)
        d.line([(w / 2 + 27, 453), (w / 2 + 240, 453)], fill=gold, width=2)
        d.polygon([(w / 2, 441), (w / 2 + 11, 454),
                   (w / 2, 467), (w / 2 - 11, 454)], fill=gold)
        d.text((w / 2, 525), "爱 乐 之 城", font=_font(FONT_CHINESE, 40, 3),
               fill=soft, anchor="mm")
        draw_tracked(d, 586, "A PIANO SHEET DANCE", _font(FONT_SERIF, 30, 2),
                     dark, tracking=7.0, center_x=w / 2)
        draw_tracked(d, 642, "五线谱，在跳舞", _font(FONT_CHINESE, 34, 3),
                     gold, tracking=4.0, center_x=w / 2)
        d.line([(w / 2 - 210, 716), (w / 2 + 210, 716)],
               fill=(170, 127, 86, 160), width=1)
        d.text((w / 2, 752), "Music by Justin Hurwitz   ·   Piano arrangement by RowanMusic",
               font=_font(FONT_SERIF, 25, 0), fill=soft, anchor="mm")
        d.text((w / 2, 793), "Tempo 105 BPM   ·   Swing", font=_font(FONT_SERIF, 25, 0),
               fill=soft, anchor="mm")
        return np.asarray(img).astype(np.float32) / 255.0

    draw_tracked(d, 558, "LA LA LAND", _font(FONT_SERIF, 88, 4),
                 gold, tracking=2.0, center_x=w / 2)
    d.text((w / 2, 743), "City of Stars", font=_font(FONT_DIDOT, 186, 1),
           fill=dark, anchor="mm")
    d.line([(w / 2 - 250, 862), (w / 2 - 26, 862)], fill=gold, width=2)
    d.line([(w / 2 + 26, 862), (w / 2 + 250, 862)], fill=gold, width=2)
    d.polygon([(w / 2, 854), (w / 2 + 11, 867),
               (w / 2, 880), (w / 2 - 11, 867)], fill=gold)
    d.text((w / 2, 950), "爱 乐 之 城", font=_font(FONT_CHINESE, 54, 3),
           fill=soft, anchor="mm")
    draw_tracked(d, 1040, "A PIANO SHEET DANCE", _font(FONT_SERIF, 36, 2),
                 dark, tracking=8.0, center_x=w / 2)
    draw_tracked(d, 1120, "五线谱，在跳舞", _font(FONT_CHINESE, 40, 3),
                 gold, tracking=4.0, center_x=w / 2)
    d.line([(w / 2 - 160, 1220), (w / 2 + 160, 1220)],
           fill=(170, 127, 86, 160), width=1)
    d.text((w / 2, 1262), "Music by Justin Hurwitz   ·   Piano arrangement by RowanMusic",
           font=_font(FONT_SERIF, 30, 0), fill=soft, anchor="mm")
    d.text((w / 2, 1310), "Tempo 105 BPM   ·   Swing",
           font=_font(FONT_SERIF, 30, 0), fill=soft, anchor="mm")
    return np.asarray(img).astype(np.float32) / 255.0


# --------------------------------------------------------------------------- scene
class SheetDanceScene:
    def __init__(self, pdf_path: str = PDF_DEFAULT,
                 features_path: str = FEATURES_DEFAULT,
                 dancer_mask_path: str = DANCER_MASK_DEFAULT,
                 width: int = W, height: int = H, single_line: bool = False,
                 pose_dir: str | None = POSE_DIR_DEFAULT):
        self.w, self.h = width, height
        self.single_line = single_line
        self.systems = build_systems(pdf_path, self.w)
        m = 0
        for i, s in enumerate(self.systems):
            s["index"] = i
            s["m0"] = m
            m += s["count"]
        self.measure_count = m

        # Lay the strips out vertically in virtual coordinates.
        self.gap = 270
        y = 0.0
        for s in self.systems:
            s["top"] = y
            s["center"] = y + s["height"] / 2.0
            y += s["height"] + self.gap
        self.score_height = y

        f = np.load(features_path)
        self.pulse = f["pulse"].astype(np.float32)
        self.energy = f["energy"].astype(np.float32)
        self.brightness = f["brightness"].astype(np.float32)
        self.onset = f["onset"].astype(np.float32)
        self.beat_times = (f["beat_times"].astype(np.float32)
                           if "beat_times" in f.files else np.empty(0, np.float32))
        self.duration = float(f["duration"])
        self.n_frames = int(round(self.duration * FPS))
        self.tgrid = np.arange(self.n_frames, dtype=np.float32) / FPS

        self.scroll_start = 2.35
        self.scroll_end = self.duration - 1.10

        self.bg_u, self.bg_v = np.meshgrid(
            np.linspace(0.0, 1.0, BG_W, dtype=np.float32),
            np.linspace(0.0, 1.0, BG_H, dtype=np.float32))
        self.title_alpha = build_title_alpha(self.w, self.h)

        mask = cv2.imread(dancer_mask_path, cv2.IMREAD_GRAYSCALE)
        if mask is None:
            raise SystemExit(f"missing dancer mask: {dancer_mask_path}")
        dh = int(round(self.h * (0.14 if self.single_line else 0.085)))
        dw = int(round(mask.shape[1] * dh / mask.shape[0]))
        self.dancer_alpha = cv2.resize(mask, (dw, dh),
                                       interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
        self.dancer_w, self.dancer_h = dw, dh

        # A 16-pose dancing loop extracted from the reference recording.  It
        # is used only by the landscape single-line version; the older
        # portrait trail version keeps the single silhouette above.
        self.poses: list[np.ndarray] = []
        if self.single_line and pose_dir and os.path.isdir(pose_dir):
            scale = self.dancer_h / 98.0
            for fn in sorted(os.listdir(pose_dir)):
                if not (fn.startswith("pose_") and fn.endswith(".png")):
                    continue
                src = cv2.imread(os.path.join(pose_dir, fn), cv2.IMREAD_GRAYSCALE)
                if src is None:
                    continue
                hh = max(1, int(round(src.shape[0] * scale)))
                ww = max(1, int(round(src.shape[1] * scale)))
                self.poses.append(
                    cv2.resize(src, (ww, hh),
                               interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0)
        self.pose_count = len(self.poses)

        # Darken edges slightly without a hard border.
        yy, xx = np.mgrid[0:self.h, 0:self.w].astype(np.float32)
        nx = (xx - self.w / 2) / (self.w / 2)
        ny = (yy - self.h / 2) / (self.h / 2)
        self.vignette = np.clip(1.0 - 0.13 * (nx * nx + ny * ny), 0.72, 1.0)
        del yy, xx

    # -------------------------------------------------------------- state lookup
    def _theme(self, u: float):
        top = np.array([np.interp(u, THEME_KEYS, THEME_TOP[:, c]) for c in range(3)],
                       dtype=np.float32)
        bottom = np.array([np.interp(u, THEME_KEYS, THEME_BOTTOM[:, c]) for c in range(3)],
                          dtype=np.float32)
        glow = np.array([np.interp(u, THEME_KEYS, THEME_GLOW[:, c]) for c in range(3)],
                        dtype=np.float32)
        dark = float(np.interp(u, THEME_KEYS, THEME_DARK))
        return top, bottom, glow, dark

    def _state(self, t: float) -> dict:
        if t <= self.scroll_start:
            u = 0.0
        elif t >= self.scroll_end:
            u = float(self.measure_count) - 1e-6
        else:
            u = (t - self.scroll_start) / (self.scroll_end - self.scroll_start) * self.measure_count
        gm = min(self.measure_count - 1, max(0, int(u)))
        frac = float(u - gm)
        # find system by measure offset
        m0s = [s["m0"] for s in self.systems]
        si = bisect.bisect_right(m0s, gm) - 1
        s = self.systems[si]
        lm = gm - s["m0"]
        # interpolate the scroll centre over the current system duration
        if si + 1 < len(self.systems):
            c0, c1 = s["center"], self.systems[si + 1]["center"]
            q = (lm + frac) / float(s["count"])
            scroll = c0 + (c1 - c0) * q
        else:
            scroll = s["center"]
        # dancer x from the current measure span, clamped to keep her on screen
        bx = s["bars"]
        j = min(max(lm, 0), len(bx) - 2)
        x = bx[j] + (bx[j + 1] - bx[j]) * frac
        x = min(self.w - 95.0, max(95.0, x))
        top_screen = self.h / 2.0 + (s["top"] - scroll)
        base_y = top_screen + s["topline"]
        line_top = top_screen
        line_alpha = 1.0
        if self.single_line:
            # Only the currently playing grand staff stays on screen.
            line_top = (self.h - s["height"]) / 2.0
            base_y = line_top + s["topline"]
            lp = (lm + frac) / float(s["count"])
            line_alpha = ease(min(1.0, max(0.0, min(lp, 1.0 - lp) / 0.05)))
        return {"system": s, "si": si, "local_m": lm, "frac": frac,
                "gm": gm, "scroll": scroll, "x": x, "base_y": base_y,
                "line_top": line_top, "line_alpha": line_alpha}

    # -------------------------------------------------------------- background
    def _background(self, t: float, u: float, cx: float, cy: float):
        e = float(self.energy[min(self.n_frames - 1, max(0, int(round(t * FPS))))])
        pi = int(round(t * FPS))
        pulse = float(self.pulse[min(self.n_frames - 1, max(0, pi))])
        top, bottom, glow, dark = self._theme(u)

        v = self.bg_v
        bg = top[None, None, :] * (1.0 - v[..., None]) + bottom[None, None, :] * v[..., None]

        gx = (self.bg_u - cx / self.w) / 0.32
        gy = (self.bg_v - cy / self.h) / 0.22
        g = np.exp(-(gx * gx + gy * gy) * 1.45)
        bg += glow[None, None, :] * (g * (0.12 + 0.18 * pulse + 0.09 * e))[..., None]

        if dark > 0.01:
            r = np.sqrt(gx * gx + gy * gy) / 0.88
            sun = np.clip(1.0 - r, 0.0, 1.0) ** 1.3
            strength = dark * (0.41 + 0.18 * pulse)
            bg = bg * (1.0 - strength * sun[..., None]) + glow[None, None, :] * strength * sun[..., None]

        return cv2.resize(np.clip(bg, 0.0, 255.0).astype(np.uint8),
                          (self.w, self.h), interpolation=cv2.INTER_LINEAR)

    # -------------------------------------------------------------- rendering
    def _draw_dancer(self, frame: np.ndarray, state: dict, t: float,
                     alpha: float = 1.0) -> None:
        if alpha <= 0.002:
            return
        fi = min(self.n_frames - 1, max(0, int(round(t * FPS))))
        pulse = float(self.pulse[fi])
        e = float(self.energy[fi])
        angle = 3.5 * math.sin(2.0 * math.pi * 0.43 * t + 0.3) + 4.0 * pulse * math.sin(2.1 * t)
        i = bisect.bisect_right(self.beat_times, t) - 1 if len(self.beat_times) else -1
        if self.single_line and len(self.beat_times):
            # A clear parabolic leap on every beat: the dancer rises off the
            # staff line, peaks mid-beat and lands before the next one.
            jump = 0.0
            jump_phase = 0.0
            if i >= 0:
                age = t - float(self.beat_times[i])
                if 0.0 <= age < 0.54:
                    jump_phase = age / 0.54
                    power = 0.55 + 0.45 * e
                    jump = (48.0 + 58.0 * power) * math.sin(math.pi * jump_phase) ** 0.9
            bounce = jump
            angle += 6.0 * math.sin(math.pi * jump_phase)
        else:
            bounce = 12.0 * pulse * (0.7 + 0.6 * e)
            # a tiny hover: never completely frozen
            bounce += 3.0 * (0.5 + 0.5 * math.sin(2.0 * math.pi * 0.52 * t))

        if self.poses:
            # Choreography cut from the reference: 16 poses over 8 beats,
            # changing on every half-beat and tied to the detected beat clock.
            if i >= 0:
                bt0 = float(self.beat_times[i])
                nxt = (float(self.beat_times[i + 1])
                       if i + 1 < len(self.beat_times) else bt0 + 0.557)
                ph = min(1.0, max(0.0, (t - bt0) / max(1e-3, nxt - bt0)))
                pose_i = int((i + ph) * 2.0) % self.pose_count
            else:
                pose_i = 0
            mask = self.poses[pose_i]
        else:
            mask = self.dancer_alpha
        mh, mw = mask.shape[:2]
        if alpha < 0.999:
            mask = mask * alpha
        # rotate around the bottom centre so the feet stay on the staff line
        if abs(angle) > 0.05:
            mat = cv2.getRotationMatrix2D((mw / 2.0, mh - 1.0),
                                         angle, 1.0)
            mask = cv2.warpAffine(mask, mat, (mw, mh),
                                  flags=cv2.INTER_LINEAR,
                                  borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        bx = state["x"] + 5.0 * math.sin(2.0 * math.pi * 0.27 * t)
        by = state["base_y"] - mh + 3.0 - bounce
        x0 = int(round(bx - mw / 2.0))
        y0 = int(round(by))
        x1, y1 = x0 + mw, y0 + mh
        sx0, sy0 = max(0, x0), max(0, y0)
        sx1, sy1 = min(self.w, x1), min(self.h, y1)
        if sx1 <= sx0 or sy1 <= sy0:
            return
        a = mask[sy0 - y0:sy1 - y0, sx0 - x0:sx1 - x0]
        roi = frame[sy0:sy1, sx0:sx1].astype(np.float32)
        col = np.array([24.0, 22.0, 29.0], dtype=np.float32)  # BGR dark silhouette
        roi = roi * (1.0 - a[..., None]) + col[None, None, :] * a[..., None]
        frame[sy0:sy1, sx0:sx1] = np.clip(roi + 0.5, 0, 255).astype(np.uint8)

    def _draw_ink(self, frame: np.ndarray, s: dict, top_screen: float,
                  alpha: float, ink_bgr: np.ndarray) -> None:
        y0 = int(round(top_screen))
        y1 = y0 + s["height"]
        sy0, sy1 = max(0, y0), min(self.h, y1)
        if sy1 <= sy0:
            return
        ink = s["ink"][sy0 - y0:sy1 - y0]
        a = (ink * alpha)[..., None]
        roi = frame[sy0:sy1].astype(np.float32)
        roi = roi * (1.0 - a) + ink_bgr[None, None, :] * a
        frame[sy0:sy1] = np.clip(roi + 0.5, 0, 255).astype(np.uint8)

    def _draw_wash(self, frame: np.ndarray, s: dict, top_screen: float,
                   local_m: int, alpha: float, gm: int) -> None:
        # colour the active measure plus a short afterglow on the preceding ones
        for back, strength in ((0, 0.27), (1, 0.16), (2, 0.09)):
            lm = local_m - back
            if lm < 0 or lm + 1 >= len(s["bars"]):
                continue
            x0 = int(round(s["bars"][lm]))
            x1 = int(round(s["bars"][lm + 1]))
            if x1 <= x0:
                continue
            y0 = int(round(top_screen))
            y1 = y0 + s["height"]
            sy0, sy1 = max(0, y0), min(self.h, y1)
            if sy1 <= sy0:
                continue
            col = MEASURE_COLS[(gm - back) % len(MEASURE_COLS)]
            # a rectangle exactly matching the measure, slightly soft at edges
            h_ = sy1 - sy0
            w_ = x1 - x0
            if h_ <= 2 or w_ <= 2:
                continue
            patch = np.empty((h_, w_, 3), dtype=np.float32)
            patch[:] = col
            roi = frame[sy0:sy1, x0:x1].astype(np.float32)
            roi = roi * (1.0 - strength * alpha) + patch * (strength * alpha)
            frame[sy0:sy1, x0:x1] = np.clip(roi + 0.5, 0, 255).astype(np.uint8)

    def _draw_footer(self, frame: np.ndarray, t: float, dark: float) -> None:
        # slim progress line with a compact, unobtrusive caption
        fg = np.array([242, 236, 228], dtype=np.float32) if dark > 0.5 else np.array([62, 48, 43], dtype=np.float32)
        x0, x1 = 74, self.w - 74
        y = self.h - 64
        cv2.line(frame, (x0, y), (x1, y), _ints(fg * 0.35), 1, cv2.LINE_AA)
        p = min(1.0, max(0.0, t / self.duration))
        xe = int(round(x0 + (x1 - x0) * p))
        if xe > x0:
            cv2.line(frame, (x0, y), (xe, y), _ints(fg), 3, cv2.LINE_AA)
        cv2.circle(frame, (xe, y), 5, _ints(fg), -1, cv2.LINE_AA)

    def _title_view(self, t: float, u: float) -> np.ndarray:
        bg = self._background(t, u, self.w * 0.5, self.h * 0.42)
        a = self.title_alpha
        frame = (bg.astype(np.float32) * (1.0 - a[:, :, 3:4]) +
                 a[:, :, :3][:, :, ::-1] * 255.0 * a[:, :, 3:4])
        return np.clip(frame, 0, 255).astype(np.uint8)

    def _main_view(self, t: float, u: float, state: dict, dark: float) -> np.ndarray:
        cx = state["x"]
        cy = state["base_y"] - self.h * 0.045
        frame = self._background(t, u, cx, cy)
        ink_light = np.array([25.0, 23.0, 25.0], dtype=np.float32)
        ink_dark = np.array([246.0, 239.0, 229.0], dtype=np.float32)
        ink_bgr = ink_light * (1.0 - dark) + ink_dark * dark

        if self.single_line:
            # Only the currently playing grand staff: no neighbouring lines
            # or ghost staves.  It fades briefly while changing system.
            ss = state["system"]
            top_screen = state["line_top"]
            a = state["line_alpha"]
            if a > 0.002:
                self._draw_wash(frame, ss, top_screen, state["local_m"],
                                a, state["gm"])
                self._draw_ink(frame, ss, top_screen, a, ink_bgr)
            self._draw_dancer(frame, state, t, a)
        else:
            # The older portrait version keeps its neighbouring systems.
            for ss in self.systems:
                si = ss["index"]
                top_screen = self.h / 2.0 + (ss["top"] - state["scroll"])
                if top_screen > self.h + 40 or top_screen + ss["height"] < -40:
                    continue
                d = abs((top_screen + ss["height"] / 2.0) - self.h / 2.0)
                alpha = max(0.0, 1.0 - max(0.0, d - 210.0) / 770.0)
                if alpha <= 0.0:
                    continue
                if si == state["si"]:
                    self._draw_wash(frame, ss, top_screen, state["local_m"],
                                    1.0, state["gm"])
                self._draw_ink(frame, ss, top_screen, alpha, ink_bgr)
            self._draw_dancer(frame, state, t)
        self._draw_footer(frame, t, dark)
        return frame

    def frame(self, f: int) -> np.ndarray:
        f = int(min(self.n_frames - 1, max(0, f)))
        t = f / FPS
        u = min(1.0, max(0.0, t / self.duration))
        state = self._state(t)
        dark = self._theme(u)[3]

        if t < 1.70:
            frame = self._title_view(t, u)
            if t < 0.45:
                frame = (frame.astype(np.float32) * ease(t / 0.45)).astype(np.uint8)
            return self._finish(frame, t)

        # Fade the title out to the plain paper, then fade the score in:
        # the two text layers never sit on top of each other.
        if t < 2.15:
            a = 1.0 - ease((t - 1.70) / 0.45)
            title_frame = self._title_view(t, u)
            bg = self._background(t, u, self.w * 0.5, self.h * 0.42)
            frame = cv2.addWeighted(title_frame, a, bg, 1.0 - a, 0.0)
            return self._finish(frame, t)

        main_frame = self._main_view(t, u, state, dark)
        if t < 2.50:
            a = ease((t - 2.12) / 0.38)
            bg = self._background(t, u, state["x"],
                                  state["base_y"] - self.h * 0.045)
            frame = cv2.addWeighted(main_frame, a, bg, 1.0 - a, 0.0)
            return self._finish(frame, t)
        return self._finish(main_frame, t)

    def _finish(self, frame: np.ndarray, t: float) -> np.ndarray:
        # vignette + a very light analog grain
        frame = (frame.astype(np.float32) * self.vignette[..., None] + 0.5).astype(np.uint8)
        # fade out at the very end
        fo = 1.0
        if t > self.duration - 1.15:
            fo = ease((self.duration - t) / 1.15)
        if fo < 0.999:
            frame = (frame.astype(np.float32) * fo + 0.5).astype(np.uint8)
        return frame


# --------------------------------------------------------------------------- worker
_SCENE: SheetDanceScene | None = None
_CFG: dict = {}


def _init_worker(cfg: dict) -> None:
    global _SCENE, _CFG
    cv2.setNumThreads(1)
    _CFG = cfg
    _SCENE = SheetDanceScene(cfg["pdf"], cfg["features"], cfg["dancer"],
                             width=cfg["width"], height=cfg["height"],
                             single_line=cfg["single_line"])


def _worker_frame(f: int) -> bytes:
    assert _SCENE is not None
    return cv2.cvtColor(_SCENE.frame(f), cv2.COLOR_BGR2RGB).tobytes()


def encode(scene: SheetDanceScene, cfg: dict, out_path: str, workers: int,
           crf: int, preset: str, limit: int | None) -> None:
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    n = scene.n_frames if limit is None else max(1, min(scene.n_frames, limit))
    dur = n / FPS
    level = "4.2" if scene.w <= 1920 and scene.h <= 1080 else "5.0"
    if cfg["audio"].lower().endswith(".wav"):
        audio_codec = ["-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-ac", "2"]
    else:
        audio_codec = ["-c:a", "copy"]
    comment = ("Landscape 1080p piano-sheet dance for the 40-second climax; "
               "only the current grand-staff line is shown." if scene.single_line else
               "Vertical sheet-music dance made from the supplied piano PDF and m4a audio.")
    cmd = [
        ff, "-hide_banner", "-y", "-loglevel", "warning",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{scene.w}x{scene.h}", "-r", str(FPS), "-i", "-",
        "-i", cfg["audio"],
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
        "-profile:v", "high", "-level:v", level,
        "-x264-params", "keyint=60:min-keyint=30:scenecut=0:aq-mode=3",
        "-bsf:v", "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:video_full_range_flag=0",
        "-threads", "4",
        "-pix_fmt", "yuv420p",
        "-color_primaries", "bt709", "-color_trc", "bt709",
        "-colorspace", "bt709", "-color_range", "tv",
        *audio_codec, "-movflags", "+faststart",
        "-metadata", "title=City of Stars — Piano Sheet Dance (La La Land)",
        "-metadata", "artist=Justin Hurwitz · Piano arrangement RowanMusic",
        "-metadata", "album=La La Land — Piano Sheet Dance",
        "-metadata", "comment=" + comment,
        "-t", f"{dur:.3f}", str(out),
    ]
    print(f"[encode] {n} frames -> {out}", flush=True)
    t0 = time.time()
    log_path = Path("work") / "sheet_dance_ffmpeg.log"
    log_fh = open(log_path, "w", encoding="utf-8")
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=log_fh)
    assert p.stdin is not None
    if workers > 1:
        with ProcessPoolExecutor(max_workers=workers, initializer=_init_worker,
                                 initargs=(cfg,)) as ex:
            for i, rgb in enumerate(ex.map(_worker_frame, range(n), chunksize=2)):
                p.stdin.write(rgb)
                if i % 120 == 0 or i == n - 1:
                    print(f"[render] {i+1}/{n} {100*(i+1)/n:5.1f}%  {time.time()-t0:6.1f}s", flush=True)
    else:
        for i in range(n):
            p.stdin.write(cv2.cvtColor(scene.frame(i), cv2.COLOR_BGR2RGB).tobytes())
            if i % 120 == 0 or i == n - 1:
                print(f"[render] {i+1}/{n} {100*(i+1)/n:5.1f}%  {time.time()-t0:6.1f}s", flush=True)
    p.stdin.close()
    code = p.wait()
    log_fh.close()
    err = log_path.read_text(errors="replace")
    if code != 0:
        print(err[-4000:], flush=True)
        raise SystemExit(code)
    print(f"[done] {out} {out.stat().st_size/1e6:.1f} MB in {time.time()-t0:.1f}s", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", default=PDF_DEFAULT)
    ap.add_argument("--features", default=FEATURES_DEFAULT)
    ap.add_argument("--dancer", default=DANCER_MASK_DEFAULT)
    ap.add_argument("--audio", default=AUDIO_DEFAULT)
    ap.add_argument("--output", default=OUT_DEFAULT)
    ap.add_argument("--stills", nargs="*", type=float, default=None)
    ap.add_argument("--outdir", default="previews/sheet_dance")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--crf", type=int, default=18)
    ap.add_argument("--preset", default="slow")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--width", type=int, default=W)
    ap.add_argument("--height", type=int, default=H)
    ap.add_argument("--single-line", action="store_true")
    a = ap.parse_args()
    cfg = {"pdf": a.pdf, "features": a.features, "dancer": a.dancer,
           "audio": a.audio, "width": a.width, "height": a.height,
           "single_line": a.single_line}
    scene = SheetDanceScene(a.pdf, a.features, a.dancer, width=a.width,
                            height=a.height, single_line=a.single_line)
    print(f"[score] {len(scene.systems)} systems, {scene.measure_count} measures")
    for s in scene.systems:
        print(f"  p{s['page']} y={s['sy0']}-{s['sy1']} measures={s['count']} bars={[round(b) for b in s['bars']]}")
    if a.stills:
        od = Path(a.outdir)
        od.mkdir(parents=True, exist_ok=True)
        for t in a.stills:
            f = int(round(t * FPS))
            st = time.time()
            img = scene.frame(f)
            out = od / f"t{t:05.2f}.png"
            cv2.imwrite(str(out), img)
            print(f"[still] {t:.2f}s frame {f} {time.time()-st:.2f}s -> {out}", flush=True)
    if a.render:
        encode(scene, cfg, a.output, a.workers, a.crf, a.preset, a.limit)


if __name__ == "__main__":
    main()
