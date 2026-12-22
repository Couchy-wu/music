#!/usr/bin/env python3
"""Find a beat-aligned, structurally salient 40-second climax.

The selection blends four full-track signals (loudness, spectral centroid,
spectral flux and spectral contrast) with a beat-synchronous chroma novelty
curve.  Among the near-optimal energy windows, the candidate with the
strongest phrase boundary wins.  This keeps the cut feeling musical instead
of stopping in the middle of a phrase.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import warnings

import librosa
import matplotlib
import numpy as np
from scipy.ndimage import gaussian_filter1d

matplotlib.use("Agg")
import matplotlib.pyplot as plt


CLIP_SECONDS = 40.0
ANALYSIS_SR = 22050
HOP = 512


def pick_mp3(path: str | None) -> str:
    if path:
        return os.path.abspath(path)
    files = glob.glob(os.path.join("music", "*.mp3"))
    if not files:
        raise SystemExit("No MP3 found in music/. Pass --input path/to/file.mp3.")
    return os.path.abspath(sorted(files)[0])


def zscore_clip(values: np.ndarray) -> np.ndarray:
    lo, hi = np.percentile(values, [5, 95])
    return np.clip((values - lo) / max(hi - lo, 1e-9), 0.0, 1.0)


def beat_novelty(y: np.ndarray, beats: np.ndarray, sr: int) -> np.ndarray:
    """Checkerboard-kernel novelty on beat-synchronous chroma."""
    chroma = librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=HOP)
    frames = librosa.time_to_frames(beats, sr=sr, hop_length=HOP)
    synced = librosa.util.sync(chroma, frames, aggregate=np.median, pad=False)
    nb = synced.shape[1]
    unit = librosa.util.normalize(synced[:, 1:], axis=0)
    similarity = unit.T @ unit
    half = 8
    size = 2 * half
    window = np.outer(np.hanning(size), np.hanning(size))
    sign = np.ones((size, size))
    sign[:half, half:] = -1
    sign[half:, :half] = -1
    kernel = window * sign
    novelty = np.zeros(nb)
    for i in range(half, nb - half):
        novelty[i] = np.sum(similarity[i - half : i + half, i - half : i + half] * kernel)
    novelty = gaussian_filter1d(zscore_clip(novelty), 1.0)
    # The sync helper may return one fewer beat than the tracker did.
    if len(novelty) < len(beats):
        novelty = np.pad(novelty, (0, len(beats) - len(novelty)))
    return novelty[: len(beats)]


def select(mp3: str, out_json: str, plot_path: str) -> dict:
    print(f"[analyze] {os.path.basename(mp3)}")
    y, sr = librosa.load(mp3, sr=ANALYSIS_SR, mono=True)
    duration = len(y) / sr
    spectrum = np.abs(librosa.stft(y, n_fft=2048, hop_length=HOP))
    frame_times = np.arange(spectrum.shape[1]) * HOP / sr
    rms = librosa.feature.rms(y=y, hop_length=HOP)[0][: spectrum.shape[1]]
    rms_db = 20 * np.log10(rms + 1e-7)
    centroid = librosa.feature.spectral_centroid(S=spectrum, sr=sr)[0]
    flux = np.maximum(0, np.diff(spectrum, axis=1)).sum(0)
    flux = np.r_[flux[0], flux][: len(rms)]
    contrast = librosa.feature.spectral_contrast(S=spectrum, sr=sr, n_bands=6).mean(0)

    score = (
        0.58 * zscore_clip(rms_db)
        + 0.17 * zscore_clip(centroid)
        + 0.15 * zscore_clip(flux)
        + 0.10 * zscore_clip(contrast)
    )

    tempo, beats = librosa.beat.beat_track(
        y=y, sr=sr, hop_length=HOP, units="time"
    )
    tempo = float(np.asarray(tempo).reshape(-1)[0])
    novelty = beat_novelty(y, beats, sr)

    candidates: list[dict] = []
    for i, beat in enumerate(beats):
        if beat + CLIP_SECONDS > duration:
            continue
        mask = (frame_times >= beat) & (frame_times < beat + CLIP_SECONDS)
        if mask.sum() < 50:
            continue
        candidates.append(
            {
                "start": float(beat),
                "score": float(score[mask].mean()),
                "novelty": float(novelty[i]),
                "index": i,
            }
        )
    best_score = max(c["score"] for c in candidates)
    # A tiny score tolerance lets a clean section boundary beat a cut that is
    # 0.01% louder but lands one beat after the phrase began.
    shortlist = [c for c in candidates if c["score"] >= best_score * 0.996]
    winner = max(shortlist, key=lambda c: (c["novelty"], c["score"]))

    start = round(winner["start"], 3)
    end = round(start + CLIP_SECONDS, 3)
    top_beats = sorted(
        (b for b in beats if start <= b <= end + 1e-6), key=float
    )
    rel_beats = [round(float(b - start), 4) for b in top_beats]
    if not rel_beats or rel_beats[0] > 0.05:
        rel_beats.insert(0, 0.0)

    result = {
        "input": mp3,
        "duration_seconds": round(float(duration), 3),
        "clip_seconds": CLIP_SECONDS,
        "start_seconds": start,
        "end_seconds": end,
        "bpm": round(tempo, 2),
        "beat_count_in_clip": len(rel_beats),
        "relative_beats": rel_beats,
        "selection": {
            "method": "beat-aligned 40s spectral energy + chroma phrase novelty",
            "energy_score": round(best_score, 5),
            "winner_energy_score": round(winner["score"], 5),
            "boundary_novelty": round(winner["novelty"], 5),
            "mean_rms_db": round(float(rms_db[(frame_times >= start) & (frame_times < end)].mean()), 2),
        },
        "alternatives": [
            {
                "start_seconds": round(c["start"], 3),
                "score": round(c["score"], 5),
                "novelty": round(c["novelty"], 4),
            }
            for c in sorted(candidates, key=lambda c: -c["score"])[:8]
        ],
    }

    os.makedirs(os.path.dirname(out_json), exist_ok=True)
    with open(out_json, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)

    # Context sheet: the selected window is deliberately obvious.
    fig = plt.figure(figsize=(22, 5.4), facecolor="#08111F", constrained_layout=True)
    ax = fig.add_subplot(111, facecolor="#0D182B")
    smooth_rms = gaussian_filter1d(rms_db, 12)
    energy_curve = 0.58 * zscore_clip(rms_db) + 0.17 * zscore_clip(centroid) + 0.15 * zscore_clip(flux)
    ax.plot(frame_times, -34 + 24 * energy_curve, color="#B18CFF", lw=0.85,
            alpha=0.54, label="Spectral energy index (normalised)")
    ax.plot(frame_times, smooth_rms, color="#5AD7E8", lw=1.5, label="RMS energy (smoothed)")
    ax.axvspan(start, end, color="#FF4F93", alpha=0.24, lw=0,
               label=f"Selected climax  |  {start:.2f} - {end:.2f} s")
    ax.axvspan(start, end, ymin=0.0, ymax=0.035, color="#FFD07A", alpha=0.95)
    ax.axvline(start, color="#FFD07A", lw=1.4, alpha=0.9)
    ax.axvline(end, color="#FFD07A", lw=1.4, alpha=0.9)
    ax.set_xlim(0, duration)
    ax.set_ylim(-35, -7)
    ax.set_xlabel("Source time (seconds)", color="#B9C7D9", labelpad=8)
    ax.set_ylabel("RMS (dBFS, analysis scale)", color="#B9C7D9", labelpad=8)
    ax.set_title(
        f"CLIMAX SEARCH  /  GOKURAKU JODO (live)    —    selected {start:.3f}s - {end:.3f}s    |    {tempo:.1f} BPM",
        loc="left",
        fontsize=15,
        color="#F1F5F9",
        pad=16,
        fontweight="bold",
    )
    ax.grid(color="#B5CAE3", alpha=0.15, lw=0.7)
    ax.set_axisbelow(True)
    for spine in ax.spines.values():
        spine.set_color("#29425E")
    ax.tick_params(axis="both", colors="#9DB1C9", labelsize=9)
    leg = ax.legend(loc="lower left", frameon=True, ncol=3, fontsize=9,
                    facecolor="#0D182B", edgecolor="#2C425C", labelcolor="#C7D3E3")
    leg.get_frame().set_alpha(0.93)
    for sec in range(0, int(duration) + 1, 20):
        if sec >= duration - 5:
            continue
        ax.axvline(sec, color="#B5CAE3", alpha=0.07, lw=0.7)
        ax.text(sec + 0.6, -8.2, f"{sec // 60}:{sec % 60:02d}", fontsize=7.5, color="#7187A1")
    # Beat ticks inside the selected region.
    for b in range(int((end - start) * tempo / 60.0) + 1):
        xb = start + b * 60.0 / tempo
        ax.plot([xb, xb], [-35.0, -34.0], color="#FFD07A", lw=0.7, alpha=0.65)
    fig.savefig(plot_path, dpi=125, facecolor=fig.get_facecolor())
    plt.close(fig)

    print(
        f"[select] {start:.3f}–{end:.3f}s  |  {tempo:.2f} BPM  |  "
        f"{len(rel_beats)} beats  |  energy {winner['score']:.4f} / {best_score:.4f}"
    )
    return result


def main() -> None:
    warnings.filterwarnings("ignore")
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default=None)
    parser.add_argument("--json", default="analysis/climax_selection.json")
    parser.add_argument("--plot", default="analysis/climax_selection.png")
    args = parser.parse_args()
    select(pick_mp3(args.input), args.json, args.plot)


if __name__ == "__main__":
    main()
