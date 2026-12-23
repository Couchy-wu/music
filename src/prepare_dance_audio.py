#!/usr/bin/env python3
"""Prepare beat / energy features for the vertical piano-sheet dance video."""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

import imageio_ffmpeg
import librosa
import numpy as np
import soundfile as sf

FPS = 30


def decode_to_wav(src: str, dst: Path) -> None:
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-i", src,
                    "-vn", "-ac", "1", "-ar", "22050", str(dst)], check=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio", required=True)
    ap.add_argument("--wav", default="work/lalaland_audio_22k.wav")
    ap.add_argument("--features", default="work/lalaland_dance_features.npz")
    ap.add_argument("--json", default="analysis/lalaland_dance_analysis.json")
    args = ap.parse_args()

    wav = Path(args.wav)
    decode_to_wav(args.audio, wav)
    y, sr = sf.read(wav, dtype="float32")
    if y.ndim > 1:
        y = y.mean(axis=1)
    duration = len(y) / sr
    n_frames = int(round(duration * FPS))

    tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr, hop_length=512)
    beat_times = librosa.frames_to_time(beat_frames, sr=sr, hop_length=512)
    onset_env = librosa.onset.onset_strength(y=y, sr=sr, hop_length=512)
    rms = librosa.feature.rms(y=y, frame_length=2048, hop_length=512)[0]
    cent = librosa.feature.spectral_centroid(y=y, sr=sr, hop_length=512)[0]
    t_feat = librosa.frames_to_time(np.arange(len(rms)), sr=sr, hop_length=512)

    t = np.arange(n_frames, dtype=np.float32) / FPS
    energy = np.interp(t, t_feat, rms).astype(np.float32)
    brightness = np.interp(t, t_feat, cent).astype(np.float32)
    onset = np.interp(t, t_feat, onset_env).astype(np.float32)

    def norm01(a: np.ndarray) -> np.ndarray:
        lo, hi = np.percentile(a, [5, 95])
        return np.clip((a - lo) / max(float(hi - lo), 1e-8), 0.0, 1.0).astype(np.float32)

    energy_n = norm01(energy)
    brightness_n = norm01(brightness)
    onset_n = norm01(onset)

    pulse = np.zeros(n_frames, dtype=np.float32)
    for f in range(n_frames):
        i = int(np.searchsorted(beat_times, t[f], side="right")) - 1
        if i >= 0:
            age = float(t[f] - beat_times[i])
            if 0.0 <= age < 1.0:
                pulse[f] = np.exp(-age / 0.23)
    pulse = np.clip(pulse, 0.0, 1.0)

    np.savez_compressed(args.features, pulse=pulse, energy=energy_n,
                        brightness=brightness_n, onset=onset_n,
                        beat_times=beat_times.astype(np.float32),
                        duration=np.float32(duration), fps=np.int32(FPS),
                        n_frames=np.int32(n_frames))
    summary = {
        "audio": str(args.audio),
        "duration_seconds": round(float(duration), 3),
        "sample_rate_analysis": int(sr),
        "tempo_bpm": round(float(np.asarray(tempo).ravel()[0]), 2),
        "beats": int(len(beat_times)),
        "mean_energy_0_1": round(float(energy_n.mean()), 3),
        "mean_brightness_0_1": round(float(brightness_n.mean()), 3),
        "fps": FPS,
        "frames": n_frames,
    }
    Path(args.json).parent.mkdir(parents=True, exist_ok=True)
    Path(args.json).write_text(json.dumps(summary, ensure_ascii=False, indent=2))
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
