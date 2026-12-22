#!/usr/bin/env python3
"""Cut the selected climax, normalise it, and precompute audio-reactive data."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys

import imageio_ffmpeg
import librosa
import numpy as np
import soundfile as sf

sys.path.insert(0, os.path.dirname(__file__))
from select_climax import CLIP_SECONDS, HOP, ANALYSIS_SR, pick_mp3, select


FPS = 30
SR = 48000
N_FFT = 4096
TARGET_LUFS = -14.0
TRUE_PEAK = -1.2
N_BANDS = 64


def run(cmd: list[str], **kwargs) -> subprocess.CompletedProcess:
    print("+", " ".join(cmd[:8]), "…" if len(cmd) > 8 else "")
    return subprocess.run(cmd, check=True, **kwargs)


def loudness(path: str) -> dict:
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    proc = subprocess.run(
        [ffmpeg, "-hide_banner", "-nostats", "-i", path, "-af",
         f"loudnorm=I={TARGET_LUFS}:TP={TRUE_PEAK}:LRA=11:print_format=json",
         "-f", "null", "-"],
        capture_output=True, text=True, check=True,
    )
    m = re.search(r"\{\s*\"input_i\".*?\}", proc.stderr, re.S)
    if not m:
        raise RuntimeError("Could not parse loudnorm analysis")
    return json.loads(m.group(0))


def smooth_band_envelopes(v: np.ndarray, attack: float = 0.62, release: float = 0.16) -> np.ndarray:
    out = np.empty_like(v, dtype=np.float32)
    out[:, 0] = v[:, 0]
    for i in range(1, v.shape[1]):
        prev = out[:, i - 1]
        cur = v[:, i]
        out[:, i] = np.where(cur > prev, prev + attack * (cur - prev), prev + release * (cur - prev))
    return out


def smooth_scalar(v: np.ndarray, attack: float, release: float) -> np.ndarray:
    out = np.empty_like(v, dtype=np.float32)
    out[0] = v[0]
    for i in range(1, len(v)):
        prev = out[i - 1]
        cur = v[i]
        out[i] = prev + (attack if cur > prev else release) * (cur - prev)
    return out


def normalise_01(v: np.ndarray, low: float = 8.0, high: float = 98.0) -> np.ndarray:
    lo, hi = np.percentile(v, [low, high])
    return np.clip((v - lo) / max(hi - lo, 1e-8), 0.0, 1.0).astype(np.float32)


def extract_features(wav: str, selection: dict, out_path: str) -> None:
    y, sr = sf.read(wav, always_2d=True)
    assert sr == SR and abs(len(y) / sr - CLIP_SECONDS) < 1e-4
    mono = y.mean(axis=1).astype(np.float32)

    mag = np.abs(librosa.stft(mono, n_fft=N_FFT, hop_length=SR // FPS, center=True))
    n_frames = int(round(CLIP_SECONDS * FPS))
    mag = mag[:, :n_frames]
    if mag.shape[1] < n_frames:
        mag = np.pad(mag, ((0, 0), (0, n_frames - mag.shape[1])))
    freqs = librosa.fft_frequencies(sr=SR, n_fft=N_FFT)
    edges = np.geomspace(35.0, 16000.0, N_BANDS + 1)
    bands = np.zeros((N_BANDS, n_frames), dtype=np.float32)
    for i, (lo_f, hi_f) in enumerate(zip(edges[:-1], edges[1:])):
        idx = (freqs >= lo_f) & (freqs < hi_f)
        if not idx.any():
            idx = np.zeros_like(freqs, dtype=bool)
            idx[int(np.argmin(np.abs(freqs - (lo_f + hi_f) / 2)))] = True
        bands[i] = np.sqrt(np.mean(mag[idx] ** 2, axis=0))

    # Combine a log-per-band contrast view with a linear power view. The first
    # keeps quiet treble detail expressive; the second preserves real dynamics.
    logb = 20 * np.log10(bands + 1e-7)
    lo = np.percentile(logb, 10, axis=1, keepdims=True)
    hi = np.percentile(logb, 99.5, axis=1, keepdims=True)
    log_v = np.clip((logb - lo) / (hi - lo), 0, 1)
    lin_v = np.clip(bands / (np.percentile(bands, 99.5, axis=1, keepdims=True) + 1e-8), 0, 1) ** 0.65
    raw_v = 0.55 * log_v + 0.45 * lin_v
    v64 = smooth_band_envelopes(raw_v)

    # Overall energy from the same STFT frames, kept on a 0..1 visual scale.
    rms = np.sqrt(np.mean(mag ** 2, axis=0))
    energy = normalise_01(20 * np.log10(rms + 1e-8), 5, 95)
    energy_smooth = smooth_scalar(energy, 0.32, 0.07)

    bass_raw = raw_v[:11].mean(axis=0)  # ~35–155 Hz
    mid_raw = raw_v[20:40].mean(axis=0)
    high_raw = raw_v[48:].mean(axis=0)
    bass = smooth_scalar(normalise_01(bass_raw, 5, 95), 0.55, 0.09)
    mid = smooth_scalar(normalise_01(mid_raw, 5, 95), 0.42, 0.08)
    high = smooth_scalar(normalise_01(high_raw, 5, 95), 0.38, 0.08)
    # Keep raw-ish scalar levels available for extra pulse accents.
    bass_abs = (bass_raw - np.percentile(bass_raw, 5)) / (
        np.percentile(bass_raw, 95) - np.percentile(bass_raw, 5) + 1e-8
    )
    bass_abs = smooth_scalar(np.clip(bass_abs, 0, 1), 0.65, 0.12)
    mid_abs = (mid_raw - np.percentile(mid_raw, 5)) / (
        np.percentile(mid_raw, 95) - np.percentile(mid_raw, 5) + 1e-8
    )
    mid_abs = smooth_scalar(np.clip(mid_abs, 0, 1), 0.62, 0.12)

    onset = librosa.onset.onset_strength(y=mono, sr=SR, hop_length=SR // FPS, n_fft=N_FFT)
    onset = onset[:n_frames]
    if len(onset) < n_frames:
        onset = np.pad(onset, (0, n_frames - len(onset)))
    onset_v = normalise_01(onset, 10, 99)
    onset_smooth = smooth_scalar(onset_v, 0.72, 0.10)
    # The unscaled transient curve is used for emission strength.
    flux = np.maximum(0.0, np.diff(bands, axis=1, prepend=bands[:, :1])).mean(axis=0)
    flux_v = normalise_01(flux, 10, 99)
    flux_smooth = smooth_scalar(flux_v, 0.8, 0.1)

    beats = np.asarray(selection["relative_beats"], dtype=np.float32)
    beats = beats[(beats >= 0) & (beats <= CLIP_SECONDS)]
    beat_frames = np.clip(np.rint(beats * FPS).astype(int), 1, n_frames - 1)
    strength = 0.45 + 0.35 * bass_abs[beat_frames] + 0.20 * flux_v[beat_frames]
    strength = np.clip(strength, 0.3, 1.0).astype(np.float32)

    np.savez_compressed(
        out_path,
        v64=v64.astype(np.float32),
        bands_raw=raw_v.astype(np.float32),
        energy=energy_smooth.astype(np.float32),
        bass=bass.astype(np.float32),
        mid=mid.astype(np.float32),
        high=high.astype(np.float32),
        bass_abs=bass_abs.astype(np.float32),
        mid_abs=mid_abs.astype(np.float32),
        onset=onset_smooth.astype(np.float32),
        onset_raw=onset_v.astype(np.float32),
        flux=flux_smooth.astype(np.float32),
        beats=beats.astype(np.float32),
        beat_strength=strength.astype(np.float32),
        fps=np.array(FPS, dtype=np.int32),
        n_frames=np.array(n_frames, dtype=np.int32),
        sr=np.array(SR, dtype=np.int32),
    )
    print(
        f"[features] v64 mean={v64.mean():.3f} max={v64.max():.3f}  "
        f"bass range={bass.min():.2f}..{bass.max():.2f}  "
        f"onset mean={onset_v.mean():.2f}  beats={len(beats)}"
    )


def main() -> None:
    os.makedirs("work", exist_ok=True)
    os.makedirs("analysis", exist_ok=True)
    os.makedirs("deliverables", exist_ok=True)

    sel_path = "analysis/climax_selection.json"
    if os.path.exists(sel_path):
        with open(sel_path, encoding="utf-8") as fh:
            selection = json.load(fh)
        # Refresh selection when the input is not the cached file.
        if not os.path.exists(selection.get("input", "")):
            selection = select(pick_mp3(None), sel_path, "analysis/climax_selection.png")
    else:
        selection = select(pick_mp3(None), sel_path, "analysis/climax_selection.png")

    mp3 = selection["input"]
    start = selection["start_seconds"]
    end = selection["end_seconds"]
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    full = "work/full_48k.wav"
    raw = "work/climax_pre_norm.wav"
    final = "work/climax.wav"

    run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", mp3,
         "-vn", "-ac", "2", "-ar", str(SR), "-c:a", "pcm_s16le", full])
    # 350 ms lift-in and 1.3 s tail-out make the excerpt usable without clicks.
    filters = (
        f"atrim=start={start}:end={end},asetpts=PTS-STARTPTS,"
        f"afade=t=in:st=0:d=0.35,afade=t=out:st={CLIP_SECONDS - 1.3}:d=1.3"
    )
    run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", full,
         "-af", filters, "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", raw])

    info = loudness(raw)
    gain_db = TARGET_LUFS - float(info["input_i"])
    run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", raw,
         "-af", f"volume={gain_db:.3f}dB", "-ar", str(SR), "-ac", "2",
         "-c:a", "pcm_s16le", final])
    after = loudness(final)
    with open("analysis/loudness.json", "w", encoding="utf-8") as fh:
        json.dump({"before": info, "after": after, "gain_db": round(gain_db, 3)}, fh, indent=2)
    print(
        f"[audio] before I={info['input_i']} LUFS / TP={info['input_tp']} dBTP  "
        f"gain={gain_db:+.2f} dB  →  after I={after['input_i']} LUFS / TP={after['input_tp']} dBTP"
    )

    extract_features(final, selection, "work/features.npz")


if __name__ == "__main__":
    main()
