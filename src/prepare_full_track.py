#!/usr/bin/env python3
"""Prepare a full-length single-song mix + the same 64-band features as the
40s clips.  The song is loudness-normalised to roughly -14 LUFS and gets a
short click-free fade at each end; the whole track is kept."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import imageio_ffmpeg
import librosa
import numpy as np
import soundfile as sf

sys.path.insert(0, os.path.dirname(__file__))
import prepare_assets as pa  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--wav", default="work/qinghuaci_full.wav")
    ap.add_argument("--features", default="work/qinghuaci_full_features.npz")
    ap.add_argument("--loudness", default="analysis/qinghuaci_full_loudness.json")
    ap.add_argument("--selection", default="analysis/qinghuaci_full_selection.json")
    ap.add_argument("--analysis", default="analysis/qinghuaci_full_analysis.json")
    args = ap.parse_args()

    ff = imageio_ffmpeg.get_ffmpeg_exe()
    out_wav = Path(args.wav)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    full48 = out_wav.parent / (out_wav.stem + "_48k.wav")
    pre = out_wav.parent / (out_wav.stem + "_pre.wav")
    subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-i", args.input,
                    "-vn", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le",
                    str(full48)], check=True)
    y, sr = sf.read(full48, dtype="float32")
    if y.ndim > 1:
        y = y.mean(axis=1)
    duration = float(len(y) / sr)
    # no trimming: only a click-free lead-in and tail-out
    filters = (f"afade=t=in:st=0:d=0.35,afade=t=out:st={max(0.0, duration - 1.3):.3f}:d=1.3")
    subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-i", str(full48),
                    "-af", filters, "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
                    str(pre)], check=True)
    before = pa.loudness(str(pre))
    gain = pa.TARGET_LUFS - float(before["input_i"])
    subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-i", str(pre),
                    "-af", f"volume={gain:.3f}dB", "-ar", "48000", "-ac", "2",
                    "-c:a", "pcm_s16le", str(out_wav)], check=True)
    after = pa.loudness(str(out_wav))
    y2, sr2 = sf.read(out_wav, dtype="float32")
    ym = y2.mean(axis=1) if y2.ndim > 1 else y2
    duration2 = float(len(ym) / sr2)

    tempo, beat_frames = librosa.beat.beat_track(y=ym, sr=sr2, hop_length=sr2 // 30)
    beat_times = librosa.frames_to_time(beat_frames, sr=sr2, hop_length=sr2 // 30)
    selection = {
        "input": str(args.input),
        "duration_seconds": round(duration2, 3),
        "clip_seconds": round(duration2, 3),
        "start_seconds": 0.0,
        "end_seconds": round(duration2, 3),
        "bpm": round(float(np.asarray(tempo).ravel()[0]), 2),
        "beat_count_in_clip": int(len(beat_times)),
        "relative_beats": [round(float(v), 4) for v in beat_times],
        "selection": {"method": "full song (no climax trimming)"},
    }
    sel_path = Path(args.selection)
    sel_path.write_text(json.dumps(selection, ensure_ascii=False, indent=2))

    # Reuse the exact same 64-band feature extraction, with the length asserted
    # by that function temporarily set to this song's actual duration.
    old = pa.CLIP_SECONDS
    pa.CLIP_SECONDS = duration2
    try:
        pa.extract_features(str(out_wav), selection, args.features)
    finally:
        pa.CLIP_SECONDS = old

    summary = {
        "input": args.input, "duration_seconds": round(duration2, 3),
        "sample_rate": int(sr2), "channels": int(y2.shape[1]) if y2.ndim > 1 else 1,
        "bpm": selection["bpm"], "beats": int(len(beat_times)),
        "gain_db": round(gain, 3), "after_i": float(after["input_i"]),
        "after_tp": float(after["input_tp"]), "wav": str(out_wav),
        "features": args.features, "selection": str(sel_path),
        "frames": int(round(duration2 * 30)),
    }
    loudness_obj = {
        "input": args.input, "duration_seconds": round(duration2, 3),
        "before": before, "after": after, "gain_db": round(gain, 3),
    }
    Path(args.loudness).write_text(json.dumps(loudness_obj, ensure_ascii=False, indent=2))
    Path(args.analysis).write_text(json.dumps(summary, ensure_ascii=False, indent=2))
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
